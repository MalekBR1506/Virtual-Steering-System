import numpy as np
import pygame
import pytest

from virtual_steering.game import app as app_module
from virtual_steering.game import settings as s
from virtual_steering.game import storage, synth
from virtual_steering.game.engine_audio import (
    LOOPS,
    EngineAudio,
    LowPass,
    engine_gain,
    firing_hz,
    layer_weights,
    load_loop,
    load_wav,
)
from virtual_steering.game.engine_model import IDLE_RPM, Drivetrain
from virtual_steering.paths import resource_path
from virtual_steering.game.sound import HISS, HISS_MAX, SCRUB, SCRUB_MAX, SQUEAL, SQUEAL_MAX, Sounds


def wait_until_silent(channel, seconds=3.0):
    """Fade-outs run in real time: give them a moment to finish."""
    end = pygame.time.get_ticks() + seconds * 1000
    while channel.get_busy() and pygame.time.get_ticks() < end:
        pygame.time.wait(20)
    return not channel.get_busy()


def dominant_frequency(samples):
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
    return np.fft.rfftfreq(len(samples), 1 / synth.RATE)[int(np.argmax(spectrum))]


def firing_pitch(samples):
    """The strongest frequency between 25 and 220 Hz: the engine's firing rate."""
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
    freqs = np.fft.rfftfreq(len(samples), 1 / synth.RATE)
    band = (freqs > 25) & (freqs < 220)
    return freqs[band][int(np.argmax(spectrum[band]))]


def steady(rpm, chunks=24, gain=0.5):
    engine = EngineAudio()
    wave = np.concatenate([engine.render(1024, rpm, gain) for _ in range(chunks)])
    return wave[4 * 1024:].astype(float)               # skip the glide from the start values


# --- the recorded engine -----------------------------------------------------------------

def test_the_four_recorded_loops_load_and_loop_smoothly():
    assert [name for name, _ in LOOPS] == ["idle", "low", "mid", "high"]
    for name, _ in LOOPS:
        loop = load_loop(name)
        assert 0.4 < len(loop) / synth.RATE < 1.0               # real recordings, under a second
        assert np.max(np.abs(loop)) == pytest.approx(0.5)
        # the end flows into the start: no bigger a jump than anywhere else in the sound
        assert abs(loop[0] - loop[-1]) <= np.max(np.abs(np.diff(loop)))


def test_the_synthesised_engine_tone_is_gone():
    for name in ("EngineSynth", "engine_frequency", "engine_volume", "screech"):
        assert not hasattr(synth, name)


def test_crossfade_weights_are_equal_power_and_move_from_idle_to_high():
    previous = None
    for rpm in np.linspace(0, 1, 41):
        weights = layer_weights(rpm)
        assert np.sum(weights ** 2) == pytest.approx(1.0)
        assert np.count_nonzero(weights > 1e-9) <= 2            # only two neighbours at a time
        centre = np.sum(weights ** 2 * np.arange(4))
        assert previous is None or centre >= previous - 1e-9
        previous = centre
    assert layer_weights(0.0)[0] == 1 and layer_weights(1.0)[3] == 1


def test_pitch_rises_with_the_revs():
    pitches = [firing_pitch(steady(rpm)) for rpm in (0.12, 0.4, 0.7, 1.0)]
    assert pitches == sorted(pitches) and pitches[-1] > pitches[0] * 1.5


def test_pitch_shift_stays_moderate():
    ratio = firing_hz(1.0) / firing_hz(0.0)
    assert 2.0 < ratio < 4.0


def test_engine_chunks_join_without_clicks_while_the_revs_change():
    engine = EngineAudio()
    rpms = (0.12, 0.3, 0.6, 0.9, 0.75, 0.5, 0.2)
    chunks = [engine.render(1024, rpm, 0.5) for rpm in rpms]
    wave = np.concatenate(chunks).astype(float)
    step = np.abs(np.diff(wave))
    seams = [1024 * i for i in range(1, len(chunks))]
    assert max(step[i - 1] for i in seams) <= step.max()


def test_high_revs_are_soft_not_piercing():
    low, high = steady(0.12), steady(1.0)

    def share_above(wave, hz):
        spectrum = np.abs(np.fft.rfft(wave)) ** 2
        freqs = np.fft.rfftfreq(len(wave), 1 / synth.RATE)
        return spectrum[freqs > hz].sum() / spectrum.sum()
    assert share_above(high, 5000) < 0.01                       # almost nothing up there
    assert share_above(high, 2500) < 0.05
    assert share_above(low, 2500) < 0.05


