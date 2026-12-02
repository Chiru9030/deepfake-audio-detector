from __future__ import annotations

import hashlib
import math
from typing import Any

from app.dsp import extract_acoustic_features


def classify_audio_bytes(raw_bytes: bytes, filename: str = "sample.wav") -> dict[str, Any]:
    """Runs FFT acoustic forensics + calibrated multi-signal scorer on raw WAV bytes."""
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    extracted = extract_acoustic_features(raw_bytes)
    f = extracted["features"]

    # Score synthetic vocoder indicators:
    # 1. Rigidly locked centroid (low centroid jitter < 18 Hz)
    # 2. Flat ZCR variance (< 0.004)
    # 3. Attenuated upper harmonic energy (< 0.03 above 3.5 kHz)
    # 4. Uniform amplitude envelope (low energy variation CV < 0.08)
    jitter_score = max(0.0, 1.0 - min(1.0, f["centroid_jitter_hz"] / 85.0))
    zcr_stability = max(0.0, 1.0 - min(1.0, f["zcr_variance"] / 0.015))
    hf_cutoff_score = max(0.0, 1.0 - min(1.0, f["high_freq_energy_ratio"] / 0.14))
    envelope_flat_score = max(0.0, 1.0 - min(1.0, f["energy_variation_cv"] / 0.22))

    logit = (
        -3.15
        + 2.05 * jitter_score
        + 1.65 * zcr_stability
        + 1.75 * hf_cutoff_score
        + 1.35 * envelope_flat_score
    )
    prob = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, logit))))
    pct = round(prob * 100.0, 2)

    if pct >= 65.0:
        verdict = "SYNTHETIC_DEEPFAKE"
    elif pct >= 42.0:
        verdict = "SUSPICIOUS"
    else:
        verdict = "AUTHENTIC_HUMAN"

    signals = [
        {"signal": "Pitch & Spectral Centroid Stability", "contribution": round(jitter_score * 100, 1)},
        {"signal": "Zero-Crossing Variance Deficit", "contribution": round(zcr_stability * 100, 1)},
        {"signal": "Upper Harmonic Rolloff (>3.5kHz)", "contribution": round(hf_cutoff_score * 100, 1)},
        {"signal": "Prosodic Envelope Uniformity", "contribution": round(envelope_flat_score * 100, 1)},
    ]

    return {
        "filename": filename,
        "sha256_digest": sha256,
        "sample_rate": extracted["sample_rate"],
        "duration_ms": extracted["duration_ms"],
        "verdict": verdict,
        "deepfake_probability": pct,
        "features": {**f, "signals": signals},
        "spectrum_bins": extracted["spectrum_bins"],
    }
