# Incoming camera-team manufacturer company id (kikicker)
IN_COMPANY_ID = 0x1337

# Outgoing company id that our Picos read
OUT_COMPANY_ID = 0xFFFF

# How long one outgoing command is advertised (seconds)
ADV_DURATION = 0.25

# Commander advertiser interval (seconds) for repeated sending
ADV_INTERVAL = 0.1

# -------- Event detection thresholds (tune on table) --------
FAST_BOUNCE_SPEED = 140          # 0..255 (bounce.speed)  :contentReference[oaicite:4]{index=4}
NEAR_GOAL_X = 20                # x <= 20 or x >= 255-20 means near a goal :contentReference[oaicite:5]{index=5}

# -------- 6 events -> Pico command strings --------
# Pico accepts: M<module>:P1_PLAY<track> / P2_PLAY<track> / STOP1/2 / VOL1x/VOL2x
# Each module has 2 DFPlayers
#
# Events:
# 1) Goal (team1)
# 2) Goal (team2)
# 3) Crowd/fans (possession change)
# 4) Bounce (any)
# 5) Bounce fast (hard kick)
# 6) Near goal (danger moment)

EVENT_TO_CMD = {
    "GOAL_T1":       "M0:P1_PLAY1",
    "GOAL_T2":       "M1:P1_PLAY1",
    "FANS":          "M2:P1_PLAY2",
    "BOUNCE":        "M2:P2_PLAY1",
    "BOUNCE_FAST":   "M2:P2_PLAY2",
    "NEAR_GOAL":     "M2:P1_PLAY3",
}

# set volume once at start to avoid initial silence delay
STARTUP_COMMANDS = [
    "M0:VOL120",
    "M0:VOL220",
    "M1:VOL120",
    "M1:VOL220",
    "M2:VOL120",
    "M2:VOL220",
]
