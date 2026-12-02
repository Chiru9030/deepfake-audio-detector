from __future__ import annotations

import base64

from fastapi.testclient import TestClient

from app.api import create_app
from app.classifier import classify_audio_bytes
from app.config import Settings
from app.dsp import generate_organic_voice_waveform, generate_vocoder_waveform
from app.storage import AudioForensicsStore


def _build_settings(tmp_path) -> Settings:
    return Settings(
        host="127.0.0.1",
        port=8000,
        data_dir=str(tmp_path),
        audio_api_key="test-audio-forensics-key-32-chars",
        session_secret="test-audio-hmac-secret-32-chars!!",
        max_upload_bytes=5242880,
        rate_limit_rpm=120,
        log_level="WARNING",
        app_base_url="",
    )


def test_fft_dsp_distinguishes_vocoder_artifact_from_organic_voice():
    voc_wav = generate_vocoder_waveform()
    org_wav = generate_organic_voice_waveform()

    voc_rep = classify_audio_bytes(voc_wav, "vocoder_test.wav")
    org_rep = classify_audio_bytes(org_wav, "organic_test.wav")

    assert voc_rep["verdict"] == "SYNTHETIC_DEEPFAKE"
    assert voc_rep["deepfake_probability"] >= 70.0
    assert len(voc_rep["spectrum_bins"]) == 24

    assert org_rep["verdict"] == "AUTHENTIC_HUMAN"
    assert org_rep["deepfake_probability"] < 40.0
    assert org_rep["features"]["centroid_jitter_hz"] > voc_rep["features"]["centroid_jitter_hz"]


def test_audio_api_auth_probe_upload_and_sqlite_durability(tmp_path):
    cfg = _build_settings(tmp_path)
    app = create_app(cfg)
    client = TestClient(app)

    h = client.get("/readyz")
    assert h.status_code == 200
    assert h.headers["x-frame-options"] == "DENY"
    assert h.headers["x-content-type-options"] == "nosniff"

    assert client.get("/api/analyses").status_code == 401

    auth = client.post("/api/auth/session", json={"api_key": cfg.audio_api_key})
    assert auth.status_code == 200
    headers = {"Authorization": f"Bearer {auth.json()['token']}"}

    voc_res = client.post("/api/analyze/probe", headers=headers, json={"profile": "vocoder", "label": "synthetic_clip.wav"})
    assert voc_res.status_code == 201
    assert voc_res.json()["verdict"] == "SYNTHETIC_DEEPFAKE"

    org_res = client.post("/api/analyze/probe", headers=headers, json={"profile": "organic", "label": "human_clip.wav"})
    assert org_res.status_code == 201
    assert org_res.json()["verdict"] == "AUTHENTIC_HUMAN"

    wav_b64 = base64.b64encode(generate_vocoder_waveform()).decode("ascii")
    up_res = client.post(
        "/api/analyze/upload",
        headers=headers,
        json={"filename": "uploaded_test.wav", "wav_base64": wav_b64},
    )
    assert up_res.status_code == 201
    assert up_res.json()["verdict"] == "SYNTHETIC_DEEPFAKE"

    app.state.store.close()
    reopened = AudioForensicsStore(str(tmp_path))
    assert len(reopened.list_analyses()) == 3
    reopened.close()