def test_the_low_pass_filter_closes_down_harsh_sound_and_opens_with_the_revs():
    noise = np.random.default_rng(1).uniform(-1, 1, 8192)

    def level_above_4k(cutoff):
        out = LowPass().process(noise, cutoff)
        spectrum = np.abs(np.fft.rfft(out)) ** 2
        freqs = np.fft.rfftfreq(len(out), 1 / synth.RATE)
        return spectrum[freqs > 4000].sum() / spectrum.sum()
    assert level_above_4k(1400) < level_above_4k(3600) < 0.5
    assert level_above_4k(1400) < 0.05


def test_engine_never_gets_loud():
    top = max(np.abs(steady(rpm, gain=engine_gain(rpm, 1.0))).max() for rpm in (0.12, 0.6, 1.0))
    assert top < 0.45 * 32767
    gains = [engine_gain(r, 1.0) for r in np.linspace(0, 1, 21)]
    assert max(gains) <= 0.6 and gains == sorted(gains)
    assert engine_gain(0.5, 0.0) < engine_gain(0.5, 1.0)          # lifting off is quieter


# --- gears -------------------------------------------------------------------------------------

def accelerate(seconds=4.2, throttle=1.0):
    car = Drivetrain()
    log = []
    for i in range(int(seconds * 60)):
        speed = min(1.0, i / (4.1 * 60))
        car.update(1 / 60, speed, throttle)
        log.append((car.rpm, car.gear))
    return car, log


def test_gears_go_one_to_five_and_the_revs_dip_at_every_shift():
    car, log = accelerate()
    assert [g for g in dict.fromkeys(g for _, g in log)] == [1, 2, 3, 4, 5]
    rpms = [r for r, _ in log]
    changes = [i for i in range(1, len(log)) if log[i][1] != log[i - 1][1]]
    assert car.shifts == 4 and len(changes) == 4
    for k in changes:                          # a clear but small drop, then it rises again
        peak, dip = max(rpms[k - 5:k + 1]), min(rpms[k:k + 30])
        assert 0.02 < peak - dip < 0.4
        assert max(rpms[k:k + 60]) > dip + 0.02
    assert max(rpms) <= 1.0 and rpms[0] < 0.2


def test_power_dips_while_the_gear_changes():
    car = Drivetrain()
    for i in range(80):
        car.update(1 / 60, i / 80 * 0.3, 1.0)
    powers = []
    for i in range(30):
        car.update(1 / 60, 0.3 + i * 0.001, 1.0)
        powers.append(car.power)
    assert car.shifting or min(powers) < 0.85


def test_standing_still_idles_and_pulling_away_revs_up_first():
    car = Drivetrain()
    for _ in range(120):
        car.update(1 / 60, 0.0, 0.0)
    assert car.rpm == pytest.approx(IDLE_RPM, abs=0.01) and car.gear == 1
    for _ in range(40):
        car.update(1 / 60, 0.0, 1.0)                    # throttle at a standstill
    assert car.rpm > 0.35


def test_slowing_down_changes_down_and_lowers_the_revs():
    car, _ = accelerate()
    assert car.gear == 5
    for i in range(240):
        car.update(1 / 60, max(0.0, 1.0 - i / 160), 0.0)
    assert car.gear == 1 and car.rpm < 0.2


# --- the other sounds --------------------------------------------------------------------------

def test_the_squeal_is_a_real_recording_that_loops_smoothly():
    squeal = load_wav(resource_path("assets", "sounds", "tyres", "squeal.wav"))
    assert 2.5 < len(squeal) / synth.RATE < 4.0                 # a few seconds of real sound
    assert np.max(np.abs(squeal)) == pytest.approx(0.5)
    assert abs(squeal[0] - squeal[-1]) <= np.max(np.abs(np.diff(squeal)))
    assert 500 < dominant_frequency(squeal) < 4000              # a squeal, not a rumble


