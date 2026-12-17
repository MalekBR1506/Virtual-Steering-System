"""Engine sound from real recorded loops (idle, low, mid, high).

The loops are crossfaded by the revs and pitch-shifted a little, then softened by a
low-pass filter that closes as the revs rise, so high speed never gets piercing.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np
from numpy import float64, ndarray

from virtual_steering.game.synth import RATE
from virtual_steering.paths import resource_path

# Loop files and the pitch (firing rate in Hz) each was recorded at.
LOOPS = (("idle", 43.6), ("low", 61.5), ("mid", 68.8), ("high", 76.4))
CENTERS = (0.12, 0.38, 0.62, 0.88)  # revs at which each loop is heard on its own
IDLE_HZ, SPAN_HZ = 36.0, 90.0  # firing rate of the sound at rpm 0 and the extra at rpm 1
SEAM = 0.015  # seconds crossfaded at the loop point to hide the join
PEAK = 0.5  # loudness of the loops before the gain is applied
CUTOFF_LOW, CUTOFF_HIGH = 1400.0, 3600.0  # low-pass cutoff (Hz) at idle and at the redline


def load_loop(name: str) -> ndarray:
    """Read a bundled engine loop as float samples at RATE, with the loop point smoothed."""
    return load_wav(resource_path("assets", "sounds", "engine", f"{name}.wav"))


def load_wav(path: Path) -> ndarray:
    """Read a 16-bit wav as float samples at RATE, with the loop point smoothed."""
    with wave.open(str(path), "rb") as handle:
        width, channels, rate = handle.getsampwidth(), handle.getnchannels(), handle.getframerate()
        raw = handle.readframes(handle.getnframes())
    if width != 2:
        raise ValueError(f"{path} must be 16-bit")
    samples = np.frombuffer(raw, np.int16).astype(np.float64) / 32768
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return seamless(resample(samples, rate, RATE))


def resample(samples: ndarray, src_rate: int, dst_rate: int) -> ndarray:
    """Convert samples from one sample rate to another."""
    if src_rate == dst_rate:
        return samples
    if src_rate == 2 * dst_rate:
        n = len(samples) // 2 * 2
        return np.asarray(samples[:n].reshape(-1, 2).mean(axis=1))  # also averages out the highs
    positions = np.arange(int(len(samples) * dst_rate / src_rate)) * src_rate / dst_rate
    return np.asarray(np.interp(positions, np.arange(len(samples)), samples))


def seamless(samples: ndarray, seam: float = SEAM) -> ndarray:
    """Blend the end of a loop into its start so that repeating it makes no click."""
    n = int(RATE * seam)
    if len(samples) <= 4 * n:
        return samples
    body = samples[: len(samples) - n].copy()
    fade = np.linspace(0.0, 1.0, n, endpoint=False)
    body[:n] = samples[:n] * np.sqrt(fade) + samples[len(samples) - n :] * np.sqrt(1 - fade)
    peak = np.max(np.abs(body))
    return np.asarray(body * (PEAK / peak)) if peak > 0 else body


def layer_weights(rpm: float64 | float) -> ndarray:
    """Equal-power crossfade weights of the four loops for a given rpm (0..1)."""
    rpm = min(max(rpm, CENTERS[0]), CENTERS[-1])
    weights = np.zeros(len(CENTERS))
    for i in range(len(CENTERS) - 1):
        if rpm <= CENTERS[i + 1]:
            t = (rpm - CENTERS[i]) / (CENTERS[i + 1] - CENTERS[i])
            weights[i], weights[i + 1] = np.cos(t * np.pi / 2), np.sin(t * np.pi / 2)
            break
    return weights


def firing_hz(rpm: float) -> float:
    """How often the engine fires per second at this rpm (0..1)."""
    return IDLE_HZ + SPAN_HZ * min(max(rpm, 0.0), 1.0)


class LowPass:
    """Two one-pole low-pass filters in a row (12 dB per octave) that keep their state."""

    def __init__(self) -> None:
        self.state = [0.0, 0.0]

    def process(self, samples: ndarray, cutoff: int | float) -> ndarray:
        """Filter a block of samples with the given cutoff in Hz."""
        alpha = 1 - np.exp(-2 * np.pi * cutoff / RATE)
        a, b = self.state
        out = np.empty(len(samples))
        for i, x in enumerate(samples.tolist()):
            a += alpha * (x - a)
            b += alpha * (a - b)
            out[i] = b
        self.state = [a, b]
        return out


class EngineAudio:
    """Renders the engine in small chunks. The revs and the volume glide within a chunk."""

    def __init__(self, loops: list[ndarray] | None = None) -> None:
        loops = loops or [load_loop(name) for name, _ in LOOPS]
        self.loops = loops
        self.native = [hz for _, hz in LOOPS]
        self.phase = [0.0] * len(loops)
        self.rpm = CENTERS[0]
        self.gain = 0.0
        self.filter = LowPass()

    def render(self, n: int, rpm: float, gain: float) -> ndarray:
        """`n` int16 samples for the given revs (0..1) and gain (0..1)."""
        t = np.linspace(0.0, 1.0, n, endpoint=False)
        gains = self.gain + (gain - self.gain) * t
        weights = [layer_weights(self.rpm), layer_weights(rpm)]
        mix = np.zeros(n)
        for i, loop in enumerate(self.loops):
            rate = firing_hz(self.rpm) / self.native[i]
            rate_end = firing_hz(rpm) / self.native[i]
            rates = rate + (rate_end - rate) * t
            position = self.phase[i] + np.cumsum(rates)
            self.phase[i] = float(position[-1] % len(loop))
            index = np.floor(position).astype(np.int64)
            frac = position - index
            sample = loop[index % len(loop)] * (1 - frac) + loop[(index + 1) % len(loop)] * frac
            w = weights[0][i] + (weights[1][i] - weights[0][i]) * t
            mix += w * sample
        self.rpm, self.gain = rpm, gain
        cutoff = CUTOFF_LOW + (CUTOFF_HIGH - CUTOFF_LOW) * min(max(rpm, 0.0), 1.0)
        soft = np.tanh(self.filter.process(mix * gains, cutoff))
        return np.asarray((soft * 32767 * 0.95).astype(np.int16))


def engine_gain(rpm: float64 | float, power: float) -> float:
    """Volume of the engine: rises with the revs but levels off, so it never gets loud."""
    body = 0.30 + 0.26 * np.sin(min(1.0, rpm / 0.75) * np.pi / 2)
    return float(min(0.6, body * (0.7 + 0.3 * power)))
