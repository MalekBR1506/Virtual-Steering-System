"""Sound synthesis with numpy. Every sound in the game is generated here, so the
game needs no audio files. Functions return int16 mono samples at RATE Hz."""
import numpy as np

RATE = 22050
TWO_PI = 2 * np.pi

IDLE_HZ = 42.0
TOP_HZ = 192.0


def to_int16(wave, peak=1.0):
    """Scale a float wave so its loudest point is `peak` (0..1) of full scale."""
    top = float(np.max(np.abs(wave))) if len(wave) else 0.0
    if top > 0:
        wave = wave / top
    return (np.clip(wave * peak, -1, 1) * 32767).astype(np.int16)


def midi_hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


# --- engine ------------------------------------------------------------------

def engine_frequency(speed_ratio, throttle=0.0):
    """Firing frequency of the engine for a speed between 0 (standing) and 1 (top speed)."""
    ratio = max(0.0, min(1.0, speed_ratio))
    boost = 1.0 + 0.06 * max(0.0, min(1.0, throttle))   # revs rise a little under power
    return (IDLE_HZ + (TOP_HZ - IDLE_HZ) * ratio ** 0.75) * boost


def engine_volume(speed_ratio, throttle=0.0):
    ratio = max(0.0, min(1.0, speed_ratio))
    return 0.22 + 0.18 * ratio + 0.12 * max(0.0, min(1.0, throttle))


class EngineSynth:
    """Makes an engine tone in small chunks whose pitch can change from chunk to chunk.

    The phase carries over between chunks and the pitch glides from the old to the
    new value, so there are no clicks while the speed changes.
    """

    HARMONICS = (1.0, 0.65, 0.5, 0.32, 0.22, 0.14)

    def __init__(self, seed=1):
        self.phase = 0.0
        self.freq = IDLE_HZ
        self.volume = 0.2
        self.rng = np.random.default_rng(seed)

    def render(self, n, freq, volume):
        freqs = np.linspace(self.freq, freq, n, endpoint=False)
        volumes = np.linspace(self.volume, volume, n, endpoint=False)
        phases = self.phase + np.cumsum(TWO_PI * freqs / RATE)
        self.phase = float(phases[-1] % (TWO_PI * 2))   # keeps the half-rate wobble continuous
        self.freq, self.volume = freq, volume
        wave = sum(a * np.sin((k + 1) * phases) for k, a in enumerate(self.HARMONICS))
        wave = wave / sum(self.HARMONICS)
        wave *= 0.82 + 0.18 * np.sin(phases * 0.5)          # uneven firing
        wave += 0.04 * self.rng.uniform(-1, 1, n)
        return (np.clip(wave * volumes, -1, 1) * 32767).astype(np.int16)


# --- effects -----------------------------------------------------------------

def screech(seconds=0.6, seed=3):
    """Tyre screech: filtered noise with a wobble. Loops without a click."""
    rng = np.random.default_rng(seed)
    n = int(RATE * seconds)
    freqs = np.fft.rfftfreq(n, 1 / RATE)
    band = np.exp(-(((freqs - 1700) / 650) ** 2)) + 0.35 * np.exp(-(((freqs - 3100) / 500) ** 2))
    spectrum = band * np.exp(1j * rng.uniform(0, TWO_PI, len(freqs)))
    wave = np.fft.irfft(spectrum, n)                        # circular, so it loops cleanly
    t = np.arange(n) / RATE
    wobble = 0.72 + 0.28 * np.sin(TWO_PI * round(9 * seconds) / seconds * t)
    return to_int16(wave * wobble, 0.55)


def crash(seconds=0.9, seed=5):
    """Impact: a burst of dull noise on top of a falling thud."""
    rng = np.random.default_rng(seed)
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    noise = rng.uniform(-1, 1, n)
    kernel = np.ones(6) / 6                                 # takes the harshness off
    noise = np.convolve(noise, kernel, mode="same") * np.exp(-6 * t)
    thud = np.sin(TWO_PI * np.cumsum(150 * np.exp(-5 * t) + 32) / RATE) * np.exp(-3.5 * t)
    attack = np.minimum(1, t / 0.004)
    return to_int16((noise * 0.8 + thud * 1.1) * attack, 0.9)


def beep(freq, seconds, volume=0.4):
    """A short soft beep for the countdown."""
    t = np.arange(int(RATE * seconds)) / RATE
    envelope = np.minimum(1.0, t / 0.01) * np.exp(-3.0 * t / seconds)
    return (np.sin(TWO_PI * freq * t) * envelope * volume * 32767).astype(np.int16)


# --- menu music --------------------------------------------------------------

BPM = 112
CHORDS = [(45, (0, 3, 7)), (41, (0, 4, 7)), (48, (0, 4, 7)), (43, (0, 4, 7))]  # Am F C G
BARS = 8


def music_length():
    """Number of samples in one loop of the menu music."""
    return int(RATE * 60 / BPM * 4 * BARS)


def _add(buffer, start, wave):
    """Mix `wave` into the looping buffer at `start`, wrapping around at the end."""
    n = len(buffer)
    start %= n
    end = start + len(wave)
    if end <= n:
        buffer[start:end] += wave
    else:
        split = n - start
        buffer[start:] += wave[:split]
        buffer[:end - n] += wave[split:]


def _note(freq, seconds, kind="saw", attack=0.005, decay=4.0):
    t = np.arange(int(RATE * seconds)) / RATE
    phase = freq * t
    if kind == "saw":
        wave = 2 * (phase % 1) - 1
    elif kind == "square":
        wave = np.sign(np.sin(TWO_PI * phase)) * 0.6
    else:
        wave = np.sin(TWO_PI * phase)
    return wave * np.minimum(1.0, t / attack) * np.exp(-decay * t / seconds)


def music_loop():
    """About 17 seconds of driving synth music that repeats seamlessly."""
    beat = 60 / BPM
    sixteenth = int(RATE * beat / 4)
    buffer = np.zeros(music_length())
    for bar in range(BARS):
        root, chord = CHORDS[bar % len(CHORDS)]
        bar_start = int(RATE * beat * 4 * bar)
        # pad: long soft chord
        for interval in chord:
            _add(buffer, bar_start, 0.07 * _note(midi_hz(root + 12 + interval), beat * 4, "sine",
                                                 attack=0.2, decay=0.8))
        for step in range(16):
            start = bar_start + step * sixteenth
            if step % 2 == 0:                                # bass on every eighth
                _add(buffer, start, 0.22 * _note(midi_hz(root), beat / 2, "saw", decay=3.0))
            tone = chord[(step * 3) % len(chord)] + (24 if step % 4 else 12)
            _add(buffer, start, 0.09 * _note(midi_hz(root + tone), beat / 3, "square", decay=5.0))
            if step % 4 == 0:                                # kick on every beat
                t = np.arange(int(RATE * 0.2)) / RATE
                kick = np.sin(TWO_PI * np.cumsum(120 * np.exp(-22 * t) + 42) / RATE)
                _add(buffer, start, 0.5 * kick * np.exp(-9 * t))
            if step % 4 == 2:                                # hi-hat between the beats
                rng = np.random.default_rng(step + bar)
                n = int(RATE * 0.05)
                hat = rng.uniform(-1, 1, n) * np.exp(-60 * np.arange(n) / RATE)
                _add(buffer, start, 0.07 * hat)
    return to_int16(buffer, 0.8)
