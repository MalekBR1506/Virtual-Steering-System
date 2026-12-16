import numpy as np
import pygame
import pytest

from game import app as app_module
from game import settings as s
from game import storage, synth
from game.sound import Sounds


def wait_until_silent(channel, seconds=3.0):
    """Fade-outs run in real time: give them a moment to finish."""
    end = pygame.time.get_ticks() + seconds * 1000
    while channel.get_busy() and pygame.time.get_ticks() < end:
        pygame.time.wait(20)
    return not channel.get_busy()


def dominant_frequency(samples):
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
    return np.fft.rfftfreq(len(samples), 1 / synth.RATE)[int(np.argmax(spectrum))]


def test_engine_pitch_rises_with_speed():
    freqs = [synth.engine_frequency(r) for r in (0, 0.25, 0.5, 0.75, 1.0)]
    assert freqs == sorted(freqs) and freqs[0] == pytest.approx(synth.IDLE_HZ)
    assert freqs[-1] == pytest.approx(synth.TOP_HZ)
    assert synth.engine_frequency(0.5, throttle=1) > synth.engine_frequency(0.5)
    assert synth.engine_frequency(5) == synth.engine_frequency(1)      # out of range is clamped


def test_engine_gets_louder_with_speed_and_power():
    assert synth.engine_volume(1.0) > synth.engine_volume(0.0)
    assert synth.engine_volume(0.5, 1.0) > synth.engine_volume(0.5, 0.0)
    assert synth.engine_volume(1, 1) <= 1


def test_rendered_engine_tone_has_the_requested_pitch():
    for freq in (60, 120):
        engine = synth.EngineSynth()
        engine.freq = freq
        samples = np.concatenate([engine.render(2048, freq, 0.4) for _ in range(4)])
        assert samples.dtype == np.int16
        assert dominant_frequency(samples.astype(float)) == pytest.approx(freq, abs=4)


def test_engine_chunks_join_without_clicks_while_the_pitch_changes():
    engine = synth.EngineSynth()
    chunks = [engine.render(2048, f, 0.4) for f in (50, 70, 95, 120, 150, 120, 80)]
    wave = np.concatenate(chunks).astype(float)
    step = np.abs(np.diff(wave))
    seams = [2048 * i for i in range(1, len(chunks))]
    biggest_inside = step.max()
    assert max(step[i - 1] for i in seams) <= biggest_inside      # no jump bigger than usual
    assert max(abs(wave)) < 32768 and max(abs(wave)) > 3000       # loud enough, no clipping


def test_screech_is_high_pitched_and_loops_cleanly():
    wave = synth.screech().astype(float)
    assert 1000 < dominant_frequency(wave) < 3500
    assert abs(wave[0] - wave[-1]) < 0.15 * np.abs(wave).max()    # the loop point is smooth


def test_crash_is_loud_at_first_and_dies_away():
    wave = synth.crash().astype(float)
    first, last = np.abs(wave[:2000]).max(), np.abs(wave[-2000:]).max()
    assert first > 8000 and last < first / 10


def test_music_loop_is_seventeen_seconds_and_not_clipping():
    music = synth.music_loop()
    assert len(music) == synth.music_length() == int(synth.RATE * 60 / synth.BPM * 32)
    assert music.dtype == np.int16
    assert 0.5 < np.abs(music).max() / 32767 <= 1
    rms = np.sqrt(np.mean(music.astype(float) ** 2)) / 32767
    assert 0.05 < rms < 0.5                                       # audible but not a wall of noise
    # every bar has sound, including the very beginning of the loop
    bars = np.array_split(music.astype(float), synth.BARS)
    assert all(np.abs(b).max() > 3000 for b in bars)


def test_music_wraps_around_the_end_of_the_loop():
    buffer = np.zeros(10)
    synth._add(buffer, 8, np.ones(5))
    assert list(buffer) == [1, 1, 1, 0, 0, 0, 0, 0, 1, 1]


@pytest.fixture
def sounds():
    pygame.init()
    snd = Sounds()
    yield snd
    snd.stop_all()


def test_sounds_start_and_stop_with_the_dummy_audio_device(sounds):
    assert sounds.enabled
    for ratio in (0, 0.5, 1):
        sounds.update_engine(ratio, 1.0)
    assert sounds.channels[0].get_busy()
    sounds.stop_engine()
    assert not sounds.channels[0].get_busy()


def test_screech_only_plays_when_braking_at_speed(sounds):
    sounds.update_screech(True, 0.02)
    assert not sounds.channels[1].get_busy()
    sounds.update_screech(True, 0.6)
    assert sounds.channels[1].get_busy()
    sounds.update_screech(False, 0.6)
    assert wait_until_silent(sounds.channels[1])


def test_music_plays_in_the_menu_and_stops_elsewhere(sounds):
    sounds.set_music(True)
    assert sounds.channels[2].get_busy()
    sounds.set_music(False)
    assert wait_until_silent(sounds.channels[2])


def test_mute_silences_everything_and_unmute_brings_the_music_back(sounds):
    sounds.set_music(True)
    sounds.update_engine(0.5, 1)
    sounds.toggle_mute()
    assert sounds.muted and not any(c.get_busy() for c in sounds.channels)
    sounds.update_engine(0.5, 1)
    sounds.play("crash")
    assert not any(c.get_busy() for c in sounds.channels)
    sounds.toggle_mute()
    assert sounds.channels[2].get_busy()


def test_sounds_are_silent_without_an_audio_device(monkeypatch):
    def broken(*args, **kwargs):
        raise pygame.error("no device")

    pygame.mixer.quit()
    monkeypatch.setattr(pygame.mixer, "init", broken)
    snd = Sounds()
    assert not snd.enabled
    snd.play("go")
    snd.update_engine(1, 1)
    snd.update_screech(True, 1)
    snd.set_music(True)
    snd.set_muted(True)
    snd.stop_all()


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k)


def test_m_key_and_speaker_button_toggle_and_save_the_mute_setting():
    app = app_module.App()
    assert not app.sounds.muted
    app.handle_event(key(pygame.K_m))
    assert app.sounds.muted and storage.load_muted() is True
    app.draw()
    button = app.sound_button()
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=button.rect.center))
    assert not app.sounds.muted and storage.load_muted() is False
    pygame.quit()


def test_mute_setting_is_remembered_next_time():
    storage.save_muted(True)
    app = app_module.App()
    assert app.sounds.muted
    pygame.quit()


def test_menu_has_music_and_driving_has_engine_noise():
    app = app_module.App()
    app.update(0.016)
    assert app.sounds.music_wanted
    app.start_game(webcam=False)
    app.update(0.016)
    assert not app.sounds.music_wanted
    app.state = app_module.PLAY
    app.game.speed = s.MAX_SPEED / 2
    app.game.throttle = 1.0
    app.update_audio()
    assert app.sounds.channels[0].get_busy()
    app.game.throttle = -1.0
    app.update_audio()
    assert app.sounds.channels[1].get_busy()              # tyres squeal while braking at speed
    app.state = app_module.PAUSED
    app.update_audio()
    assert not app.sounds.channels[0].get_busy()
    pygame.quit()
