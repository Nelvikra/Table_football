from machine import Pin
import bluetooth
from micropython import const
import time

from config import (
    MODULE_ID, COMPANY_ID,
    DEFAULT_VOL_P1, DEFAULT_VOL_P2,
    UART_P1_ID, UART_P1_TX,
    UART_P2_ID, UART_P2_TX,
    DEBOUNCE_PLAY
)
from dfplayer import DFPlayer
from ble_adv_parser import get_manufacturer_string, parse_targeted_command


# ---------- LED ----------
led = Pin("LED", Pin.OUT)
led.off()

def blink(times=1, duration=80):
    for _ in range(times):
        led.off()
        time.sleep_ms(duration)
        led.on()
        time.sleep_ms(duration)
    led.on()


# ---------- DFPlayers ----------
p1 = DFPlayer(UART_P1_ID, UART_P1_TX)
p2 = DFPlayer(UART_P2_ID, UART_P2_TX)


# ---------- BLE Scanner ----------
_IRQ_SCAN_RESULT = const(5)
_ADV_TYPE_MANUFACTURER_DATA = const(0xFF)

ble = bluetooth.BLE()
ble.active(True)

# debounce: same PLAY command (including #ID) execute only once
last_play_cmd = None


def handle_command(msg: str):
    global last_play_cmd

    target_module, cmd_full, base = parse_targeted_command(msg)

    # Require module targeting. Ignore if not targeted or wrong module.
    if target_module is None:
        return
    if target_module != MODULE_ID:
        return

    # Debounce only PLAY commands if enabled
    if DEBOUNCE_PLAY and (base.startswith("P1_PLAY") or base.startswith("P2_PLAY")):
        if cmd_full == last_play_cmd:
            return
        last_play_cmd = cmd_full

    # ---- PLAY DFPlayer 1 ----
    if base.startswith("P1_PLAY"):
        try:
            track = int(base[7:])
            blink(2, 80)
            p1.stop()
            time.sleep_ms(50)
            p1.play(track)
        except ValueError:
            pass
        return

    # ---- PLAY DFPlayer 2 ----
    if base.startswith("P2_PLAY"):
        try:
            track = int(base[7:])
            blink(3, 80)
            p2.stop()
            time.sleep_ms(50)
            p2.play(track)
        except ValueError:
            pass
        return

    # ---- STOP ----
    if base == "STOP1":
        blink(1, 120)
        p1.stop()
        return

    if base == "STOP2":
        blink(1, 120)
        p2.stop()
        return

    # ---- VOLUME ----
    if base.startswith("VOL1"):
        try:
            level = int(base[4:])
            p1.set_volume(level)
            blink(1, 60)
        except ValueError:
            pass
        return

    if base.startswith("VOL2"):
        try:
            level = int(base[4:])
            p2.set_volume(level)
            blink(1, 60)
        except ValueError:
            pass
        return


def bt_irq(event, data):
    if event != _IRQ_SCAN_RESULT:
        return

    addr_type, addr, adv_type, rssi, adv_data = data

    msg = get_manufacturer_string(adv_data)
    if not msg:
        return

    if not msg.strip().upper().startswith("M"):
        return

    print("[rx-cmd]", msg)
    try:
        target_module, cmd_full, base = parse_targeted_command(msg)
        print("[rx-parse] target=", target_module, "full=", cmd_full, "base=", base)
    except Exception as exc:
        print("[rx-parse] error:", exc)

    handle_command(msg)


ble.irq(bt_irq)


# Start
time.sleep(2)
p1.set_volume(DEFAULT_VOL_P1)
p2.set_volume(DEFAULT_VOL_P2)

led.on()
print("BLE sound node ready. MODULE_ID =", MODULE_ID)
print("Expected commands: M<id>:P1_PLAYx, M<id>:P2_PLAYx, M<id>:STOP1/2, M<id>:VOL1xx/VOL2xx")

# Scan forever
ble.gap_scan(0, 30000, 30000)

while True:
    time.sleep(1)
