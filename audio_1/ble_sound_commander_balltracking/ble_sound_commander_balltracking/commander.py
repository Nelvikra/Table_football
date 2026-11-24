import asyncio
import time
import platform
from typing import Optional, Tuple

from bleak import BleakScanner

from config import (
    IN_COMPANY_ID, IN_TARGET_MAC,
    OUT_COMPANY_ID, ADV_INTERVAL, ADV_DURATION,
    FAST_SHOT_SPEED, NEAR_GOAL_Y, NEAR_GOAL_X, FIELD_W, FIELD_H,
    CORNER_TH, STALL_SPEED_MAX,
    EVENT_TO_CMD, STARTUP_COMMANDS,
)
from hci_adv import HCIStringAdvertiser


def extract_payload(adv) -> Optional[bytes]:
    md = getattr(adv, "manufacturer_data", None) or {}
    if IN_COMPANY_ID in md:
        v = md[IN_COMPANY_ID]
        return bytes(v) if v else None
    return None


def decode_packet(payload: bytes):
    # Layout from camera-team ble_reciever.py:
    # x(2) y(2) possession(1) score_black(1) score_white(1) goal_event(1) speed(2) frame(1)
    if len(payload) < 11:
        return None
    x = int.from_bytes(payload[0:2], "big", signed=False)
    y = int.from_bytes(payload[2:4], "big", signed=False)
    possession = payload[4] # 0 none, 1 white, 2 black 
    score_black = payload[5]
    score_white = payload[6]
    goal_event = payload[7] # 0 none, 1 bottom player scored, 2 top player scored
    speed = int.from_bytes(payload[8:10], "big", signed=False)
    frame = payload[10]
    return x, y, possession, score_black, score_white, goal_event, speed, frame


class Gate:
    def __init__(self):
        self.last_goal_event = 0
        self.last_possession = None
        self.last_speed = 0
        self.last_frame = None
        self.cool = {}

    def allow(self, key: str, cooldown: float) -> bool:
        now = time.monotonic()
        t = self.cool.get(key, 0.0)
        if now - t < cooldown:
            return False
        self.cool[key] = now
        return True


async def advertise_windows(payload: str):
    try:
        from winrt.windows.devices.bluetooth.advertisement import (
            BluetoothLEAdvertisementPublisher,
            BluetoothLEAdvertisementPublisherStatus,
            BluetoothLEManufacturerData,
        )
        from winrt.windows.storage.streams import DataWriter
    except Exception as exc:
        print("[tx-adv] Windows BLE advertising not available:", exc)
        return

    publisher = BluetoothLEAdvertisementPublisher()

    md = BluetoothLEManufacturerData()
    md.company_id = OUT_COMPANY_ID
    writer = DataWriter()
    writer.write_string(payload)
    md.data = writer.detach_buffer()

    adv = publisher.advertisement
    adv.manufacturer_data.clear()
    adv.manufacturer_data.append(md)

    def on_status_changed(sender, args):
        status = args.status
        if status == BluetoothLEAdvertisementPublisherStatus.STARTED:
            print("[tx-adv] started", payload)
        elif status == BluetoothLEAdvertisementPublisherStatus.STOPPED:
            print("[tx-adv] stopped", payload)
        elif status == BluetoothLEAdvertisementPublisherStatus.ABORTED:
            print("[tx-adv] aborted", payload, "error:", args.error)

    publisher.add_status_changed(on_status_changed)
    publisher.start()
    await asyncio.sleep(ADV_DURATION)
    publisher.stop()


async def advertise(advertiser: Optional[HCIStringAdvertiser], base_cmd: str):
    payload = base_cmd
    print(f"[tx-adv] cmd={base_cmd} payload={payload}")
    if platform.system().lower() == "windows":
        await advertise_windows(payload)
        return

    if advertiser is None:
        print("[tx-adv] advertiser not available")
        return

    advertiser.set_text(payload)
    await asyncio.sleep(ADV_DURATION)


async def main():
    adv = None
    if platform.system().lower() != "windows":
        adv = HCIStringAdvertiser(device="hci0", interval=ADV_INTERVAL, company_id=OUT_COMPANY_ID)
        adv.start()

    gate = Gate()

    for cmd in STARTUP_COMMANDS:
        await advertise(adv, cmd)

    async def fire(event_name: str):
        cmd = EVENT_TO_CMD.get(event_name)
        if cmd:
            await advertise(adv, cmd)

    async def on_adv(device, adv_data):
        if IN_TARGET_MAC and getattr(device, "address", "").upper() != IN_TARGET_MAC.upper():
            return

        raw = extract_payload(adv_data)
        if not raw:
            return

        print(f"[rx] mac={getattr(device, 'address', 'UNKNOWN')} rssi={getattr(device, 'rssi', None)} raw={raw}")

        decoded = decode_packet(raw)
        if decoded is None:
            return

        x, y, possession, score_black, score_white, goal_event, speed, frame = decoded
        #print(
         #   "[rx-decoded] x={} y={} possession={} score_black={} score_white={} goal_event={} speed={} frame={}".format(
          #      x, y, possession, score_black, score_white, goal_event, speed, frame
           # )
        #)

        # Only process new frames if possible (frame is 0..255; may wrap)
        if gate.last_frame is not None and frame == gate.last_frame:
            return
        gate.last_frame = frame

        # Event 1/2: goals
        # Trigger only on a rising edge (0 -> 1/2)
        if goal_event in (1, 2) and gate.last_goal_event == 0:
            if goal_event == 1 and gate.allow("GOAL_1", 1.0):
                await fire("GOAL_1")
            elif goal_event == 2 and gate.allow("GOAL_2", 1.0):
                await fire("GOAL_2")
        gate.last_goal_event = goal_event

        # Event 3: possession change (fans)
        if possession in (1, 2):
            if gate.last_possession is None:
                gate.last_possession = possession
            elif possession != gate.last_possession and gate.allow("FANS", 0.8):
                gate.last_possession = possession
                await fire("FANS")

        # Event 4: bounce approximation = speed spike relative to previous frame
        # (since this camera team doesn't send explicit bounce list)
        if speed > gate.last_speed + 120 and gate.allow("BOUNCE", 0.2):
            await fire("BOUNCE")
        gate.last_speed = speed

        # Event 5: fast shot
        if speed >= FAST_SHOT_SPEED and gate.allow("FAST_SHOT", 0.5):
            await fire("FAST_SHOT")

        # Event 6: danger if near goal or corner stall
        near_goal = (y <= NEAR_GOAL_Y) or (y >= (FIELD_H - NEAR_GOAL_Y)) or (x <= NEAR_GOAL_X) or (x >= (FIELD_W - NEAR_GOAL_X))
        in_corner = (x <= CORNER_TH and y <= CORNER_TH) or (x <= CORNER_TH and y >= (FIELD_H - CORNER_TH)) or (x >= (FIELD_W - CORNER_TH) and y <= CORNER_TH) or (x >= (FIELD_W - CORNER_TH) and y >= (FIELD_H - CORNER_TH))
        stall = in_corner and speed <= STALL_SPEED_MAX

        if (near_goal or stall) and gate.allow("DANGER", 0.8):
            await fire("DANGER")

    def cb(device, adv_data):
        asyncio.create_task(on_adv(device, adv_data))

    scanner = BleakScanner(detection_callback=cb)
    await scanner.start()
    print("[commander] scanning ball-tracking sender (company 0x0000) and advertising Pico commands (0xFFFF)")
    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())
