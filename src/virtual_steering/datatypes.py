"""Types shared across the packages: colours, points, camera pictures and detected hands."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Color = tuple[int, int, int]
Point = tuple[float, float]
Landmarks = list[Point]  # the 21 (x, y) points of one hand, each 0..1 across the picture
Frame = NDArray[np.uint8]  # a camera picture: height x width x 3 channels


@dataclass
class Hands:
    """Detected hands as lists of 21 (x, y) points, normalized to 0..1.

    Hands are assigned by position on the mirrored image: `left` is the hand
    on the left side of the screen. Either may be None.
    """

    left: Landmarks | None = None
    right: Landmarks | None = None
    confidence: float | None = None  # mean detection confidence of the hands, 0..1

    @property
    def both(self) -> bool:
        """True when both hands were found."""
        return self.left is not None and self.right is not None

    @property
    def any(self) -> bool:
        """True when at least one hand was found."""
        return self.left is not None or self.right is not None
