"""Steering angle from the line between two hands (pure logic, no webcam)."""
import math

# Landmarks around the palm: wrist and the base knuckle of each finger.
PALM_POINTS = (0, 5, 9, 13, 17)


def palm_center(hand):
    """Average position of the palm landmarks of one hand."""
    xs = [hand[i][0] for i in PALM_POINTS]
    ys = [hand[i][1] for i in PALM_POINTS]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def steering_angle(left, right, aspect=4 / 3):
    """Angle in degrees of the line from the left hand to the right hand.

    0 means level hands, positive means the right hand is lower (turn right),
    negative means the right hand is higher (turn left). `aspect` is
    width / height of the camera image, so normalized coordinates are
    converted to equal units before computing the angle.
    """
    lx, ly = palm_center(left)
    rx, ry = palm_center(right)
    dx = (rx - lx) * aspect
    dy = ry - ly
    return math.degrees(math.atan2(dy, dx))


def apply_dead_zone(angle, dead_zone):
    """Zero out small angles; larger ones are shifted so output stays continuous."""
    if abs(angle) <= dead_zone:
        return 0.0
    return math.copysign(abs(angle) - dead_zone, angle)


def normalize(angle, dead_zone, max_angle):
    """Map an angle to a steering value in [-1, 1] using dead zone and max angle."""
    value = apply_dead_zone(angle, dead_zone) / (max_angle - dead_zone)
    return max(-1.0, min(1.0, value))


class Smoother:
    """Exponential moving average. Lower alpha means smoother but slower."""

    def __init__(self, alpha=0.3):
        self.alpha = alpha
        self.value = None

    def update(self, x):
        if self.value is None:
            self.value = x
        else:
            self.value += self.alpha * (x - self.value)
        return self.value

    def reset(self):
        self.value = None


class SteeringController:
    """Turns hand positions into a smoothed steering value in [-1, 1]."""

    def __init__(self, dead_zone=5.0, max_angle=45.0, alpha=0.3, aspect=4 / 3):
        self.dead_zone = dead_zone
        self.max_angle = max_angle
        self.aspect = aspect
        self.smoother = Smoother(alpha)
        self.angle = 0.0  # last raw angle, handy for display

    def update(self, left, right):
        """Return the steering value for this frame."""
        self.angle = steering_angle(left, right, self.aspect)
        angle = max(-self.max_angle, min(self.max_angle, self.angle))
        smoothed = self.smoother.update(angle)
        return normalize(smoothed, self.dead_zone, self.max_angle)

    def reset(self):
        """Call when the hands are lost so old angles don't leak in."""
        self.smoother.reset()
        self.angle = 0.0
