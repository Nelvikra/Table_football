# Incoming camera-team company ID.
IN_COMPANY_ID = 0x0000

# Optional filter:"D8:3A:DD:02:4F:26" or "" to disable
IN_TARGET_MAC = "D8:3A:DD:02:4F:26"

# Outgoing company id that our Picos listen to
OUT_COMPANY_ID = 0xFFFF

# Advertiser timing
ADV_INTERVAL = 0.1   # seconds (raw HCI interval)
ADV_DURATION = 0.25  # seconds per command broadcast

# --- thresholds (tune) ---
FAST_SHOT_SPEED = 450          # speed is 16-bit in payload
NEAR_GOAL_Y = 60               # y <= this or y >= (FIELD_H - this)
NEAR_GOAL_X = 60               # x <= this or x >= (FIELD_W - this)
FIELD_W = 1000                 # sender uses 1000x700 config in Main.py
FIELD_H = 700

CORNER_TH = 50                 # for CORNER/STALL event
STALL_SPEED_MAX = 60

# --- 6 events -> Pico command strings ---
# Commands must be short; commander will add #seq automatically.
EVENT_TO_CMD = {
    # 1/2: goals
    #"GOAL_1": "M0:P1_PLAY1",
    "GOAL_1": "M0:P1_PLAY1",
    "GOAL_2": "M0:P1_PLAY1",
    #"GOAL_2": "M1:P1_PLAY1",

    # 3: fans (possession change)
    "FANS": "M0:P1_PLAY2", #M2

    # 4: bounce (we approximate as 'speed spike')
    "BOUNCE": "M0:P2_PLAY1", #M2

    # 5: fast shot
    "FAST_SHOT": "M0:P2_PLAY2", #M2

    # 6: danger / corner / stuck
    "DANGER": "M0:P1_PLAY3", #M2
}

# Optional startup commands to set volumes on all modules
STARTUP_COMMANDS = [
    "M0:VOL120", "M0:VOL220",
    "M1:VOL120", "M1:VOL220",
    "M2:VOL120", "M2:VOL220",
]
