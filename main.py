from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import uvicorn

from app.classifier import classify_audio_bytes
from app.config import load_settings
from app.dsp import generate_vocoder_waveform


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deepfake Audio Detector v1.0 (FFT Spectral Forensics)")
    sub = parser.add_subparsers(dest="cmd")

    scan_p = sub.add_parser("analyze", help="Analyze a PCM .wav file (or synthesized test probe)")
    scan_p.add_argument("path", nargs="?", default="", help="Optional path to .wav file")

    sub.add_parser("serve", help="Run FastAPI Audio Forensics Console")
    args = parser.parse_args(argv)

    if args.cmd == "analyze":
        if args.path:
            target = Path(args.path)
            if not target.is_file():
                sys.stderr.write(f"WAV file not found: {target}\n")
                return 2
            rep = classify_audio_bytes(target.read_bytes(), target.name)
        else:
            rep = classify_audio_bytes(generate_vocoder_waveform(), "vocoder_probe.wav")
        sys.stdout.write(json.dumps(rep, indent=2) + "\n")
        return 1 if rep["verdict"] == "SYNTHETIC_DEEPFAKE" else 0

    cfg = load_settings()
    uvicorn.run("app.main:app", host=cfg.host, port=cfg.port, log_level=cfg.log_level.lower())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