def test_the_scrub_is_a_duller_copy_of_the_recording():
    squeal = load_wav(resource_path("assets", "sounds", "tyres", "squeal.wav"))
    scrub = synth.soften(squeal)

    def centroid(wave):
        spectrum = np.abs(np.fft.rfft(wave))
        return (spectrum * np.fft.rfftfreq(len(wave), 1 / synth.RATE)).sum() / spectrum.sum()
    assert centroid(scrub) < 0.75 * centroid(squeal) and len(scrub) == len(squeal)


def test_brake_hiss_is_airy_noise_not_a_tone():
    hiss = synth.brake_hiss().astype(float)
    spectrum = np.abs(np.fft.rfft(hiss))
    freqs = np.fft.rfftfreq(len(hiss), 1 / synth.RATE)
    band = spectrum[(freqs > 1500) & (freqs < 3500)]
    assert band.max() < 4 * np.median(band)                     # no sharp peak: it is noise
    assert abs(hiss[0] - hiss[-1]) < 0.3 * np.abs(hiss).max()


def test_wind_is_low_and_airy_and_loops_cleanly():
    wave = synth.wind().astype(float)
    spectrum = np.abs(np.fft.rfft(wave)) ** 2
    freqs = np.fft.rfftfreq(len(wave), 1 / synth.RATE)
    assert spectrum[freqs < 800].sum() > 0.8 * spectrum.sum()
    assert abs(wave[0] - wave[-1]) < 0.3 * np.abs(wave).max()


