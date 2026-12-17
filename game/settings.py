"""Game constants."""
WIDTH, HEIGHT = 960, 720
HUD_HEIGHT = 120          # bottom bar
FPS = 60

ROAD_WIDTH = 400
LANES = 4
LANE_WIDTH = ROAD_WIDTH // LANES
ROAD_LEFT = (WIDTH - ROAD_WIDTH) // 2
ROAD_RIGHT = ROAD_LEFT + ROAD_WIDTH

CAR_WIDTH, CAR_HEIGHT = 44, 80
PLAY_HEIGHT = HEIGHT - HUD_HEIGHT  # height of the road area
PLAYER_Y = PLAY_HEIGHT - 150

START_SPEED = 0.0         # pixels per second
MAX_SPEED = 900.0
ACCELERATION = 220.0
BRAKE_POWER = 500.0
FRICTION = 25.0           # slow decay when coasting
LOST_DECEL = 260.0        # decay while hands are lost
LIFT_DECEL = 220.0        # slow-down per unit of lowered-hands throttle (gentle)
LATERAL_SPEED = 380.0     # sideways pixels per second at full steering

# Traffic: every vehicle has its own speed and keeps driving whatever the player does.
TRAFFIC_MIN_SPEED = 170.0
TRAFFIC_MAX_SPEED = 430.0
TRAFFIC_TARGET = 9        # vehicles kept ahead of the player
SPAWN_INTERVAL = 0.8      # seconds between spawn attempts
LANE_GAP = CAR_HEIGHT + 40  # minimum bumper-to-bumper gap in one lane (pixels)
OVERTAKE_BONUS = 25       # points for passing a vehicle
FAR_AHEAD = 3000.0        # vehicles further ahead than this are dropped
SPAWN_DISTANCE = 2300.0   # new vehicles appear this far ahead (hidden by the haze)
SPAWN_RANGE = 2300.0      # only vehicles this close ahead count toward TRAFFIC_TARGET

SPEED_DISPLAY_FACTOR = 0.2  # pixels/s -> km/h
METERS_PER_PIXEL = 50.0 / 900.0  # 900 px/s is 180 km/h, i.e. 50 m/s
SCORE_FACTOR = 0.02       # pixels travelled -> points

GRASS = (34, 120, 52)
ASPHALT = (60, 60, 66)
LINE = (235, 235, 235)
EDGE = (240, 200, 40)
PLAYER_COLOR = (220, 40, 40)
OBSTACLE_COLORS = [(50, 110, 220), (240, 180, 30), (150, 70, 200), (230, 230, 230)]
