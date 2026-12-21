"""Audio signal analysis on plain sample lists (standard library only).

Samples are floats in the range -1.0..1.0, as produced by decoding a WAV
file with the :mod:`wave` module or by a synthesiser in tests/examples.
"""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from .validation import ValidationError


def _check_samples(samples) -> list:
    values = [float(s) for s in samples]
    if not values:
        raise ValidationError("samples", "at least one sample is required")
    return values


def peak_level(samples) -> float:
    return round(max(abs(s) for s in _check_samples(samples)), 6)


def rms_level(samples) -> float:
    values = _check_samples(samples)
    return round(math.sqrt(sum(s * s for s in values) / len(values)), 6)


def dbfs(level: float) -> float:
    """Convert a linear level (1.0 = full scale) to decibels full scale."""
    if level <= 0:
        return -120.0
    return round(20 * math.log10(level), 2)


def clipping_count(samples, threshold: float = 0.999) -> int:
    return sum(1 for s in _check_samples(samples) if abs(s) >= threshold)


def silence_ratio(samples, threshold: float = 0.01) -> float:
    values = _check_samples(samples)
    return round(sum(1 for s in values if abs(s) < threshold) / len(values), 4)


def analyze_samples(samples, sample_rate: int = 44100) -> dict:
    values = _check_samples(samples)
    if sample_rate <= 0:
        raise ValidationError("sample_rate", "must be positive")
    peak, rms = peak_level(values), rms_level(values)
    return {
        "sample_count": len(values),
        "sample_rate": sample_rate,
        "duration_seconds": round(len(values) / sample_rate, 3),
        "peak": peak,
        "peak_dbfs": dbfs(peak),
        "rms": rms,
        "rms_dbfs": dbfs(rms),
        "clipping_samples": clipping_count(values),
        "silence_ratio": silence_ratio(values),
        "dc_offset": round(sum(values) / len(values), 6),
        "quality": quality_label(peak, rms, clipping_count(values)),
    }


def quality_label(peak: float, rms: float, clipped: int) -> str:
    if clipped > 0:
        return "clipping"
    if peak < 0.1:
        return "too-quiet"
    if rms < 0.02:
        return "quiet"
    if peak > 0.98:
        return "hot"
    return "good"


def recommended_gain_db(samples, target_peak: float = 0.89) -> float:
    peak = peak_level(samples)
    if peak == 0:
        return 0.0
    return round(20 * math.log10(target_peak / peak), 2)


def apply_gain(samples, gain_db: float) -> list:
    factor = 10 ** (gain_db / 20)
    return [max(-1.0, min(1.0, s * factor)) for s in _check_samples(samples)]


def normalize(samples, target_peak: float = 0.89) -> list:
    return apply_gain(samples, recommended_gain_db(samples, target_peak))


def detect_silence_ranges(samples, sample_rate: int = 44100, threshold: float = 0.01,
                          min_seconds: float = 0.5) -> list:
    values = _check_samples(samples)
    ranges, start = [], None
    for index, value in enumerate(values):
        if abs(value) < threshold and start is None:
            start = index
        elif abs(value) >= threshold and start is not None:
            if (index - start) / sample_rate >= min_seconds:
                ranges.append({"start_seconds": round(start / sample_rate, 3),
                               "end_seconds": round(index / sample_rate, 3)})
            start = None
    if start is not None and (len(values) - start) / sample_rate >= min_seconds:
        ranges.append({"start_seconds": round(start / sample_rate, 3),
                       "end_seconds": round(len(values) / sample_rate, 3)})
    return ranges


def trim_silence(samples, threshold: float = 0.01) -> list:
    values = _check_samples(samples)
    first = next((i for i, s in enumerate(values) if abs(s) >= threshold), len(values))
    last = next((i for i in range(len(values) - 1, -1, -1)
                 if abs(values[i]) >= threshold), -1)
    return values[first:last + 1] if last >= first else []


def waveform_peaks(samples, buckets: int = 100) -> list:
    values = _check_samples(samples)
    if buckets <= 0:
        raise ValidationError("buckets", "must be positive")
    size = max(1, math.ceil(len(values) / buckets))
    return [round(max(abs(s) for s in values[i:i + size]), 4)
            for i in range(0, len(values), size)]


def fade_envelope(length: int, fade_in: int, fade_out: int) -> list:
    if length <= 0 or fade_in < 0 or fade_out < 0:
        raise ValidationError("fade", "length must be positive and fades non-negative")
    envelope = []
    for index in range(length):
        gain = 1.0
        if fade_in and index < fade_in:
            gain = min(gain, index / fade_in)
        if fade_out and index >= length - fade_out:
            gain = min(gain, (length - 1 - index) / fade_out)
        envelope.append(round(gain, 4))
    return envelope


def mix_tracks(tracks: list, gains_db: list | None = None) -> list:
    if not tracks:
        raise ValidationError("tracks", "at least one track is required")
    gains = gains_db or [0.0] * len(tracks)
    if len(gains) != len(tracks):
        raise ValidationError("gains_db", "must match the number of tracks")
    length = max(len(t) for t in tracks)
    mixed = [0.0] * length
    for track, gain in zip(tracks, gains):
        factor = 10 ** (gain / 20)
        for index, sample in enumerate(track):
            mixed[index] += float(sample) * factor
    peak = max((abs(s) for s in mixed), default=0)
    if peak > 1.0:
        mixed = [s / peak for s in mixed]
    return mixed


def sine_tone(frequency: float = 440.0, seconds: float = 1.0,
              sample_rate: int = 44100, amplitude: float = 0.5) -> list:
    if frequency <= 0 or seconds <= 0 or sample_rate <= 0:
        raise ValidationError("tone", "frequency, seconds and sample_rate must be positive")
    count = int(seconds * sample_rate)
    return [amplitude * math.sin(2 * math.pi * frequency * i / sample_rate)
            for i in range(count)]


def read_wav_samples(path) -> tuple:
    """Read a 16-bit PCM WAV file, returning (mono samples, sample_rate)."""
    with wave.open(str(path), "rb") as handle:
        channels, width, rate, frames = (handle.getnchannels(), handle.getsampwidth(),
                                         handle.getframerate(), handle.getnframes())
        raw = handle.readframes(frames)
    if width != 2:
        raise ValidationError("wav", "only 16-bit PCM WAV files are supported")
    values = struct.unpack(f"<{len(raw) // 2}h", raw)
    mono = [values[i] / 32768.0 for i in range(0, len(values), channels)]
    return mono, rate


def write_wav_samples(path, samples, sample_rate: int = 44100) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767))
                       for s in _check_samples(samples))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(frames)
    return path
