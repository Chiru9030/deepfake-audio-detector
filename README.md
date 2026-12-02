# Deepfake Audio Detector (`v1.0.0`)

![Python](https://img.shields.io/badge/Python-3.12%2B%20Pure%20FFT%20DSP-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Pydantic%20v2-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Forensics](https://img.shields.io/badge/Audio%20Forensics-Spectrum%20%2B%20Pitch%20Jitter-A855F7?style=for-the-badge)
![SQLite WAL](https://img.shields.io/badge/SQLite-WAL%20Chain%20of%20Custody-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Non--Root%20Read--Only-2496ED?style=for-the-badge&logo=docker&logoColor=white)

An acoustic deepfake detection engine powered by a pure-Python **RIFF/PCM WAV decoder**, **Radix-2 Cooley-Tukey STFT spectral analyzer**, pitch-jitter & high-band harmonic rolloff forensics, live 24-band `<canvas>` power spectrum visualization, and **SQLite WAL** SHA-256 chain-of-custody storage.

## Live Demo & Screenshots

![Deepfake Audio Forensics Console Screenshot](docs/screenshot.png)

<details>
<summary>Watch Live Vocoder vs Organic Harmonics Spectral Forensics Walkthrough (GIF)</summary>

![Deepfake Audio Forensics Live Demo](docs/demo.gif)

</details>

## Architecture

```mermaid
flowchart LR
  Input["PCM .WAV Upload or Waveform Probe"] --> Decode["RIFF/WAVE Sample Normalizer"]
  Decode --> STFT["Hann-Windowed Radix-2 FFT + 24-Band Power"]
  STFT --> Feat["Spectral Centroid, Jitter σ, ZCR Var, Flatness, HF Ratio"]
  Feat --> CLS["Calibrated Deepfake Classifier + Anomaly Weights"]
  UI["Canvas Spectrum Console (CSP-Strict)"] -->|scrypt / HS256 JWT| API["FastAPI + Sliding Rate Limit"]
  API --> CLS
  CLS --> DB[("SQLite WAL (SHA-256 Audio Ledger)")]
```

## Forensic Signals Analyzed

- **Spectral Centroid & Pitch Jitter ($\sigma$)**: Natural biological vocal cords introduce continuous pitch vibrato and formant fluctuation across short frames, whereas quantized neural vocoders collapse into ultra-low frame variance.
- **Zero-Crossing Rate Variance & Wiener Flatness**: Detects unnaturally uniform phase/amplitude contours and metallic harmonic aliasing.
- **Upper Harmonic Rolloff ($>3.5\text{ kHz}$)**: Captures high-frequency spectral attenuation introduced during vocoder upsampling.
- **SHA-256 Chain-of-Custody**: Computes an immutable SHA-256 digest on every audited recording persisted to SQLite WAL.

## Quick Start

### 1. Local Setup (Python 3.12+)

```bash
cp .env.example .env
pip install -r requirements.txt
pytest -v

# Start Acoustic Forensics Console
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Analyze WAV file via CLI
python main.py analyze path/to/recording.wav
```

### 2. Docker (`--read-only` Non-Root)

```bash
docker compose up --build -d
```

Or run standalone container using `.env`:

```bash
docker build -t deepfake-audio-detector:v1.0.0 .
docker run -d --name deepfake-audio \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --tmpfs /app/data:rw,uid=1000,gid=1000 \
  --env-file .env \
  -p 8000:8000 \
  deepfake-audio-detector:v1.0.0
```

### 3. Kubernetes, Render & Ubuntu VM

```bash
kubectl apply -f k8s/
sudo bash deploy/vm/bootstrap.sh
```

Render blueprint included in [`render.yaml`](render.yaml).
