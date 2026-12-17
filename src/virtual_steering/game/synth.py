"""Sound synthesis with numpy: tyres, wind, whoosh, crash, beeps and the menu music.
The engine is different: it uses recorded loops (see game.engine_audio).
Functions return int16 mono samples at RATE Hz."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from numpy import ndarray

RATE = 22050
TWO_PI = 2 * np.pi


def to_int16(wave: ndarray, peak: float = 1.0) -> ndarray:
    """Scale a float wave so its loudest point is `peak` (0..1) of full scale."""
    top = float(np.max(np.abs(wave))) if len(wave) else 0.0
    if top > 0:
        wave = wave / top
    return np.asarray((np.clip(wave * peak, -1, 1) * 32767).astype(np.int16))


def midi_hz(note: int) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


# --- effects -----------------------------------------------------------------


def shaped_noise(seconds: float, shape: Callable[[ndarray], ndarray], seed: int) -> ndarray:
    """Noise whose spectrum follows shape(frequencies). Circular, so it loops without a click."""
    rng = np.random.default_rng(seed)
    n = int(RATE * seconds)
    freqs = np.fft.rfftfreq(n, 1 / RATE)
    spectrum = shape(freqs) * np.exp(1j * rng.uniform(0, TWO_PI, len(freqs)))
    spectrum[0] = 0
    return np.asarray(np.fft.irfft(spectrum, n))


def brake_hiss(seconds: float = 2.0, seed: int = 3) -> ndarray:
    """The soft hiss of brakes being applied: airy noise (no tone). Loops cleanly."""

    def shape(f: ndarray) -> ndarray:
        return np.asarray(np.exp(-(((f - 2600) / 1700) ** 2)) * np.minimum(1, f / 600))

    return to_int16(shaped_noise(seconds, shape, seed), 0.5)


def soften(samples: ndarray, cutoff: float = 750.0) -> ndarray:
    """Take the brightness off a sound with a smooth low-pass (works on loops: it is circular)."""
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(len(samples), 1 / RATE)
    return np.asarray(np.fft.irfft(spectrum / (1 + (freqs / cutoff) ** 2), len(samples)))


def wind(seconds: float = 4.0, seed: int = 11) -> ndarray:
    """Light wind and road rumble: low, airy noise. Loops cleanly."""

    def shape(f: ndarray) -> ndarray:
        return np.asarray(1 / (1 + (np.maximum(f, 1) / 350) ** 1.6) * np.minimum(1, f / 40))

    return to_int16(shaped_noise(seconds, shape, seed), 0.5)


def whoosh(seconds: float = 0.7, seed: int = 7) -> ndarray:
    """A car going past: noise that sweeps up and down in pitch and swells and fades."""
    rng = np.random.default_rng(seed)
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    noise = rng.uniform(-1, 1, n)
    centre = 500 + 1500 * np.sin(np.pi * t / seconds) ** 2  # rises, then falls again
    # a moving band of the noise: smooth it with a window whose width follows the sweep
    low = np.convolve(noise, np.ones(24) / 24, mode="same")
    mid = np.convolve(noise, np.ones(8) / 8, mode="same")
    mix = np.clip((centre - 500) / 1500, 0, 1)
    wave = low * (1 - mix) + mid * mix
    envelope = np.sin(np.pi * t / seconds) ** 2
    return to_int16(wave * envelope, 0.5)


def crash(seconds: float = 0.9, seed: int = 5) -> ndarray:
    """Impact: a burst of dull noise on top of a falling thud."""
    rng = np.random.default_rng(seed)
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    noise = rng.uniform(-1, 1, n)
    kernel = np.ones(6) / 6  # takes the harshness off
    noise = np.convolve(noise, kernel, mode="same") * np.exp(-6 * t)
    thud = np.sin(TWO_PI * np.cumsum(150 * np.exp(-5 * t) + 32) / RATE) * np.exp(-3.5 * t)
    attack = np.minimum(1, t / 0.004)
    return to_int16((noise * 0.8 + thud * 1.1) * attack, 0.9)


def beep(freq: int, seconds: float, volume: float = 0.4) -> ndarray:
    """A short soft beep for the countdown."""
    t = np.arange(int(RATE * seconds)) / RATE
    envelope = np.minimum(1.0, t / 0.01) * np.exp(-3.0 * t / seconds)
    return np.asarray((np.sin(TWO_PI * freq * t) * envelope * volume * 32767).astype(np.int16))


# --- menu music --------------------------------------------------------------

BPM = 112
CHORDS = [(45, (0, 3, 7)), (41, (0, 4, 7)), (48, (0, 4, 7)), (43, (0, 4, 7))]  # Am F C G
BARS = 8


def music_length() -> int:
    """Number of samples in one loop of the menu music."""
    return int(RATE * 60 / BPM * 4 * BARS)


def _add(buffer: ndarray, start: int, wave: ndarray) -> None:
    """Mix `wave` into the looping buffer at `start`, wrapping around at the end."""
    n = len(buffer)
    start %= n
    end = start + len(wave)
    if end <= n:
        buffer[start:end] += wave
    else:
        split = n - start
        buffer[start:] += wave[:split]
        buffer[: end - n] += wave[split:]


def _note(
    freq: float, seconds: float, kind: str = "saw", attack: float = 0.005, decay: float = 4.0
) -> ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    phase = freq * t
    if kind == "saw":
        wave = 2 * (phase % 1) - 1
    elif kind == "square":
        wave = np.sign(np.sin(TWO_PI * phase)) * 0.6
    else:
        wave = np.sin(TWO_PI * phase)
    return wave * np.minimum(1.0, t / attack) * np.exp(-decay * t / seconds)


def music_loop() -> ndarray:
    """About 17 seconds of driving synth music that repeats seamlessly."""
    beat = 60 / BPM
    sixteenth = int(RATE * beat / 4)
    buffer = np.zeros(music_length())
    for bar in range(BARS):
        root, chord = CHORDS[bar % len(CHORDS)]
        bar_start = int(RATE * beat * 4 * bar)
        # pad: long soft chord
        for interval in chord:
            _add(
                buffer,
                bar_start,
                0.07
                * _note(midi_hz(root + 12 + interval), beat * 4, "sine", attack=0.2, decay=0.8),
            )
        for step in range(16):
            start = bar_start + step * sixteenth
            if step % 2 == 0:  # bass on every eighth
                _add(buffer, start, 0.22 * _note(midi_hz(root), beat / 2, "saw", decay=3.0))
            tone = chord[(step * 3) % len(chord)] + (24 if step % 4 else 12)
            _add(buffer, start, 0.09 * _note(midi_hz(root + tone), beat / 3, "square", decay=5.0))
            if step % 4 == 0:  # kick on every beat
                t = np.arange(int(RATE * 0.2)) / RATE
                kick = np.sin(TWO_PI * np.cumsum(120 * np.exp(-22 * t) + 42) / RATE)
                _add(buffer, start, 0.5 * kick * np.exp(-9 * t))
            if step % 4 == 2:  # hi-hat between the beats
                rng = np.random.default_rng(step + bar)
                n = int(RATE * 0.05)
                hat = rng.uniform(-1, 1, n) * np.exp(-60 * np.arange(n) / RATE)
                _add(buffer, start, 0.07 * hat)
    return to_int16(buffer, 0.8)
