"""Tiny synthesized sounds, so no audio files are needed. Silent if there is no audio device."""
import numpy as np
import pygame

RATE = 22050


def _tone(freq, seconds, volume=0.4, noise=False):
    t = np.linspace(0, seconds, int(RATE * seconds), endpoint=False)
    wave = np.random.uniform(-1, 1, t.size) if noise else np.sin(2 * np.pi * freq * t)
    envelope = np.minimum(1.0, t / 0.01) * np.exp(-3.0 * t / seconds)
    return (wave * envelope * volume * 32767).astype(np.int16)


class Sounds:
    def __init__(self):
        self.enabled = False
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=RATE, size=-16, channels=1)
            self.enabled = True
        except pygame.error:
            return
        self.sounds = {
            "tick": pygame.mixer.Sound(buffer=_tone(440, 0.18).tobytes()),
            "go": pygame.mixer.Sound(buffer=_tone(880, 0.5, 0.45).tobytes()),
            "crash": pygame.mixer.Sound(buffer=_tone(0, 0.45, 0.5, noise=True).tobytes()),
        }

    def play(self, name):
        sound = self.sounds.get(name)
        if sound:
            sound.play()
