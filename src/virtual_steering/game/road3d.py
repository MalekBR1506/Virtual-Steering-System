"""Pseudo-3D road in the style of classic arcade racers.

The game logic stays flat (lanes, distances, speeds). This module only changes
how that is drawn: the road is cut into short segments, each segment is
projected with a simple perspective, and traffic and roadside objects are
scaled by their distance from the camera. Hills and curves are part of the
track and do not affect the physics.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache
from typing import TYPE_CHECKING, Protocol

import pygame

from virtual_steering.game import settings as s
from virtual_steering.steering.throttle import is_braking

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from virtual_steering.datatypes import Color
    from virtual_steering.game.entities import Car, Vehicle

SEG_LEN = 200.0  # length of one road segment (world units)
ROAD_HALF = 1000.0  # half width of the road (world units)
CAM_HEIGHT = 850.0
PLAYER_Z = 1000.0  # distance from the camera to the player's car
FOCAL = 0.34 * PLAYER_Z  # puts the road edge 340 px from the centre at the player
HORIZON = 250  # screen y of the horizon
DRAW_SEGMENTS = 110
SCENERY = ("bush", "rock", "sign", "board")  # dropped on the Low performance level
Z_PER_PIXEL = 8.0  # world units per pixel of game distance
CAM_FOLLOW = 0.75  # how much the camera follows the car sideways
NEAR_Z = 300.0

SKY_TOP = (40, 100, 205)
FOG = (196, 220, 240)
GRASS_LIGHT = (52, 150, 66)
GRASS_DARK = (44, 134, 58)
ROAD_LIGHT = (104, 104, 112)
ROAD_DARK = (96, 96, 104)
RUMBLE_A = (230, 230, 230)
RUMBLE_B = (210, 40, 40)
LANE_LINE = (236, 236, 236)

# (enter, hold, leave, curve, height change) of each stretch of track
SECTIONS = [
    (25, 25, 25, 0, 0),
    (30, 55, 30, 2, 0),
    (20, 30, 20, 0, 1800),
    (20, 40, 20, -3, 0),
    (30, 40, 30, 0, -1800),
    (25, 25, 25, 2, 1200),
    (25, 25, 25, -2, -1200),
    (40, 0, 40, 0, 2400),
    (40, 0, 40, 0, -2400),
    (20, 20, 20, -2, 0),
    (20, 20, 20, 2, 0),
    (25, 50, 25, 1, 0),
    (30, 40, 30, 0, 900),
    (30, 40, 30, 3, -900),
    (30, 60, 30, 0, 0),
    (25, 45, 25, -1, 1500),
    (25, 45, 25, -2, -1500),
]


class RoadView(Protocol):
    """What the road needs to draw a scene: the game, or the menu backdrop."""

    dist: float
    steer: float
    throttle: float
    player: Car
    traffic: list[Vehicle]


class Segment:
    __slots__ = ("index", "y1", "y2", "curve", "sprites")

    def __init__(self, index: int, y1: float, y2: float, curve: float) -> None:
        self.index = index
        self.y1, self.y2, self.curve = y1, y2, curve
        self.sprites: list[tuple[str, float, float]] = (
            []
        )  # (kind, offset in road half widths, variant)


def _ease(a: float, b: float, p: float) -> float:
    return a + (b - a) * (-math.cos(p * math.pi) / 2 + 0.5)


def build_track(seed: int = 7) -> list[Segment]:
    """Return the list of segments of one lap of the track."""
    rng = random.Random(seed)
    segments: list[Segment] = []

    def add(curve: float, y2: float) -> None:
        y1 = segments[-1].y2 if segments else 0.0
        segments.append(Segment(len(segments), y1, y2, curve))

    def road(enter: int, hold: int, leave: int, curve: float, dy: float) -> None:
        start = segments[-1].y2 if segments else 0.0
        end = start + dy
        total = enter + hold + leave
        for n in range(enter):
            add(curve * (n / enter) ** 2, _ease(start, end, n / total))
        for n in range(hold):
            add(curve, _ease(start, end, (enter + n) / total))
        for n in range(leave):
            add(_ease(curve, 0, n / leave), _ease(start, end, (enter + hold + n) / total))

    for section in SECTIONS:
        road(*section)
    road(30, 0, 30, 0, -segments[-1].y2)  # come back to ground level, so the lap loops
    _decorate(segments, rng)
    return segments


def _decorate(segments: list[Segment], rng: random.Random) -> None:
    """Put trees, lamp posts and signs along the road."""
    for seg in segments:
        i = seg.index
        for side in (-1, 1):
            if i % 3 == 0 and rng.random() < 0.55:
                kind = rng.choice(["tree", "tree", "pine", "pine", "bush", "rock"])
                seg.sprites.append((kind, side * rng.uniform(1.35, 5.0), rng.random()))
        if i % 18 == 0:
            seg.sprites.append(("pole", -1.12, 0))
            seg.sprites.append(("pole", 1.12, 0))
        if i % 70 == 35:
            seg.sprites.append(("sign", rng.choice([-1.3, 1.3]), rng.random()))
        if i % 140 == 100:
            seg.sprites.append(("board", rng.choice([-2.0, 2.0]), rng.random()))


@lru_cache(maxsize=16384)
def mix(color: Color, other: Color, amount: float) -> Color:
    """Blend `color` toward `other` (amount 0..1). Cached, as the same blends repeat."""
    return (
        int(color[0] + (other[0] - color[0]) * amount),
        int(color[1] + (other[1] - color[1]) * amount),
        int(color[2] + (other[2] - color[2]) * amount),
    )


def shade(color: Color, factor: float) -> Color:
    r, g, b = (max(0, min(255, int(c * factor))) for c in color)
    return (r, g, b)


def draw_car_rear(
    surface: pygame.Surface,
    cx: float,
    by: float,
    w: float,
    color: Color,
    braking: bool = False,
    fog: float = 0.0,
) -> None:
    """Draw a car seen from behind. (cx, by) is the middle of its bottom edge."""
    if w < 2:
        return

    def c(col: Color) -> Color:
        return mix(col, FOG, fog)

    h = 0.74 * w
    pygame.draw.ellipse(surface, c((34, 36, 40)), (cx - 0.58 * w, by - 0.1 * w, 1.16 * w, 0.2 * w))
    if w < 9:
        pygame.draw.rect(surface, c(color), (cx - 0.48 * w, by - 0.55 * w, 0.96 * w, 0.55 * w))
        return
    wheel = c((20, 20, 24))
    for side in (-1, 1):
        x = cx + side * 0.5 * w - 0.085 * w
        pygame.draw.rect(surface, wheel, (x, by - 0.27 * w, 0.17 * w, 0.27 * w))
    radius = max(1, int(0.1 * w))
    pygame.draw.rect(
        surface, c(color), (cx - 0.48 * w, by - 0.5 * w, 0.96 * w, 0.44 * w), border_radius=radius
    )
    pygame.draw.rect(
        surface,
        c(shade(color, 0.55)),
        (cx - 0.46 * w, by - 0.17 * w, 0.92 * w, 0.11 * w),
        border_radius=radius,
    )
    pygame.draw.polygon(
        surface,
        c(shade(color, 0.8)),
        [
            (cx - 0.38 * w, by - 0.49 * w),
            (cx - 0.27 * w, by - h),
            (cx + 0.27 * w, by - h),
            (cx + 0.38 * w, by - 0.49 * w),
        ],
    )
    pygame.draw.polygon(
        surface,
        c((26, 34, 52)),
        [
            (cx - 0.31 * w, by - 0.5 * w),
            (cx - 0.23 * w, by - 0.69 * w),
            (cx + 0.23 * w, by - 0.69 * w),
            (cx + 0.31 * w, by - 0.5 * w),
        ],
    )
    light = (255, 70, 60) if braking else (150, 16, 20)
    for side in (-1, 1):
        x = cx + side * 0.36 * w - 0.1 * w
        pygame.draw.rect(surface, c(light), (x, by - 0.4 * w, 0.2 * w, 0.1 * w))
        if braking and w > 20:
            pygame.draw.rect(
                surface, c((255, 180, 150)), (x + 0.05 * w, by - 0.38 * w, 0.1 * w, 0.05 * w)
            )
    pygame.draw.rect(surface, c((228, 228, 220)), (cx - 0.1 * w, by - 0.29 * w, 0.2 * w, 0.08 * w))


def draw_player_car(
    surface: pygame.Surface,
    cx: float,
    by: float,
    w: float,
    color: Color,
    tilt: float = 0.0,
    braking: bool = False,
) -> None:
    """Draw the player's car, leaning with the steering."""
    sw, sh = int(w * 1.4) + 4, int(w * 1.0) + 4
    layer = pygame.Surface((sw, sh), pygame.SRCALPHA)
    draw_car_rear(layer, sw / 2, sh - 2, w, color, braking)
    if tilt:
        layer = pygame.transform.rotate(layer, -tilt)
    surface.blit(layer, layer.get_rect(midbottom=(cx, by + 2)))


