"""Game audio: recorded engine, gears, tyres, wind, passing cars, crash and menu music.

The engine uses real recorded loops (game.engine_audio); the other sounds are generated
in code (game.synth). Silent if there is no audio device.
"""

from __future__ import annotations

import math
import threading

import numpy as np
import pygame
from numpy import ndarray
from pygame.mixer import Sound

from virtual_steering.game import synth
from virtual_steering.game.engine_audio import EngineAudio, engine_gain, load_wav
from virtual_steering.game.engine_model import Drivetrain
from virtual_steering.game.synth import RATE, to_int16
from virtual_steering.paths import resource_path

FORMAT = (RATE, -16, 1)  # the mixer format every sound is made for
CHUNK = 1024  # samples per engine chunk (about 46 ms)
ENGINE, SQUEAL, MUSIC, WIND, HISS, SCRUB = range(6)  # channels kept for the looping sounds
RESERVED = 6
MASTER_CAP = 0.8  # the volume slider's 100% is this fraction of full scale
DEFAULT_VOLUME = 0.7
MUSIC_VOLUME = 0.32
SQUEAL_FROM = 0.5  # the tyres only squeal above this fraction of top speed
SQUEAL_MAX = 0.55  # loudest squeal (the recording itself is already quiet-peaked)
HISS_MAX = 0.12  # the faint hiss of light braking
SCRUB_MAX = 0.07  # the barely audible scrub in a sharp turn at speed
WIND_MAX = 0.35
WHOOSH_VOLUME = 0.35
FADE_MS = 150  # fade when muting or stopping a sound


def smoothstep(value: int | float, low: float, high: float) -> float:
    """0 below `low`, 1 above `high`, and a smooth S-curve in between."""
    t = min(1.0, max(0.0, (value - low) / (high - low)))
    return t * t * (3 - 2 * t)


def approach(value: float, target: float, rate: float, dt: float) -> float:
    """Move `value` towards `target` smoothly (exponentially), so levels never jump."""
    return value + (target - value) * (1 - math.exp(-rate * dt))


