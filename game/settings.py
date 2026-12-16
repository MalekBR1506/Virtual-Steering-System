"""Game constants."""
WIDTH, HEIGHT = 640, 720
FPS = 60

ROAD_WIDTH = 400
LANES = 4
LANE_WIDTH = ROAD_WIDTH // LANES
ROAD_LEFT = (WIDTH - ROAD_WIDTH) // 2
ROAD_RIGHT = ROAD_LEFT + ROAD_WIDTH

CAR_WIDTH, CAR_HEIGHT = 44, 80
PLAYER_Y = HEIGHT - 140

START_SPEED = 250.0       # pixels per second
MAX_SPEED = 900.0
ACCELERATION = 220.0
BRAKE_POWER = 500.0
FRICTION = 25.0           # slow decay when coasting
LOST_DECEL = 260.0        # decay while hands are lost
LATERAL_SPEED = 380.0     # sideways pixels per second at full steering

OBSTACLE_SPEED = 180.0
SPAWN_DISTANCE = 520.0    # road travelled between obstacle spawns
SPEED_DISPLAY_FACTOR = 0.2  # pixels/s -> km/h
SCORE_FACTOR = 0.02       # pixels travelled -> points

GRASS = (34, 120, 52)
ASPHALT = (60, 60, 66)
LINE = (235, 235, 235)
EDGE = (240, 200, 40)
PLAYER_COLOR = (220, 40, 40)
OBSTACLE_COLORS = [(50, 110, 220), (240, 180, 30), (150, 70, 200), (230, 230, 230)]
