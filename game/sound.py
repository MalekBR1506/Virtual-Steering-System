"""Game audio: engine, brake screech, crash, countdown beeps and menu music.

Everything is generated in code (see game.synth). Silent if there is no audio device.
"""
import threading

import pygame

from game import synth
from game.synth import RATE

CHUNK = 2048            # samples per engine chunk (about 93 ms)
ENGINE, SCREECH, MUSIC = 0, 1, 2     # channels kept for the looping sounds
SCREECH_MIN_SPEED = 0.12             # fraction of top speed needed for the tyres to squeal
MUSIC_VOLUME = 0.32


class Sounds:
    def __init__(self, muted=False):
        self.enabled = False
        self.muted = muted
        self.sounds = {}
        self.music_wanted = False
        self.engine_synth = synth.EngineSynth()
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=RATE, size=-16, channels=1, buffer=512)
            self.enabled = True
        except pygame.error:
            return
        pygame.mixer.set_num_channels(12)
        pygame.mixer.set_reserved(3)
        self.channels = [pygame.mixer.Channel(i) for i in (ENGINE, SCREECH, MUSIC)]
        make = pygame.mixer.Sound
        self.sounds = {
            "tick": make(buffer=synth.beep(440, 0.18).tobytes()),
            "go": make(buffer=synth.beep(880, 0.5, 0.45).tobytes()),
            "crash": make(buffer=synth.crash().tobytes()),
        }
        self.screech_sound = make(buffer=synth.screech().tobytes())
        self.music_data = None    # synthesised in the background: it takes a moment
        self.music_sound = None
        self._music_thread = threading.Thread(target=self._make_music, daemon=True)
        self._music_thread.start()

    def _make_music(self):
        self.music_data = synth.music_loop().tobytes()

    # --- one-shot sounds -------------------------------------------------------

    def play(self, name):
        sound = self.sounds.get(name)
        if sound and not self.muted:
            sound.play()

    # --- mute ------------------------------------------------------------------

    def set_muted(self, muted):
        self.muted = muted
        if not self.enabled:
            return
        if muted:
            for channel in self.channels:
                channel.stop()
            pygame.mixer.stop()
        elif self.music_wanted:
            self._start_music()

    def toggle_mute(self):
        self.set_muted(not self.muted)
        return self.muted

    # --- engine ----------------------------------------------------------------

    def update_engine(self, speed_ratio, throttle):
        """Keep the engine tone going; its pitch follows the speed (0..1 of top speed)."""
        if not self.enabled or self.muted:
            return
        channel = self.channels[ENGINE]
        if channel.get_queue() is not None:
            return                              # the next chunk is already waiting
        chunk = self.engine_synth.render(
            CHUNK, synth.engine_frequency(speed_ratio, throttle),
            synth.engine_volume(speed_ratio, throttle))
        sound = pygame.mixer.Sound(buffer=chunk.tobytes())
        if channel.get_busy():
            channel.queue(sound)
        else:
            channel.play(sound)

    def stop_engine(self):
        if self.enabled:
            self.channels[ENGINE].stop()

    # --- brake screech -----------------------------------------------------------

    def update_screech(self, braking, speed_ratio):
        """Tyres squeal while braking hard at speed."""
        if not self.enabled:
            return
        channel = self.channels[SCREECH]
        if braking and speed_ratio > SCREECH_MIN_SPEED and not self.muted:
            channel.set_volume(min(1.0, 0.35 + speed_ratio))
            if not channel.get_busy():
                channel.play(self.screech_sound, loops=-1)
        elif channel.get_busy():
            channel.fadeout(120)

    # --- music -----------------------------------------------------------------

    def set_music(self, wanted):
        """Play (or stop) the looping menu music."""
        if wanted == self.music_wanted:
            return
        self.music_wanted = wanted
        if not self.enabled:
            return
        if wanted:
            if not self.muted:
                self._start_music()
        else:
            self.channels[MUSIC].fadeout(500)

    def _start_music(self):
        if self.music_sound is None:
            self._music_thread.join()            # normally long done by now
            self.music_sound = pygame.mixer.Sound(buffer=self.music_data)
        channel = self.channels[MUSIC]
        channel.set_volume(MUSIC_VOLUME)
        if not channel.get_busy():
            channel.play(self.music_sound, loops=-1)

    def stop_all(self):
        self.music_wanted = False
        if self.enabled:
            for channel in self.channels:
                channel.stop()
