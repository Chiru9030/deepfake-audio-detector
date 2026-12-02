from __future__ import annotations

import base64
import secrets
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.classifier import classify_audio_bytes
from app.config import Settings, load_settings
from app.dsp import generate_organic_voice_waveform, generate_vocoder_waveform
from app.logger import get_logger
from app.security import ForensicsAuthManager, SlidingRateLimiter
from app.storage import AudioForensicsStore


class AuthRequest(BaseModel):
    api_key: str = Field(..., min_length=8, max_length=256)


class PresetProbeRequest(BaseModel):
    profile: Literal["vocoder", "organic"] = "vocoder"
    label: str = Field(default="probe_sample.wav", min_length=2, max_length=120)


class WavBase64Request(BaseModel):
    filename: str = Field(default="uploaded.wav", min_length=2, max_length=120)
    wav_base64: str = Field(..., min_length=16, max_length=8000000)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    cfg = custom_settings or load_settings()
    logger = get_logger("deepfake-audio-detector", cfg.log_level)
    store = AudioForensicsStore(cfg.data_dir)
    auth = ForensicsAuthManager(cfg.audio_api_key, cfg.session_secret)
    limiter = SlidingRateLimiter(cfg.rate_limit_rpm, 60)

    app = FastAPI(title="Deepfake Audio Detector", version="1.0.0")
    app.state.store = store
    app.state.settings = cfg

    @app.middleware("http")
    async def security_and_throttle(request: Request, call_next) -> Response:
        if request.url.path.startswith("/api/"):
            ip = request.client.host if request.client else "unknown"
            if not limiter.allow(ip):
                return JSONResponse(status_code=429, content={"error": "Rate limit exceeded"})
        response = await call_next(request)
        response.headers["X-Request-ID"] = secrets.token_hex(6)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; frame-ancestors 'none'"
        )
        return response

    def require_operator(
        authorization: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None),
    ) -> str:
        if x_api_key and auth.verify_api_key(x_api_key.strip()):
            return "api-key-forensics"
        if authorization and authorization.lower().startswith("bearer "):
            claims = auth.verify_jwt(authorization[7:].strip())
            if claims:
                return str(claims.get("sub", "audio-forensics-lead"))
        raise HTTPException(status_code=401, detail="Operator authentication required (Bearer JWT or X-API-Key)")

    def health_payload() -> JSONResponse:
        try:
            store.ping()
            return JSONResponse(
                status_code=200,
                content={"status": "ok", "service": "deepfake-audio-detector", "version": "v1.0.0"},
            )
        except Exception as exc:
            logger.error("health check error: %s", exc)
            return JSONResponse(status_code=503, content={"status": "degraded"})

    @app.get("/healthz")
    def healthz():
        return health_payload()

    @app.get("/readyz")
    def readyz():
        return health_payload()

    @app.get("/api/health")
    def api_health():
        return health_payload()

    @app.post("/api/auth/session")
    def create_session(req: AuthRequest):
        if not auth.verify_api_key(req.api_key.strip()):
            store.record_event("anonymous", "AUTH_FAILURE", "invalid audio forensics key")
            raise HTTPException(status_code=401, detail="Invalid operator API key")
        token = auth.issue_jwt()
        store.record_event("audio-forensics-lead", "AUTH_SUCCESS", "issued HS256 session JWT")
        return {"token": token, "actor": "audio-forensics-lead", "expires_in": 28800}

    @app.post("/api/analyze/upload", status_code=201)
    def analyze_wav_upload(req: WavBase64Request, actor: str = Depends(require_operator)):
        try:
            raw = base64.b64decode(req.wav_base64, validate=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid base64 WAV payload: {exc}") from exc
        if len(raw) > cfg.max_upload_bytes:
            raise HTTPException(status_code=413, detail="Audio upload exceeds maximum allowed bytes")
        try:
            rep = classify_audio_bytes(raw, req.filename)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid PCM WAV stream: {exc}") from exc
        saved = store.save_analysis(rep)
        store.record_event(actor, "WAV_UPLOAD_SCAN", f"{saved['filename']} -> {saved['verdict']} ({saved['deepfake_probability']}%)")
        return saved

    @app.post("/api/analyze/probe", status_code=201)
    def analyze_probe(req: PresetProbeRequest, actor: str = Depends(require_operator)):
        wav_bytes = generate_vocoder_waveform() if req.profile == "vocoder" else generate_organic_voice_waveform()
        filename = req.label if req.label.endswith(".wav") else f"{req.profile}_{req.label}.wav"
        rep = classify_audio_bytes(wav_bytes, filename)
        saved = store.save_analysis(rep)
        store.record_event(actor, "ACOUSTIC_PROBE", f"{saved['filename']} -> {saved['verdict']} ({saved['deepfake_probability']}%)")
        logger.info("acoustic analysis filename=%s verdict=%s prob=%.2f", saved["filename"], saved["verdict"], saved["deepfake_probability"])
        return saved

    @app.get("/api/analyses")
    def list_analyses(actor: str = Depends(require_operator)):
        return {"analyses": store.list_analyses(30), "events": store.list_events(20)}

    static_dir = Path(__file__).resolve().parent.parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/")
        def serve_index():
            return FileResponse(str(static_dir / "index.html"))

    return app
