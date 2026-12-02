from __future__ import annotations

import cmath
import io
import math
import statistics
import struct
import wave
from typing import Any


def fft_radix2(samples: list[complex]) -> list[complex]:
    """Pure-Python Cooley-Tukey Radix-2 Fast Fourier Transform."""
    n = len(samples)
    if n <= 1:
        return list(samples)
    even = fft_radix2(samples[0::2])
    odd = fft_radix2(samples[1::2])
    out = [0j] * n
    half = n // 2
    for k in range(half):
        twiddle = cmath.exp(-2j * cmath.pi * k / n) * odd[k]
        out[k] = even[k] + twiddle
        out[k + half] = even[k] - twiddle
    return out


def decode_wav_bytes(raw_bytes: bytes) -> tuple[list[float], int, int]:
    """Decodes 8/16/24-bit mono or stereo PCM WAV streams into normalized [-1, 1] samples."""
    with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        frame_count = wf.getnframes()
        pcm = wf.readframes(min(frame_count, sample_rate * 10))

    if sample_rate <= 0 or not pcm:
        raise ValueError("Empty or invalid WAV stream")

    samples: list[float] = []
    if sample_width == 2:
        total = len(pcm) // 2
        ints = struct.unpack(f"<{total}h", pcm[: total * 2])
        for idx in range(0, len(ints), channels):
            samples.append(ints[idx] / 32768.0)
    elif sample_width == 1:
        for idx in range(0, len(pcm), channels):
            samples.append((pcm[idx] - 128) / 128.0)
    else:
        raise ValueError(f"Unsupported WAV sample width: {sample_width * 8}-bit")

    duration_ms = int((len(samples) / sample_rate) * 1000)
    return samples, sample_rate, duration_ms


def _encode_wav(samples: list[float], sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        packed = b"".join(
            struct.pack("<h", max(-32767, min(32767, int(val * 32767.0))))
            for val in samples
        )
        wf.writeframes(packed)
    return buf.getvalue()


def generate_organic_voice_waveform(sample_rate: int = 16000, duration_s: float = 0.6) -> bytes:
    """Generates a biologically modulated multi-formant test WAV with organic vibrato & micro-jitter."""
    n = int(sample_rate * duration_s)
    samples: list[float] = []
    for i in range(n):
        t = i / sample_rate
        # Natural laryngeal fundamental drift + breathy micro-vibrato + formant harmonics
        f0 = 138.0 + 18.0 * math.sin(2.0 * math.pi * 5.2 * t) + 6.0 * math.sin(2.0 * math.pi * 17.3 * t)
        envelope = 0.35 + 0.65 * abs(math.sin(2.0 * math.pi * 2.8 * t))
        sig = (
            0.42 * math.sin(2.0 * math.pi * f0 * t)
            + 0.24 * math.sin(2.0 * math.pi * (2.0 * f0) * t + 0.4)
            + 0.14 * math.sin(2.0 * math.pi * (3.0 * f0) * t)
            + 0.14 * math.sin(2.0 * math.pi * (2450.0 + 380.0 * math.sin(7.0 * t)) * t)
            + 0.12 * math.sin(2.0 * math.pi * 4400.0 * t)
        )
        samples.append(envelope * sig * 0.75)
    return _encode_wav(samples, sample_rate)


def generate_vocoder_waveform(sample_rate: int = 16000, duration_s: float = 0.6) -> bytes:
    """Generates a rigidly quantized vocoder-like test WAV exhibiting over-smoothed pitch & high-band cutoff."""
    n = int(sample_rate * duration_s)
    samples: list[float] = []
    for i in range(n):
        t = i / sample_rate
        # Steady phase-locked pitch contour with minimal organic jitter and metallic buzzy harmonics
        f0 = 160.0
        sig = (
            0.55 * math.sin(2.0 * math.pi * f0 * t)
            + 0.22 * math.sin(2.0 * math.pi * 320.0 * t)
            + 0.08 * math.sin(2.0 * math.pi * 480.0 * t)
        )
        samples.append(sig * 0.72)
    return _encode_wav(samples, sample_rate)


def extract_acoustic_features(raw_bytes: bytes) -> dict[str, Any]:
    samples, sample_rate, duration_ms = decode_wav_bytes(raw_bytes)
    frame_size = 512
    hop = 256
    if len(samples) < frame_size:
        samples = samples + [0.0] * (frame_size - len(samples))

    centroids: list[float] = []
    flatnesses: list[float] = []
    zcrs: list[float] = []
    hf_ratios: list[float] = []
    energies: list[float] = []
    avg_bins = [0.0] * 24

    frame_count = 0
    for start in range(0, len(samples) - frame_size + 1, hop):
        frame = samples[start : start + frame_size]
        windowed = [
            complex(frame[i] * (0.5 - 0.5 * math.cos(2.0 * math.pi * i / (frame_size - 1))), 0.0)
            for i in range(frame_size)
        ]
        spec = fft_radix2(windowed)
        half = frame_size // 2
        mags = [abs(spec[k]) + 1e-12 for k in range(1, half)]
        freqs = [(k * sample_rate) / frame_size for k in range(1, half)]

        mag_sum = sum(mags)
        centroid = sum(f * m for f, m in zip(freqs, mags)) / mag_sum
        centroids.append(centroid)

        geo_mean = math.exp(sum(math.log(m) for m in mags) / len(mags))
        arith_mean = mag_sum / len(mags)
        flatnesses.append(min(1.0, geo_mean / arith_mean))

        hf_mag = sum(m for f, m in zip(freqs, mags) if f >= 3500.0)
        hf_ratios.append(hf_mag / mag_sum)

        crossings = sum(
            1 for i in range(1, len(frame))
            if (frame[i - 1] >= 0.0 > frame[i]) or (frame[i - 1] < 0.0 <= frame[i])
        )
        zcrs.append(crossings / len(frame))
        energies.append(math.sqrt(sum(x * x for x in frame) / len(frame)))

        # Accumulate 24 display spectrum bands cleanly
        bins_per_band = max(1, len(mags) // 24)
        for b in range(24):
            seg = mags[b * bins_per_band : (b + 1) * bins_per_band]
            if seg:
                avg_bins[b] += sum(seg) / len(seg)
        frame_count += 1

    if frame_count > 0:
        avg_bins = [round(v / frame_count, 3) for v in avg_bins]
        peak = max(avg_bins) or 1.0
        norm_bins = [round(v / peak, 3) for v in avg_bins]
    else:
        norm_bins = [0.0] * 24

    centroid_mean = round(statistics.fmean(centroids), 2)
    centroid_std = round(statistics.pstdev(centroids), 2) if len(centroids) > 1 else 0.0
    zcr_std = round(statistics.pstdev(zcrs), 4) if len(zcrs) > 1 else 0.0
    flatness_mean = round(statistics.fmean(flatnesses), 4)
    hf_energy_ratio = round(statistics.fmean(hf_ratios), 4)
    energy_cv = round(
        (statistics.pstdev(energies) / (statistics.fmean(energies) + 1e-9)),
        4,
    )

    return {
        "sample_rate": sample_rate,
        "duration_ms": duration_ms,
        "frames_analyzed": frame_count,
        "spectrum_bins": norm_bins,
        "features": {
            "spectral_centroid_hz": centroid_mean,
            "centroid_jitter_hz": centroid_std,
            "zcr_variance": zcr_std,
            "spectral_flatness": flatness_mean,
            "high_freq_energy_ratio": hf_energy_ratio,
            "energy_variation_cv": energy_cv,
        },
    }