class Road3D:
    """Draws the road, sky, roadside objects and traffic for a Game."""

    def __init__(self, seed: int = 7, height: int = s.PLAY_HEIGHT) -> None:
        self.segments = build_track(seed)
        self.length = len(self.segments) * SEG_LEN
        self.width, self.height = s.WIDTH, height
        self.sky = self._make_sky()
        self.mountains = [
            self._make_mountains(110, (128, 152, 196), 1),
            self._make_mountains(70, (88, 118, 160), 2),
        ]
        self.bg = 0.0
        self._last_dist: float | None = None
        self.curve_here = 0.0
        self.draw_segments = DRAW_SEGMENTS
        self.scenery = True

    def set_detail(self, segments: int, scenery: bool) -> None:
        """How far ahead to draw, and whether to draw the small roadside objects."""
        self.draw_segments = min(DRAW_SEGMENTS, segments)
        self.scenery = scenery

    # --- background ----------------------------------------------------------

    def _make_sky(self) -> pygame.Surface:
        sky = pygame.Surface((self.width, HORIZON + 1))
        for y in range(HORIZON + 1):
            t = (y / HORIZON) ** 1.4
            pygame.draw.line(sky, mix(SKY_TOP, FOG, t), (0, y), (self.width, y))
        pygame.draw.circle(sky, (255, 246, 205), (self.width // 2 + 210, HORIZON - 110), 46)
        pygame.draw.circle(sky, (255, 252, 235), (self.width // 2 + 210, HORIZON - 110), 36)
        return sky

    def _make_mountains(self, amplitude: int, color: Color, seed: int) -> pygame.Surface:
        """A wide strip of mountains that repeats seamlessly sideways."""
        rng = random.Random(seed)
        tile = self.width * 2
        strip = pygame.Surface((tile, amplitude + 4), pygame.SRCALPHA)
        waves = [(rng.randint(2, 9), rng.uniform(0, 6.28), rng.uniform(0.3, 1.0)) for _ in range(4)]
        norm = sum(a for _, _, a in waves)
        for x in range(tile):
            v = sum(a * math.sin(2 * math.pi * k * x / tile + p) for k, p, a in waves)
            top = amplitude * (0.55 - 0.45 * v / norm)
            pygame.draw.line(strip, color, (x, int(top)), (x, amplitude + 4))
        return strip

    def _draw_background(self, surface: pygame.Surface) -> None:
        surface.blit(self.sky, (0, 0))
        for strip, factor in zip(self.mountains, (1.0, 2.2)):
            tile = strip.get_width()
            x = int(self.bg * factor) % tile - tile
            y = HORIZON - strip.get_height() + 4
            surface.blit(strip, (x, y))
            surface.blit(strip, (x + tile, y))
        pygame.draw.rect(
            surface, mix(GRASS_LIGHT, FOG, 0.85), (0, HORIZON, self.width, self.height - HORIZON)
        )

    # --- projection ----------------------------------------------------------

    @staticmethod
    def project(rc: float, yrel: float, z: float) -> tuple[float, float, float]:
        """Screen x, y and scale for a point (sideways offset, height, depth) of the camera."""
        scale = FOCAL / z
        return s.WIDTH / 2 + rc * scale, HORIZON + (CAM_HEIGHT - yrel) * scale, scale

    def _height_at(self, pos: float) -> float:
        seg = self.segments[int(pos // SEG_LEN) % len(self.segments)]
        t = (pos % SEG_LEN) / SEG_LEN
        return seg.y1 + (seg.y2 - seg.y1) * t

    # --- drawing -------------------------------------------------------------

    def draw(self, surface: pygame.Surface, game: RoadView) -> None:
        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(0, 0, self.width, self.height))
        pos = game.dist * Z_PER_PIXEL
        cam_z = (pos - PLAYER_Z) % self.length
        base = int(cam_z // SEG_LEN)
        cam_off = cam_z % SEG_LEN
        percent = cam_off / SEG_LEN
        n_seg = len(self.segments)
        player_y = self._height_at(pos)
        half_road = s.ROAD_WIDTH / 2
        player_nx = (game.player.x - s.WIDTH / 2) / half_road
        cam_lat = player_nx * ROAD_HALF * CAM_FOLLOW

        base_seg = self.segments[base]
        self.curve_here = base_seg.curve
        if self._last_dist is not None:
            moved = (game.dist - self._last_dist) * Z_PER_PIXEL / SEG_LEN
            self.bg -= base_seg.curve * moved * 2.5 * (1 if moved > 0 else 0)
        self._last_dist = game.dist
        self._draw_background(surface)

        # Pass 1, near to far: where does every segment land on the screen,
        # and which ones are hidden behind a hill?
        info = []
        x = 0.0
        dx = -base_seg.curve * percent
        top: float = self.height
        visible = []
        for n in range(self.draw_segments):
            seg = self.segments[(base + n) % n_seg]
            z1 = n * SEG_LEN - cam_off
            z2 = z1 + SEG_LEN
            rc1, rc2 = x, x + dx
            y1, y2 = seg.y1 - player_y, seg.y2 - player_y
            entry = [z1, z2, rc1, rc2, y1, y2, top]
            info.append(entry)
            x += dx
            dx += seg.curve
            if z2 <= NEAR_Z:
                continue
            za = max(z1, NEAR_Z)
            sx1, sy1, sc1 = self.project(rc1 - cam_lat, y1, za)
            sx2, sy2, sc2 = self.project(rc2 - cam_lat, y2, z2)
            if sy2 >= sy1 or sy2 >= top:
                continue
            visible.append((n, seg, sx1, sy1, sc1 * ROAD_HALF, sx2, sy2, sc2 * ROAD_HALF))
            top = sy2

        # Pass 2, far to near: paint the road.
        for n, seg, sx1, sy1, w1, sx2, sy2, w2 in reversed(visible):
            self._paint_segment(surface, seg, n, sx1, sy1, w1, sx2, sy2, w2)

        # Pass 3, far to near: cars and roadside objects.
        things = self._collect_things(game, base, cam_z, cam_off, player_y, cam_lat, info)
        things.sort(key=lambda t: -t[0])
        for z, n, kind, sx, sy, scale, extra in things:
            clip_y = info[n][6] if n < len(info) else self.height
            fog = round(min(0.9, (z / (self.draw_segments * SEG_LEN)) ** 2 * 1.1), 2)
            surface.set_clip(pygame.Rect(0, 0, self.width, max(0, min(self.height, int(clip_y)))))
            self._paint_thing(surface, kind, sx, sy, scale, extra, fog)
        surface.set_clip(old_clip)

    def _paint_segment(
        self,
        surface: pygame.Surface,
        seg: Segment,
        n: int,
        x1: float,
        y1: float,
        w1: float,
        x2: float,
        y2: float,
        w2: float,
    ) -> None:
        fog = min(0.92, (n / self.draw_segments) ** 2 * 1.15)
        light = (seg.index // 3) % 2 == 0

        def col(color: Color) -> Color:
            return mix(color, FOG, fog)

        width = self.width
        surface.fill(
            col(GRASS_LIGHT if light else GRASS_DARK), (0, int(y2), width, int(y1 - y2) + 2)
        )
        r1, r2 = w1 * 0.09, w2 * 0.09
        rumble = col(RUMBLE_A if light else RUMBLE_B)
        for side in (-1, 1):
            pygame.draw.polygon(
                surface,
                rumble,
                [
                    (x1 + side * w1, y1),
                    (x1 + side * (w1 + r1), y1),
                    (x2 + side * (w2 + r2), y2),
                    (x2 + side * w2, y2),
                ],
            )
        pygame.draw.polygon(
            surface,
            col(ROAD_LIGHT if light else ROAD_DARK),
            [(x1 - w1, y1), (x1 + w1, y1), (x2 + w2, y2), (x2 - w2, y2)],
        )
        if light and fog < 0.8:
            line = col(LANE_LINE)
            for k in range(1, s.LANES):
                u = -1 + 2 * k / s.LANES
                lw1, lw2 = max(0.6, w1 * 0.011), max(0.4, w2 * 0.011)
                pygame.draw.polygon(
                    surface,
                    line,
                    [
                        (x1 + u * w1 - lw1, y1),
                        (x1 + u * w1 + lw1, y1),
                        (x2 + u * w2 + lw2, y2),
                        (x2 + u * w2 - lw2, y2),
                    ],
                )

    def _locate(
        self, rel_z: float, cam_off: float, info: list[list[float]]
    ) -> tuple[int, float] | None:
        """Segment number and position inside it for a point rel_z ahead of the camera."""
        t = rel_z + cam_off
        n = int(t // SEG_LEN)
        if n < 0 or n >= len(info):
            return None
        return n, (t % SEG_LEN) / SEG_LEN

    def _collect_things(
        self,
        game: RoadView,
        base: int,
        cam_z: float,
        cam_off: float,
        player_y: float,
        cam_lat: float,
        info: list[list[float]],
    ) -> list[tuple[float, int, str, float, float, float, tuple[Any, ...]]]:
        """Everything standing on the road: (depth, segment, kind, x, y, scale, extra)."""
        things: list[tuple[float, int, str, float, float, float, tuple[Any, ...]]] = []
        half_road = s.ROAD_WIDTH / 2

        def add(rel_z: float, offset_world: float, kind: str, extra: tuple[Any, ...]) -> None:
            found = self._locate(rel_z, cam_off, info)
            if not found or rel_z < 800:
                return
            n, p = found
            z1, z2, rc1, rc2, y1, y2, _ = info[n]
            rc = rc1 + (rc2 - rc1) * p + offset_world - cam_lat
            yrel = y1 + (y2 - y1) * p
            sx, sy, scale = self.project(rc, yrel, rel_z)
            things.append((rel_z, n, kind, sx, sy, scale, extra))

        for n in range(self.draw_segments):
            seg = self.segments[(base + n) % len(self.segments)]
            for kind, offset, variant in seg.sprites:
                if not self.scenery and kind in SCENERY:
                    continue
                rel = n * SEG_LEN - cam_off + 1.0
                add(rel, offset * ROAD_HALF, kind, (variant, seg.index))
        for v in game.traffic:
            rel = (v.dist * Z_PER_PIXEL - cam_z) % self.length
            if rel < self.draw_segments * SEG_LEN:
                nx = (v.x - s.WIDTH / 2) / half_road
                add(rel, nx * ROAD_HALF, "car", (v.color, False))
        braking = is_braking(getattr(game, "throttle", 0))
        nx = (game.player.x - s.WIDTH / 2) / half_road
        add(PLAYER_Z, nx * ROAD_HALF, "player", (game.player.color, braking, game.steer))
        return things

    def _paint_thing(
        self,
        surface: pygame.Surface,
        kind: str,
        sx: float,
        sy: float,
        scale: float,
        extra: tuple[Any, ...],
        fog: float,
    ) -> None:
        def col(color: Color) -> Color:
            return mix(color, FOG, fog)

        if kind == "car":
            draw_car_rear(
                surface,
                sx,
                sy,
                s.CAR_WIDTH / s.ROAD_WIDTH * 2 * ROAD_HALF * scale,
                extra[0],
                fog=fog,
            )
        elif kind == "player":
            color, braking, steer = extra
            w = s.CAR_WIDTH / s.ROAD_WIDTH * 2 * ROAD_HALF * scale
            draw_player_car(surface, sx, sy, w, color, tilt=steer * 9, braking=braking)
        elif kind == "tree":
            self._tree(surface, sx, sy, scale, extra[0], col)
        elif kind == "pine":
            self._pine(surface, sx, sy, scale, extra[0], col)
        elif kind == "bush":
            r = 330 * scale
            pygame.draw.ellipse(surface, col((36, 108, 48)), (sx - r, sy - r * 1.3, 2 * r, r * 1.4))
            pygame.draw.ellipse(
                surface, col((60, 142, 62)), (sx - r * 0.7, sy - r * 1.25, r * 1.2, r * 0.8)
            )
        elif kind == "rock":
            r = 300 * scale
            pygame.draw.ellipse(
                surface, col((112, 112, 118)), (sx - r, sy - r * 1.1, 2 * r, r * 1.2)
            )
            pygame.draw.ellipse(
                surface, col((150, 150, 156)), (sx - r * 0.6, sy - r * 1.05, r, r * 0.6)
            )
        elif kind == "pole":
            self._pole(surface, sx, sy, scale, col)
        elif kind == "sign":
            self._sign(surface, sx, sy, scale, extra[0], col)
        elif kind == "board":
            self._board(surface, sx, sy, scale, extra[0], col)

    def _tree(
        self,
        surface: pygame.Surface,
        sx: float,
        sy: float,
        scale: float,
        variant: float,
        col: Callable[[Color], Color],
    ) -> None:
        tw = max(1.0, 110 * scale)
        pygame.draw.rect(
            surface, col((92, 62, 38)), (sx - tw / 2, sy - 520 * scale, tw, 520 * scale)
        )
        r = (480 + 120 * variant) * scale
        cy = sy - 520 * scale - r * 0.75
        pygame.draw.ellipse(surface, col((32, 104, 48)), (sx - r, cy - r, 2 * r, 1.8 * r))
        pygame.draw.ellipse(
            surface, col((58, 140, 60)), (sx - r * 0.75, cy - r * 0.95, r * 1.2, r * 1.0)
        )

    def _pine(
        self,
        surface: pygame.Surface,
        sx: float,
        sy: float,
        scale: float,
        variant: float,
        col: Callable[[Color], Color],
    ) -> None:
        tw = max(1.0, 90 * scale)
        pygame.draw.rect(
            surface, col((86, 60, 40)), (sx - tw / 2, sy - 260 * scale, tw, 260 * scale)
        )
        height = (1900 + 500 * variant) * scale
        for i in range(3):
            base_y = sy - 200 * scale - i * height * 0.26
            half = (520 - i * 130) * scale
            tip = base_y - height * 0.42
            green = (24 + i * 8, 92 + i * 14, 52 + i * 6)
            pygame.draw.polygon(
                surface, col(green), [(sx - half, base_y), (sx + half, base_y), (sx, tip)]
            )

    def _pole(
        self,
        surface: pygame.Surface,
        sx: float,
        sy: float,
        scale: float,
        col: Callable[[Color], Color],
    ) -> None:
        w = max(1.0, 38 * scale)
        side = -1 if sx < s.WIDTH / 2 else 1
        top = sy - 1900 * scale
        pygame.draw.rect(surface, col((90, 92, 100)), (sx - w / 2, top, w, 1900 * scale))
        arm = 420 * scale
        x2 = sx - side * arm
        pygame.draw.line(surface, col((90, 92, 100)), (sx, top), (x2, top), max(1, int(w)))
        pygame.draw.circle(surface, col((255, 236, 170)), (x2, top + w), max(1, int(110 * scale)))

    def _sign(
        self,
        surface: pygame.Surface,
        sx: float,
        sy: float,
        scale: float,
        variant: float,
        col: Callable[[Color], Color],
    ) -> None:
        w = max(1.0, 50 * scale)
        pygame.draw.rect(
            surface, col((120, 120, 128)), (sx - w / 2, sy - 1100 * scale, w, 1100 * scale)
        )
        size = 520 * scale
        color = (240, 190, 30) if variant < 0.5 else (40, 110, 200)
        board = (sx - size / 2, sy - 1100 * scale - size, size, size)
        pygame.draw.rect(surface, col(color), board, border_radius=max(1, int(size * 0.12)))
        pygame.draw.rect(
            surface,
            col((250, 250, 250)),
            board,
            max(1, int(size * 0.07)),
            border_radius=max(1, int(size * 0.12)),
        )

    def _board(
        self,
        surface: pygame.Surface,
        sx: float,
        sy: float,
        scale: float,
        variant: float,
        col: Callable[[Color], Color],
    ) -> None:
        w = max(1.0, 70 * scale)
        for dx in (-650, 650):
            pygame.draw.rect(
                surface,
                col((100, 100, 108)),
                (sx + dx * scale - w / 2, sy - 1400 * scale, w, 1400 * scale),
            )
        face = pygame.Rect(0, 0, 1900 * scale, 800 * scale)
        face.midbottom = (int(sx), int(sy - 1400 * scale + 800 * scale))
        face.y = int(sy - 2200 * scale)
        pygame.draw.rect(surface, col((250, 250, 250)), face)
        stripe = (220, 50, 50) if variant < 0.5 else (30, 150, 120)
        inner = face.inflate(-face.width * 0.08, -face.height * 0.16)
        pygame.draw.rect(surface, col(stripe), inner)
        band = pygame.Rect(
            inner.x, inner.centery - inner.height * 0.12, inner.width, inner.height * 0.24
        )
        pygame.draw.rect(surface, col((250, 250, 250)), band)