def test_whoosh_swells_and_fades_without_clicks():
    wave = synth.whoosh().astype(float)
    assert abs(wave[0]) < 500 and abs(wave[-1]) < 500
    assert np.abs(wave[len(wave) // 3:2 * len(wave) // 3]).max() > 5 * np.abs(wave[:300]).max()
    assert len(wave) / synth.RATE < 1.0                         # a short whoosh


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
    assert sounds.enabled and sounds.engine is not None
    for ratio in (0, 0.5, 1):
        sounds.update_engine(ratio, 1.0)
    assert sounds.channels[0].get_busy()
    sounds.stop_engine()
    assert wait_until_silent(sounds.channels[0])                   # fades out, no click
    assert sounds.gear == 1 and sounds.rpm == pytest.approx(IDLE_RPM)      # back to idle


def brake(sounds, seconds, speed, braking=True, steps=None):
    """Brake for a while; returns the squeal level after every frame."""
    levels = []
    for _ in range(int(seconds * 60)):
        sounds.update_brakes(braking, speed, 1 / 60)
        levels.append(sounds.squeal_level)
    return levels


def test_light_braking_is_nearly_silent_with_no_squeal(sounds):
    levels = brake(sounds, 0.6, 0.3)                      # a short brake at moderate speed
    assert max(levels) == 0 and not sounds.channels[SQUEAL].get_busy()
    assert 0 < sounds.hiss_level <= HISS_MAX              # just a faint hiss
    assert sounds.hiss_level * sounds.master < 0.1
    brake(sounds, 3.0, 0.2)                               # even a long brake at low speed
    assert sounds.squeal_level == 0 and not sounds.channels[SQUEAL].get_busy()


def test_a_brake_tap_at_full_speed_does_not_squeal(sounds):
    levels = brake(sounds, 0.2, 1.0)
    assert max(levels) < 0.1 * SQUEAL_MAX


def test_hard_braking_at_speed_makes_a_squeal_that_builds_up_gradually(sounds):
    levels = brake(sounds, 3.0, 1.0)
    assert sounds.channels[SQUEAL].get_busy()
    assert levels == sorted(levels)                       # only ever grows while braking
    assert 0.3 * SQUEAL_MAX < levels[-1] <= SQUEAL_MAX
    assert max(np.diff(levels)) < 0.02                    # never a sudden jump
    assert levels[15] < 0.1 * levels[-1]                  # silent at the start


def test_the_squeal_grows_with_speed_and_fades_smoothly_after_braking(sounds):
    slower = brake(sounds, 3.0, 0.65)[-1]
    sounds.squeal_level = 0.0
    sounds.brake_time = 0.0
    faster = brake(sounds, 3.0, 1.0)[-1]
    assert 0 < slower < faster
    fade = brake(sounds, 2.0, 1.0, braking=False)
    assert fade == sorted(fade, reverse=True) and fade[-1] < 0.01 * faster
    steps = [b / a for a, b in zip([faster] + fade, fade) if a > 1e-4]
    assert min(steps) > 0.9                              # never drops more than 10% in a frame
    assert not sounds.channels[SQUEAL].get_busy()


def test_squeal_volume_stays_under_the_master_cap(sounds):
    sounds.set_volume(1.0)
    brake(sounds, 3.0, 1.0)
    assert sounds.channels[SQUEAL].get_volume() <= SQUEAL_MAX * sounds.master + 0.01
    assert sounds.channels[SQUEAL].get_volume() < 0.5


def steer(sounds, amount, speed, seconds=2.0):
    levels = []
    for _ in range(int(seconds * 60)):
        sounds.update_scrub(amount, speed, 1 / 60)
        levels.append(sounds.scrub_level)
    return levels


def test_steering_is_silent_in_normal_driving(sounds):
    for amount, speed in ((1.0, 0.0), (1.0, 0.4), (0.4, 1.0), (0.0, 1.0), (-1.0, 0.5)):
        assert max(steer(sounds, amount, speed)) == 0
    assert not sounds.channels[SCRUB].get_busy()
    assert not sounds.channels[SQUEAL].get_busy() and not sounds.channels[HISS].get_busy()


def test_only_a_sharp_turn_at_high_speed_makes_a_barely_audible_scrub(sounds):
    levels = steer(sounds, 1.0, 1.0)
    assert sounds.channels[SCRUB].get_busy()
    assert 0.5 * SCRUB_MAX < levels[-1] <= SCRUB_MAX
    assert levels[-1] * sounds.master < 0.06              # barely audible
    assert max(np.diff(levels)) < 0.01 and levels == sorted(levels)
    steer(sounds, 0.0, 1.0, seconds=3.0)                  # straighten up: fades away smoothly
    assert sounds.scrub_level < 0.002 and not sounds.channels[SCRUB].get_busy()
    assert steer(sounds, -1.0, 1.0)[-1] > 0               # left works the same as right


def test_wind_grows_with_speed_and_stops_when_standing(sounds):
    levels = []
    for ratio in (0.0, 0.3, 0.6, 1.0):
        for _ in range(60):
            sounds.update_wind(ratio)
        levels.append(sounds.wind_level)
    assert levels == sorted(levels) and levels[0] == 0 and levels[-1] <= 0.35
    assert sounds.channels[3].get_busy()
    for _ in range(120):
        sounds.update_wind(0.0)
    assert not sounds.channels[3].get_busy()


def test_whoosh_plays_a_one_shot_and_respects_mute(sounds):
    sounds.whoosh(1.0)
    assert pygame.mixer.get_busy()
    pygame.mixer.stop()
    sounds.set_muted(True)
    sounds.whoosh(1.0)
    assert not pygame.mixer.get_busy()


def test_master_volume_is_capped_and_scales_every_sound(sounds):
    sounds.set_volume(5)
    assert sounds.volume == 1 and sounds.master <= 0.8
    assert sounds.sounds["crash"].get_volume() == pytest.approx(sounds.master, abs=0.02)
    sounds.set_volume(0.5)
    assert sounds.sounds["crash"].get_volume() == pytest.approx(0.4, abs=0.02)
    assert sounds.channels[0].get_volume() == pytest.approx(0.4, abs=0.02)
    sounds.set_volume(0)
    assert sounds.sounds["crash"].get_volume() == 0 and sounds.channels[0].get_volume() == 0
    sounds.set_volume(-3)
    assert sounds.volume == 0


def test_engine_survives_a_missing_loop(monkeypatch):
    from virtual_steering.game import sound as sound_module
    pygame.init()

    def broken():
        raise OSError("no file")

    monkeypatch.setattr(sound_module, "EngineAudio", broken)
    snd = Sounds()
    assert snd.enabled and snd.engine is None
    snd.update_engine(0.5, 1.0)                           # no engine sound, but no crash either
    snd.stop_all()


def test_music_plays_in_the_menu_and_stops_elsewhere(sounds):
    sounds.set_music(True)
    assert sounds.channels[2].get_busy()
    sounds.set_music(False)
    assert wait_until_silent(sounds.channels[2])


def test_mute_silences_everything_and_unmute_brings_the_music_back(sounds):
    sounds.set_music(True)
    sounds.update_engine(0.5, 1)
    sounds.toggle_mute()
    assert sounds.muted and all(wait_until_silent(c) for c in sounds.channels)  # fades out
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
    snd.update_brakes(True, 1, 1 / 60)
    snd.update_scrub(1, 1, 1 / 60)
    snd.update_wind(1)
    snd.whoosh(1)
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
    app.game.speed = s.MAX_SPEED * 0.95
    app.game.throttle = -1.0
    for _ in range(90):
        app.update_audio(1 / 60)
    assert app.sounds.channels[SQUEAL].get_busy()          # squeal: hard braking at speed
    assert app.sounds.channels[HISS].get_busy()
    assert app.sounds.channels[3].get_busy()              # and there is wind at speed
    app.state = app_module.PAUSED
    app.update_audio()
    assert wait_until_silent(app.sounds.channels[0])     # the engine fades out
    pygame.quit()


def test_volume_slider_and_sound_switch_in_settings_are_saved():
    app = app_module.App()
    app.state = app_module.SETTINGS
    screen = app.settings_screen
    screen.index = [r.label for r in screen.rows].index("Volume")
    for _ in range(3):
        app.handle_event(key(pygame.K_LEFT))
    assert app.sounds.volume == pytest.approx(0.55)
    assert storage.load_volume() == pytest.approx(0.55)
    rect = screen.row_rect(screen.index)
    track = screen.slider_track(rect)
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        app.handle_event(pygame.event.Event(kind, button=1, pos=(track.right, rect.centery)))
    assert app.sounds.volume == 1.0 and storage.load_volume() == 1.0
    app.handle_event(key(pygame.K_DOWN))                  # Sound on/off
    app.handle_event(key(pygame.K_RETURN))
    assert app.sounds.muted and storage.load_muted() is True
    app.draw()
    assert app_module.App().sounds.volume == 1.0          # remembered
    pygame.quit()


def test_a_passing_car_in_a_nearby_lane_makes_a_whoosh_event():
    from virtual_steering.game.entities import Vehicle, lane_center
    from virtual_steering.game.game import Game
    game = Game()
    game.traffic.clear()
    game.speed = 600.0
    lane = 0 if game.player.x > lane_center(1) else 1
    car = Vehicle(lane, game.dist + 200, 300.0, (10, 10, 10))
    game.traffic.append(car)
    events = []
    for _ in range(120):
        game.update(1 / 60, 0.0, 1.0)
        events += game.passes
        game.traffic = [v for v in game.traffic if v is car]
    assert len(events) == 1 and 0.15 < events[0] <= 1.0


def test_mixer_matches_the_sound_format_even_after_pygame_init():
    pygame.quit()
    pygame.init()                          # this opens the mixer as 44.1 kHz stereo by default
    snd = Sounds()
    assert pygame.mixer.get_init() == (synth.RATE, -16, 1)
    # a sound plays for exactly as long as it was designed to: not several times too fast
    assert snd.sounds["crash"].get_length() == pytest.approx(0.9, abs=0.01)
    snd.stop_all()


def test_sounds_are_doubled_up_when_the_device_only_gives_stereo(sounds):
    mono = np.ones(1000, np.int16)
    sounds.stereo = True
    stereo_sound = sounds.make_sound(mono)
    sounds.stereo = False
    mono_sound = sounds.make_sound(mono)
    assert len(stereo_sound.get_raw()) == 2 * len(mono_sound.get_raw())


def test_a_missing_squeal_recording_means_no_squeal_but_no_crash(monkeypatch):
    from virtual_steering.game import sound as sound_module
    pygame.init()

    def missing(path):
        raise OSError("no file")

    monkeypatch.setattr(sound_module, "load_wav", missing)
    snd = Sounds()
    assert snd.enabled and snd.squeal_sound is None
    for _ in range(200):
        snd.update_brakes(True, 1.0, 1 / 60)
        snd.update_scrub(1.0, 1.0, 1 / 60)
    assert not snd.channels[SQUEAL].get_busy()
    snd.stop_all()


def test_no_sound_changes_with_steering_in_the_app_loop():
    app = app_module.App()
    app.start_game(webcam=False)
    app.state = app_module.PLAY
    app.game.speed = app.game.max_speed * 0.6
    app.game.throttle = 1.0
    for steer_value in (-1, 1, -1, 1):
        app.game.steer = steer_value
        for _ in range(10):
            app.update_audio(1 / 60)
    assert not app.sounds.channels[SCRUB].get_busy()     # below the speed where a scrub can start
    assert not app.sounds.channels[SQUEAL].get_busy()
    pygame.quit()
