"""Settings screen: camera (index, resolution). Left/Right change a value, Esc goes back."""
import pygame

from game import settings as s
from game import theme
from tracking.webcam import RESOLUTIONS

BACK = "back"
CHECK = "check"
MAX_CAMERAS = 10

ROW_W, ROW_H, ROW_GAP = 560, 54, 12


class Row:
    """One line of the screen. `kind` is "choice", "slider" or "button"."""

    def __init__(self, label, kind="choice", text=None, get=None, set=None, step=1):
        self.label = label
        self.kind = kind
        self.text = text or (lambda: "")     # the value shown for a choice
        self.get = get or (lambda: 0)        # a slider's value, 0..1
        self.set = set or (lambda value: None)
        self.step = step

    def adjust(self, delta):
        if self.kind == "slider":
            self.set(min(1.0, max(0.0, round(self.get() + delta * 0.05, 2))))
        elif self.kind == "choice":
            self.set(delta)


class SettingsScreen:
    def __init__(self, fonts, backdrop, camera_index=0, resolution="auto", on_change=None):
        self.fonts = fonts
        self.backdrop = backdrop
        self.camera_index = camera_index
        self.resolution = resolution
        self.on_change = on_change or (lambda: None)
        self.index = 0
        self.rows = [
            Row("Camera", text=lambda: f"Camera {self.camera_index}", set=self._set_camera),
            Row("Resolution", text=self._resolution_text, set=self._set_resolution),
            Row("Check the picture", kind="button"),
            Row("Back", kind="button"),
        ]
        self.rects = []

    # --- values --------------------------------------------------------------------

    def _set_camera(self, delta):
        self.camera_index = (self.camera_index + delta) % MAX_CAMERAS
        self.on_change()

    def _resolution_text(self):
        for label, size in RESOLUTIONS:
            if label.lower() == self.resolution.lower():
                return label
        return "Auto"

    def _set_resolution(self, delta):
        labels = [label.lower() for label, _ in RESOLUTIONS]
        current = labels.index(self._resolution_text().lower())
        self.resolution = labels[(current + delta) % len(labels)]
        self.on_change()

    # --- input ---------------------------------------------------------------------

    def row_rect(self, i):
        return pygame.Rect((s.WIDTH - ROW_W) // 2, 170 + i * (ROW_H + ROW_GAP), ROW_W, ROW_H)

    def activate(self, row):
        if row.label == "Back":
            return BACK
        if row.label == "Check the picture":
            return CHECK
        return None

    def handle_event(self, event):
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
        elif event.type == pygame.MOUSEMOTION:
            for i in range(len(self.rows)):
                if self.row_rect(i).collidepoint(event.pos):
                    self.index = i
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for i, row in enumerate(self.rows):
                rect = self.row_rect(i)
                if not rect.collidepoint(event.pos):
                    continue
                self.index = i
                if row.kind == "button":
                    return self.activate(row)
                if row.kind == "slider":
                    track = self.slider_track(rect)
                    row.set(min(1.0, max(0.0, (event.pos[0] - track.x) / track.width)))
                else:
                    row.adjust(-1 if event.pos[0] < rect.centerx + 20 else 1)
        return None

    @staticmethod
    def slider_track(rect):
        return pygame.Rect(rect.right - 260, rect.centery - 5, 220, 10)

    def update(self, dt):
        self.backdrop.update(dt)

    # --- drawing -------------------------------------------------------------------

    def draw(self, surface):
        f = self.fonts
        self.backdrop.draw(surface, darkness=205)
        c = s.WIDTH // 2
        theme.draw_text(surface, f.large, "Settings", theme.TEXT, (c, 70), "center")
        theme.draw_text(surface, f.medium, "Camera", theme.ACCENT, (c, 128), "center")
        for i, row in enumerate(self.rows):
            rect = self.row_rect(i)
            picked = i == self.index
            theme.draw_panel(surface, rect, radius=14)
            if picked:
                pygame.draw.rect(surface, theme.ACCENT, rect, 2, border_radius=14)
            if row.kind == "button":
                theme.draw_text(surface, f.medium, row.label,
                                theme.ACCENT if picked else theme.TEXT, rect.center, "center")
                continue
            theme.draw_text(surface, f.body, row.label, theme.TEXT, (rect.x + 22, rect.centery),
                            "midleft")
            if row.kind == "slider":
                track = self.slider_track(rect)
                pygame.draw.rect(surface, (50, 54, 70), track, border_radius=5)
                fill = track.copy()
                fill.width = int(track.width * row.get())
                pygame.draw.rect(surface, theme.ACCENT, fill, border_radius=5)
                pygame.draw.circle(surface, theme.TEXT, (fill.right, track.centery), 9)
                theme.draw_text(surface, f.small, f"{int(row.get() * 100)}%", theme.TEXT_DIM,
                                (rect.right - 14, rect.centery), "midright")
            else:
                theme.draw_text(surface, f.body, "<   " + row.text() + "   >",
                                theme.ACCENT if picked else theme.TEXT,
                                (rect.right - 22, rect.centery), "midright")
        theme.draw_text(surface, f.small,
                        "Changes apply the next time the camera starts. If the picture is cropped "
                        "or dark, try another camera or resolution.",
                        theme.TEXT_DIM, (c, s.HEIGHT - 70), "center")
        theme.draw_text(surface, f.small, "Up / Down: move     Left / Right: change     Esc: back",
                        theme.TEXT_DIM, (c, s.HEIGHT - 34), "center")
