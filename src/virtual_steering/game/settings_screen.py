"""Settings screen: camera (which one, resolution, live preview) and sound (volume, on/off).

Left/Right change a value, Up/Down move, Esc goes back."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from virtual_steering.game import settings as s
from virtual_steering.game import theme
from virtual_steering.game.performance import LEVELS
from virtual_steering.tracking.webcam import RESOLUTIONS

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from virtual_steering.game.screens import Backdrop
    from virtual_steering.game.sound import Sounds
    from virtual_steering.game.theme import Fonts
    from virtual_steering.tracking.cameras import CameraInfo, CameraScanner
    from virtual_steering.tracking.service import ServicePreview

BACK = "back"
CHECK = "check"
RESCAN = "rescan"
MAX_NAME = 26

ROW_W, ROW_H, ROW_GAP, HEADING = 480, 46, 8, 36
ROW_X = 50
PREVIEW_BOX = pygame.Rect(560, 150, 350, 262)


class Row:
    """One line of the screen. `kind` is "choice", "slider" or "button"."""

    def __init__(
        self,
        label: str,
        kind: str = "choice",
        text: Callable[[], str] | None = None,
        get: Callable[[], float] | None = None,
        set: Callable[[Any], None] | None = None,
        section: str | None = None,
    ) -> None:
        self.label = label
        self.section = section  # a heading drawn above this row
        self.kind = kind
        self.text: Callable[[], str] = text or (lambda: "")  # the value shown for a choice
        self.get = get or (lambda: 0)  # a slider's value, 0..1
        self.set = set or (lambda value: None)

    def adjust(self, delta: int) -> None:
        """Change the value by one step (-1 or 1)."""
        if self.kind == "slider":
            self.set(min(1.0, max(0.0, round(self.get() + delta * 0.05, 2))))
        elif self.kind == "choice":
            self.set(delta)


class SettingsScreen:
    """The settings: camera, resolution, performance and sound."""

    def __init__(
        self,
        fonts: Fonts,
        backdrop: Backdrop,
        camera_index: int = 0,
        resolution: str = "auto",
        on_change: Callable[[], None] | None = None,
        sounds: Sounds | None = None,
        camera_name: str = "",
        scanner: CameraScanner | None = None,
        preview: ServicePreview | None = None,
        performance: str = "High",
    ) -> None:
        self.fonts = fonts
        self.sounds = sounds
        self.backdrop = backdrop
        self.camera_index = camera_index
        self.camera_name = camera_name
        self.scanner = scanner
        self.preview = preview
        self.cameras: list[CameraInfo] = []  # the cameras that opened in the last scan
        self.message = ""  # e.g. that the saved camera is gone
        self.resolution = resolution
        self.performance = performance
        self.on_change = on_change or (lambda: None)
        self.index = 0
        self.dragging: int | None = None
        self.rows = [
            Row("Camera", text=self._camera_text, set=self._set_camera, section="Camera"),
            Row("Resolution", text=self._resolution_text, set=self._set_resolution),
            Row("Rescan cameras", kind="button"),
            Row("Check the picture", kind="button"),
            Row(
                "Performance",
                text=lambda: self.performance,
                set=self._set_performance,
                section="Performance",
            ),
        ]
        if sounds is not None:
            self.rows += [
                Row(
                    "Volume",
                    "slider",
                    get=lambda: self.sounds.volume if self.sounds else 0.0,
                    set=self._set_volume,
                    section="Sound",
                ),
                Row(
                    "Sound",
                    text=lambda: "Off" if self.sounds and self.sounds.muted else "On",
                    set=self._toggle_sound,
                ),
            ]
        self.rows.append(Row("Back", kind="button", section=""))

    @property
    def scanning(self) -> bool:
        """True while the camera scan runs."""
        return bool(self.scanner and self.scanner.scanning)

    def set_cameras(self, cameras: list[CameraInfo]) -> None:
        """Use the result of a scan. Keeps the selection if that camera still exists."""
        self.cameras = list(cameras)
        match = next((c for c in self.cameras if c.index == self.camera_index), None)
        if match:
            self.camera_name = match.name
        self.show_preview()

    def current(self) -> CameraInfo | None:
        """The selected camera, if it is among the scanned ones."""
        return next((c for c in self.cameras if c.index == self.camera_index), None)

    def select(self, camera: CameraInfo) -> None:
        """Make `camera` the chosen one (no save, no preview)."""
        self.camera_index, self.camera_name = camera.index, camera.name

    def _camera_text(self) -> str:
        current = self.current()
        if current:
            name = current.name
            return name if len(name) <= MAX_NAME else name[: MAX_NAME - 3] + "..."
        if self.scanning:
            return "Scanning..."
        return "No camera found" if not self.cameras else "Choose a camera"

    def _set_camera(self, delta: int) -> None:
        """Step through the cameras that work (never through ones that do not exist)."""
        if not self.cameras:
            return
        indices = [c.index for c in self.cameras]
        position = indices.index(self.camera_index) if self.camera_index in indices else -delta
        self.select(self.cameras[(position + delta) % len(self.cameras)])
        self.message = ""
        self.on_change()
        self.show_preview()

    def show_preview(self) -> None:
        """Start (or stop) the small live picture of the selected camera."""
        if not self.preview:
            return
        if self.current() and not self.scanning:
            self.preview.show(self.camera_index)
        else:
            self.preview.stop()

    def _set_volume(self, value: float) -> None:
        if self.sounds is None:
            return
        self.sounds.set_volume(value)
        self.on_change()

    def _toggle_sound(self, delta: int) -> None:
        if self.sounds is None:
            return
        self.sounds.set_muted(not self.sounds.muted)
        self.on_change()

    def _resolution_text(self) -> str:
        for label, _ in RESOLUTIONS:
            if label.lower() == self.resolution.lower():
                return label
        return "Auto"

    def _set_performance(self, delta: int) -> None:
        names = [level.name for level in LEVELS]
        self.performance = names[(names.index(self.performance) + delta) % len(names)]
        self.on_change()
        self.show_preview()

    def _set_resolution(self, delta: int) -> None:
        labels = [label.lower() for label, _ in RESOLUTIONS]
        current = labels.index(self._resolution_text().lower())
        self.resolution = labels[(current + delta) % len(labels)]
        self.on_change()
        self.show_preview()

    def row_rect(self, i: int) -> pygame.Rect:
        """The rectangle of row `i` on screen."""
        y = 104
        for k, row in enumerate(self.rows):
            if row.section:
                y += HEADING
            elif row.section == "" and k:
                y += 10
            if k == i:
                return pygame.Rect(ROW_X, y, ROW_W, ROW_H)
            y += ROW_H + ROW_GAP
        raise IndexError(i)

    def activate(self, row: Row) -> str | None:
        """The action of a button row."""
        if row.label == "Back":
            return BACK
        if row.label == "Check the picture":
            return CHECK
        if row.label == "Rescan cameras":
            return RESCAN
        return None

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Handle a key or mouse event; returns BACK, CHECK, RESCAN or None."""
        if event.type == pygame.KEYDOWN:
            row = self.rows[self.index]
            if event.key == pygame.K_ESCAPE:
                return BACK
            if event.key in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
                self.index = (self.index + 1) % len(self.rows)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.index = (self.index - 1) % len(self.rows)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                row.adjust(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                row.adjust(1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                if row.kind == "button":
                    return self.activate(row)
                row.adjust(1)
        elif event.type == pygame.MOUSEMOTION and self.dragging is not None:
            self.drag(event.pos)
        elif event.type == pygame.MOUSEMOTION:
            for i in range(len(self.rows)):
                if self.row_rect(i).collidepoint(event.pos):
                    self.index = i
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging is not None:
            self.drag(event.pos)
            self.dragging = None
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, row in enumerate(self.rows):
                if row.kind == "slider" and self.row_rect(i).collidepoint(event.pos):
                    self.index, self.dragging = i, i
                    self.drag(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for i, row in enumerate(self.rows):
                rect = self.row_rect(i)
                if not rect.collidepoint(event.pos):
                    continue
                self.index = i
                if row.kind == "button":
                    return self.activate(row)
                if row.kind == "choice":
                    row.adjust(-1 if event.pos[0] < rect.centerx + 20 else 1)
        return None

    def drag(self, pos: tuple[float, float]) -> None:
        """Set the slider being dragged from the mouse x position."""
        assert self.dragging is not None
        row = self.rows[self.dragging]
        track = self.slider_track(self.row_rect(self.dragging))
        row.set(min(1.0, max(0.0, round((pos[0] - track.x) / track.width, 2))))

    @staticmethod
    def slider_track(rect: pygame.Rect) -> pygame.Rect:
        """The part of a slider row that is clickable."""
        return pygame.Rect(rect.right - 320, rect.centery - 5, 230, 10)

    def update(self, dt: float) -> None:
        """Animate the backdrop."""
        self.backdrop.update(dt)

    def draw_preview(self, surface: pygame.Surface) -> None:
        """The live picture of the selected camera, so you can see which one it is."""
        f = self.fonts
        theme.draw_panel(surface, PREVIEW_BOX, radius=14)
        theme.draw_text(
            surface, f.body, "Preview", theme.ACCENT, (PREVIEW_BOX.x + 16, PREVIEW_BOX.y + 8)
        )
        area = PREVIEW_BOX.inflate(-24, -76)
        area.top = PREVIEW_BOX.y + 42
        frame, failed = self.preview.get() if self.preview else (None, False)
        if frame is not None and self.current():
            image = pygame.surfarray.make_surface(frame.swapaxes(0, 1))
            scale = min(area.width / image.get_width(), area.height / image.get_height())
            size = (round(image.get_width() * scale), round(image.get_height() * scale))
            surface.blit(
                pygame.transform.smoothscale(image, size),
                pygame.Rect((0, 0), size).move(area.centerx - size[0] // 2, area.y),
            )
        else:
            if self.scanning:
                text = "Looking for cameras..."
            elif not self.cameras:
                text = "No working camera found"
            elif failed:
                text = "This camera could not be opened"
            else:
                text = "Opening camera..."
            theme.draw_text(surface, f.small, text, theme.TEXT_DIM, area.center, "center")
        current = self.current()
        label = current.name if current else ""
        theme.draw_text(
            surface,
            f.small,
            label[:44],
            theme.TEXT,
            (PREVIEW_BOX.centerx, PREVIEW_BOX.bottom - 22),
            "center",
        )

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the rows and the camera preview."""
        f = self.fonts
        self.backdrop.draw(surface, darkness=205)
        c = s.WIDTH // 2
        theme.draw_text(surface, f.large, "Settings", theme.TEXT, (c, 56), "center")
        self.draw_preview(surface)
        for i, row in enumerate(self.rows):
            rect = self.row_rect(i)
            if row.section:
                theme.draw_text(
                    surface,
                    f.body,
                    row.section,
                    theme.ACCENT,
                    (rect.x + 6, rect.y - 8),
                    "bottomleft",
                )
            picked = i == self.index
            theme.draw_panel(surface, rect, radius=14)
            if picked:
                pygame.draw.rect(surface, theme.ACCENT, rect, 2, border_radius=14)
            if row.kind == "button":
                theme.draw_text(
                    surface,
                    f.medium,
                    row.label,
                    theme.ACCENT if picked else theme.TEXT,
                    rect.center,
                    "center",
                )
                continue
            theme.draw_text(
                surface, f.body, row.label, theme.TEXT, (rect.x + 22, rect.centery), "midleft"
            )
            if row.kind == "slider":
                track = self.slider_track(rect)
                pygame.draw.rect(surface, (50, 54, 70), track, border_radius=5)
                fill = track.copy()
                fill.width = int(track.width * row.get())
                pygame.draw.rect(surface, theme.ACCENT, fill, border_radius=5)
                pygame.draw.circle(surface, theme.TEXT, (fill.right, track.centery), 9)
                theme.draw_text(
                    surface,
                    f.small,
                    f"{int(row.get() * 100)}%",
                    theme.TEXT_DIM,
                    (rect.right - 14, rect.centery),
                    "midright",
                )
            else:
                theme.draw_text(
                    surface,
                    f.body,
                    "<   " + row.text() + "   >",
                    theme.ACCENT if picked else theme.TEXT,
                    (rect.right - 22, rect.centery),
                    "midright",
                )
        if self.message:
            theme.draw_text(surface, f.body, self.message, theme.WARN, (c, s.HEIGHT - 84), "center")
        theme.draw_text(
            surface,
            f.small,
            "If the picture is cropped or dark, try another camera or resolution. "
            "Lower performance levels use less CPU.",
            theme.TEXT_DIM,
            (c, s.HEIGHT - 58),
            "center",
        )
        theme.draw_text(
            surface,
            f.small,
            "Up / Down: move     Left / Right: change     Esc: back",
            theme.TEXT_DIM,
            (c, s.HEIGHT - 34),
            "center",
        )