class Sounds:
    """All game sounds. Silent (but safe to call) when there is no audio device."""

    def __init__(self, muted: bool = False, volume: float = DEFAULT_VOLUME) -> None:
        self.enabled = False
        self.muted = muted
        self.volume = min(1.0, max(0.0, volume))
        self.sounds: dict[str, Sound] = {}
        self.music_wanted = False
        self.drivetrain = Drivetrain()
        self.engine: EngineAudio | None = None
        self.brake_time = 0.0
        self.wind_level = 0.0
        self.hiss_level = self.squeal_level = self.scrub_level = 0.0
        self.hiss_sound: Sound | None = None
        self.squeal_sound: Sound | None = None
        self.scrub_sound: Sound | None = None
        self.stereo = False
        try:
            # pygame.init() opens the mixer as 44.1 kHz stereo; all our sounds are mono at RATE,
            # and played in the wrong format they come out several times too fast and high.
            if pygame.mixer.get_init() != FORMAT:
                pygame.mixer.quit()
                pygame.mixer.init(
                    frequency=RATE, size=-16, channels=1, buffer=512, allowedchanges=0
                )  # SDL converts for the device if needed
            self.stereo = pygame.mixer.get_init()[2] == 2
            self.enabled = True
        except pygame.error:
            return
        pygame.mixer.set_num_channels(12)
        pygame.mixer.set_reserved(RESERVED)
        self.channels = [pygame.mixer.Channel(i) for i in range(RESERVED)]
        make = self.make_sound
        self.sounds = {
            "tick": make(synth.beep(440, 0.18)),
            "go": make(synth.beep(880, 0.5, 0.45)),
            "crash": make(synth.crash()),
            "whoosh": make(synth.whoosh()),
        }
        self.hiss_sound = make(synth.brake_hiss())
        try:
            recording = load_wav(resource_path("assets", "sounds", "tyres", "squeal.wav"))
            self.squeal_sound = make(to_int16(recording, 0.8))
            self.scrub_sound = make(to_int16(synth.soften(recording), 0.8))
        except (OSError, ValueError, EOFError):  # a missing file: no squeal, no crash
            pass
        self.wind_sound = make(synth.wind())
        self.music_data: ndarray | None = None  # synthesised in the background: it takes a moment
        self.music_sound: Sound | None = None
        self._music_thread = threading.Thread(target=self._make_music, daemon=True)
        self._music_thread.start()
        try:
            self.engine = EngineAudio()
        except (OSError, ValueError, EOFError):  # a missing or broken loop: no engine sound
            self.engine = None
        self.apply_volume()

    def make_sound(self, samples: ndarray) -> Sound:
        """A pygame Sound from mono int16 samples (doubled up if the mixer is stereo)."""
        if self.stereo:
            samples = np.repeat(samples, 2)
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _make_music(self) -> None:
        self.music_data = synth.music_loop()

    @property
    def master(self) -> float:
        """The volume actually sent to the mixer."""
        return self.volume * MASTER_CAP

    def set_volume(self, volume: int | float) -> None:
        """Set the master volume, 0..1."""
        self.volume = min(1.0, max(0.0, volume))
        self.apply_volume()

    def apply_volume(self) -> None:
        """Push the volume to every sound and channel."""
        if not self.enabled:
            return
        for name, level in (("tick", 0.8), ("go", 0.8), ("crash", 1.0), ("whoosh", 1.0)):
            self.sounds[name].set_volume(level * self.master)
        self.channels[ENGINE].set_volume(self.master)
        self.channels[MUSIC].set_volume(MUSIC_VOLUME * self.master / MASTER_CAP)
        self.channels[WIND].set_volume(self.wind_level * self.master)

    def play(self, name: str, volume: float = 1.0) -> None:
        """Play a one-shot sound by name."""
        sound = self.sounds.get(name)
        if sound and not self.muted:
            sound.set_volume(volume * self.master)
            sound.play()

    def set_muted(self, muted: bool) -> None:
        """Mute or unmute everything."""
        self.muted = muted
        if not self.enabled:
            return
        if muted:
            for channel in self.channels:
                channel.fadeout(FADE_MS)  # fade out instead of cutting: no click
            pygame.mixer.fadeout(FADE_MS)
        elif self.music_wanted:
            self._start_music()

    def toggle_mute(self) -> bool:
        """Flip the mute state and return the new one."""
        self.set_muted(not self.muted)
        return self.muted

    @property
    def rpm(self) -> float:
        """Engine revs, 0..1."""
        return self.drivetrain.rpm

    @property
    def gear(self) -> int:
        """The current gear."""
        return self.drivetrain.gear

    def update_engine(
        self, speed_ratio: int | float, throttle: int | float, dt: float = 1 / 60
    ) -> None:
        """Rev the engine by the speed and throttle (speed is 0..1 of top speed)."""
        self.drivetrain.update(dt, speed_ratio, throttle)
        if not self.enabled or self.muted or self.engine is None:
            return
        channel = self.channels[ENGINE]
        gain = engine_gain(self.drivetrain.rpm, self.drivetrain.power)
        for _ in range(3):  # keep about two chunks buffered
            if channel.get_queue() is not None:
                break
            sound = self.make_sound(self.engine.render(CHUNK, self.drivetrain.rpm, gain))
            if channel.get_busy():
                channel.queue(sound)
            else:
                channel.play(sound)

    def stop_engine(self) -> None:
        """Switch the engine off; the next start begins at idle in first gear."""
        if self.drivetrain.gear != 1 or self.drivetrain.rpm > 0.13 or self.drivetrain.shifts:
            self.drivetrain = Drivetrain()
        if self.enabled and self.channels[ENGINE].get_busy():
            self.channels[ENGINE].fadeout(FADE_MS)
            if self.engine is not None:
                self.engine = EngineAudio(self.engine.loops)

    def update_brakes(self, braking: bool, speed_ratio: int | float, dt: float = 1 / 60) -> None:
        """Brake sounds. Light braking is only a faint hiss; the tyres squeal only when braking
        hard at high speed, and the squeal grows and fades smoothly (never a sudden screech)."""
        self.brake_time = self.brake_time + dt if braking else 0.0
        speed = min(1.0, max(0.0, speed_ratio))
        hiss = 0.0 if not braking else HISS_MAX * min(1.0, speed * 2.0)
        squeal = 0.0
        if braking:
            force = smoothstep(speed, SQUEAL_FROM, 1.0)  # more speed = harder braking
            squeal = SQUEAL_MAX * force * smoothstep(self.brake_time, 0.4, 1.6)
        self.hiss_level = approach(
            self.hiss_level, hiss, 3.0 if hiss > self.hiss_level else 6.0, dt
        )
        self.squeal_level = approach(
            self.squeal_level, squeal, 1.6 if squeal > self.squeal_level else 4.0, dt
        )
        self._loop(HISS, self.hiss_sound, self.hiss_level)
        self._loop(SQUEAL, self.squeal_sound, self.squeal_level)

    def update_scrub(
        self, steer: int | float, speed_ratio: int | float, dt: float = 1 / 60
    ) -> None:
        """Steering is silent, except for a barely audible tyre scrub in a sharp turn at speed."""
        target = SCRUB_MAX * smoothstep(abs(steer), 0.6, 1.0) * smoothstep(speed_ratio, 0.7, 1.0)
        self.scrub_level = approach(
            self.scrub_level, target, 2.0 if target > self.scrub_level else 4.0, dt
        )
        self._loop(SCRUB, self.scrub_sound, self.scrub_level)

    def _loop(self, channel_number: int, sound: Sound | None, level: float) -> None:
        """Play a looping sound at a smoothly changing level; stop it only once it is silent."""
        if not self.enabled or sound is None:
            return
        channel = self.channels[channel_number]
        if self.muted or level < 0.002:
            if channel.get_busy() and not self.muted:
                channel.stop()  # already silent: nothing to click
            return
        channel.set_volume(level * self.master)
        if not channel.get_busy():
            channel.play(sound, loops=-1)

    def update_wind(self, speed_ratio: int | float) -> None:
        """Light wind and road noise that grows with speed."""
        if not self.enabled:
            return
        channel = self.channels[WIND]
        target = 0.0 if self.muted else WIND_MAX * min(1.0, max(0.0, speed_ratio)) ** 1.5
        self.wind_level += (target - self.wind_level) * 0.1
        if self.wind_level > 0.01:
            channel.set_volume(self.wind_level * self.master)
            if not channel.get_busy():
                channel.play(self.wind_sound, loops=-1)
        elif channel.get_busy():
            channel.stop()

    def whoosh(self, closeness: int | float = 1.0) -> None:
        """A car goes past. `closeness` 0..1 makes it louder when it is faster or nearer."""
        self.play("whoosh", WHOOSH_VOLUME * min(1.0, max(0.15, closeness)))

    def set_music(self, wanted: bool) -> None:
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

    def _start_music(self) -> None:
        if self.music_sound is None:
            self._music_thread.join()  # normally long done by now
            assert self.music_data is not None
            self.music_sound = self.make_sound(self.music_data)
        channel = self.channels[MUSIC]
        channel.set_volume(MUSIC_VOLUME * self.master / MASTER_CAP)
        if not channel.get_busy():
            channel.play(self.music_sound, loops=-1)

    def stop_all(self) -> None:
        """Silence every sound."""
        self.music_wanted = False
        if self.enabled:
            for channel in self.channels:
                channel.stop()
