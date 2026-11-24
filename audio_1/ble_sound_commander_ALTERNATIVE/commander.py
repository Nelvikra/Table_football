import asyncio
import time
from typing import Optional, Tuple, List

from bleak import BleakScanner

from config import (
    IN_COMPANY_ID, OUT_COMPANY_ID,
    ADV_DURATION, ADV_INTERVAL,
    FAST_BOUNCE_SPEED, NEAR_GOAL_X,
    EVENT_TO_CMD, STARTUP_COMMANDS,
)
from hci_adv import HCIStringAdvertiser


def get_incoming_bla_bytes(adv) -> Optional[bytes]:
    md = getattr(adv, "manufacturer_data", None) or {}
    if IN_COMPANY_ID in md:
        val = md[IN_COMPANY_ID]
        return bytes(val) if val else None
    return None


def decode_scores(raw: bytes) -> Tuple[int, int]:
    b0 = raw[0]
    t1 = (b0 >> 4) & 0x0F
    t2 = b0 & 0x0F
    return t1, t2


def decode_bounces(raw: bytes) -> List[Tuple[int, int, int, int, int]]:
    # bounces start at byte 1, each bounce 4 bytes, up to 3 bounces
    out = []
    if len(raw) < 5:
        return out

    i = 1
    idx = 0
    while i + 4 <= len(raw) and idx < 3:
        chunk = raw[i:i+4]
        value = int.from_bytes(chunk, "big")
        x = (value >> 23) & 0xFF
        y = (value >> 16) & 0x7F
        speed = (value >> 8) & 0xFF
        frame = (value >> 1) & 0x7F
        poss = value & 0x01  # 0=T1, 1=T2
        out.append((x, y, speed, frame, poss))
        i += 4
        idx += 1

    return out


class EventGate:
    def __init__(self):
        self.last_score: Optional[Tuple[int, int]] = None
        self.last_possession: Optional[int] = None
        self.seen_bounces = set()
        self.cooldowns = {}

    def allow(self, key: str, cooldown: float) -> bool:
        now = time.monotonic()
        t = self.cooldowns.get(key, 0.0)
        if now - t < cooldown:
            return False
        self.cooldowns[key] = now
        return True


async def advertise_command(advertiser: HCIStringAdvertiser, base_cmd: str, duration: float):
    seq = int(time.time() * 1000) % 100000
    advertiser.set_text(f"{base_cmd}#{seq}")
    await asyncio.sleep(duration)


async def main():
    advertiser = HCIStringAdvertiser(
        device="hci0",
        interval=ADV_INTERVAL,
        company_id=OUT_COMPANY_ID
    )
    advertiser.start()

    gate = EventGate()

    for cmd in STARTUP_COMMANDS:
        await advertise_command(advertiser, cmd, ADV_DURATION)

    async def fire(event_name: str):
        cmd = EVENT_TO_CMD.get(event_name)
        if cmd:
            await advertise_command(advertiser, cmd, ADV_DURATION)

    async def on_pkt(device, adv):
        raw = get_incoming_bla_bytes(adv)
        if not raw or len(raw) < 1:
            return

        t1, t2 = decode_scores(raw)
        bounces = decode_bounces(raw)

        # Event 1/2: goals via score increment
        if gate.last_score is None:
            gate.last_score = (t1, t2)
        else:
            p1, p2 = gate.last_score
            if t1 > p1 and gate.allow("GOAL_T1", 0.8):
                await fire("GOAL_T1")
            if t2 > p2 and gate.allow("GOAL_T2", 0.8):
                await fire("GOAL_T2")
            gate.last_score = (t1, t2)

        # Events 3..6 based on bounces
        for (x, y, speed, frame, poss) in bounces:
            bounce_key = (x, y, speed, frame, poss)
            if bounce_key in gate.seen_bounces:
                continue
            gate.seen_bounces.add(bounce_key)

            # Event 4: bounce (any)
            if gate.allow("BOUNCE", 0.15):
                await fire("BOUNCE")

            # Event 5: fast bounce
            if speed >= FAST_BOUNCE_SPEED and gate.allow("BOUNCE_FAST", 0.25):
                await fire("BOUNCE_FAST")

            # Event 6: near goal danger
            if (x <= NEAR_GOAL_X or x >= (255 - NEAR_GOAL_X)) and gate.allow("NEAR_GOAL", 0.6):
                await fire("NEAR_GOAL")

            # Event 3: fans on possession change
            if gate.last_possession is None:
                gate.last_possession = poss
            else:
                if poss != gate.last_possession and gate.allow("FANS", 0.8):
                    await fire("FANS")
                gate.last_possession = poss

    def cb(device, adv):
        asyncio.create_task(on_pkt(device, adv))

    scanner = BleakScanner(detection_callback=cb)
    await scanner.start()
    print("[commander] scanning IN=0x1337 and advertising OUT=0xFFFF")
    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())
