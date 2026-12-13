"""Ball tracking I2C output module for dual targets: 0x42 (system) and 0x43 (audio)."""

import math
import struct
import threading
import time

try:
    import smbus2
    _I2C_AVAILABLE = True
except ImportError:
    _I2C_AVAILABLE = False

I2C_BUS = 1
SYSTEM_I2C_ADDR = 0x42
AUDIO_I2C_ADDR = 0x43
SYSTEM_SYNC_A = 0xAA
SYSTEM_SYNC_B = 0x55

# Minimum interval between I2C bursts so the 9600-baud bus keeps idle gaps for peer-taps
I2C_MIN_INTERVAL_S = 0.06

_NO_BALL_SENTINEL = 0x7FFF
_MMPS_TO_KMH = 0.0036

_GOAL_COOLDOWN_S = 5.0
_GOAL_DIRECT_ZONE_MM = 25
_GOAL_TRAJ_ZONE_MM = 120
_GOAL_OPENING_HALF_Y_MM = 140
_GOAL_MIN_VX_MMPS = 300.0
_GOAL_DISAPPEAR_WINDOW_S = 0.35

_lock = threading.Lock()
_bus = None

_state = {
    "prev_pos": None,
    "prev_time": None,
    "last_seen_pos": None,
    "last_seen_time": None,
    "vx_mmps": 0.0,
    "speed_mmps": 0.0,
    "last_possession": 0xFF,  # 0=left, 1=right, 0xFF=unknown
    "score_left": 0,
    "score_right": 0,
    "_goal_cooldown": 0.0,
    "_last_i2c_tx": 0.0,
    "i2c_0x42_ok": False,
    "i2c_0x43_ok": False,
    "last_x": None,
    "last_y": None,
}


def _clamp_u16(val: float, hi: int) -> int:
    return max(0, min(int(round(val)), hi))


def _detect_goal(x, y, now: float, field_size_mm: tuple) -> bool:
    """Detect goals via direct edge zone or disappearance trajectory."""
    if now < _state["_goal_cooldown"]:
        return False

    half_len = field_size_mm[0] / 2.0

    # Direct detection near goal opening
    if x is not None and y is not None and abs(y) <= _GOAL_OPENING_HALF_Y_MM:
        if x <= -half_len + _GOAL_DIRECT_ZONE_MM:
            _state["score_right"] = min(_state["score_right"] + 1, 15)
            _state["_goal_cooldown"] = now + _GOAL_COOLDOWN_S
            return True
        if x >= half_len - _GOAL_DIRECT_ZONE_MM:
            _state["score_left"] = min(_state["score_left"] + 1, 15)
            _state["_goal_cooldown"] = now + _GOAL_COOLDOWN_S
            return True

    # Trajectory detection when fast ball vanishes into goal
    if x is None and _state["last_seen_pos"] is not None and _state["last_seen_time"] is not None:
        if (now - _state["last_seen_time"]) <= _GOAL_DISAPPEAR_WINDOW_S:
            lx, ly = _state["last_seen_pos"]
            vx = _state["vx_mmps"]
            if abs(ly) <= _GOAL_OPENING_HALF_Y_MM:
                if lx <= -half_len + _GOAL_TRAJ_ZONE_MM and vx <= -_GOAL_MIN_VX_MMPS:
                    _state["score_right"] = min(_state["score_right"] + 1, 15)
                    _state["_goal_cooldown"] = now + _GOAL_COOLDOWN_S
                    return True
                if lx >= half_len - _GOAL_TRAJ_ZONE_MM and vx >= _GOAL_MIN_VX_MMPS:
                    _state["score_left"] = min(_state["score_left"] + 1, 15)
                    _state["_goal_cooldown"] = now + _GOAL_COOLDOWN_S
                    return True

    return False


def _update_possession(x: float) -> None:
    _state["last_possession"] = 0 if x < 0 else 1


def _build_audio_packet(x, y, field_size_mm: tuple) -> bytes:
    """Build 18-byte little-endian packet for audio_2 (0x43)."""
    if x is None or y is None:
        px, py = _NO_BALL_SENTINEL, _NO_BALL_SENTINEL
    else:
        px, py = int(round(x)), int(round(y))

    if _state["prev_pos"] is None:
        ppx, ppy = _NO_BALL_SENTINEL, _NO_BALL_SENTINEL
    else:
        ppx, ppy = int(round(_state["prev_pos"][0])), int(round(_state["prev_pos"][1]))

    fl, fw = int(field_size_mm[0]), int(field_size_mm[1])
    speed_mmps = float(_state["speed_mmps"])
    poss = _state["last_possession"] & 0xFF
    score = ((_state["score_left"] & 0x0F) << 4) | (_state["score_right"] & 0x0F)

    return struct.pack("<6hfBB", px, py, ppx, ppy, fl, fw, speed_mmps, poss, score)


def _build_system_packet(x, y, field_size_mm: tuple) -> bytes:
    """Build 20-byte packet for system Side-Picos (0x42)."""
    fl, fw = int(field_size_mm[0]), int(field_size_mm[1])
    half_l, half_w = fl / 2.0, fw / 2.0

    # System uses unsigned (0..field_w, 0..field_h); hold last known pos when ball is missing
    if x is not None and y is not None:
        ux = _clamp_u16(x + half_l, fl)
        uy = _clamp_u16(y + half_w, fw)
    elif _state["last_seen_pos"] is not None:
        ux = _clamp_u16(_state["last_seen_pos"][0] + half_l, fl)
        uy = _clamp_u16(_state["last_seen_pos"][1] + half_w, fw)
    else:
        ux, uy = fl // 2, fw // 2

    if _state["prev_pos"] is not None:
        pux = _clamp_u16(_state["prev_pos"][0] + half_l, fl)
        puy = _clamp_u16(_state["prev_pos"][1] + half_w, fw)
    else:
        pux, puy = ux, uy

    speed_kmh = float(_state["speed_mmps"] * _MMPS_TO_KMH)
    poss_raw = _state["last_possession"]
    poss_sys = 1 if poss_raw == 0 else (2 if poss_raw == 1 else 0)
    score = ((_state["score_left"] & 0x0F) << 4) | (_state["score_right"] & 0x0F)

    header_coords = struct.pack(">BB6H", SYSTEM_SYNC_A, SYSTEM_SYNC_B, ux, uy, pux, puy, fl, fw)
    tail = struct.pack("<fBB", speed_kmh, poss_sys, score)
    return header_coords + tail


def _get_bus():
    global _bus
    if not _I2C_AVAILABLE:
        return None
    if _bus is None:
        _bus = smbus2.SMBus(I2C_BUS)
    return _bus


def close_i2c() -> None:
    global _bus
    if _bus is not None:
        try:
            _bus.close()
        except OSError:
            pass
        _bus = None


def _send_i2c(system_packet: bytes, audio_packet: bytes, verbose: bool = False) -> None:
    if not _I2C_AVAILABLE:
        _state["i2c_0x42_ok"] = False
        _state["i2c_0x43_ok"] = False
        if verbose:
            print(f"[OUTPUT] 0x42 ({len(system_packet)}B): {system_packet.hex(' ').upper()}")
            print(f"[OUTPUT] 0x43 ({len(audio_packet)}B): {audio_packet.hex(' ').upper()}")
        return

    try:
        bus = _get_bus()
    except OSError as e:
        _state["i2c_0x42_ok"] = False
        _state["i2c_0x43_ok"] = False
        if verbose:
            print(f"[OUTPUT] I2C bus init error: {e}")
        return

    # 0x42 (system): raw 20-byte write without register prefix
    try:
        bus.i2c_rdwr(smbus2.i2c_msg.write(SYSTEM_I2C_ADDR, system_packet))
        _state["i2c_0x42_ok"] = True
    except OSError as e:
        _state["i2c_0x42_ok"] = False
        if verbose:
            print(f"[OUTPUT] I2C 0x42 write error: {e}")

    # 0x43 (audio_2): 18-byte write with register 0x00 for MicroPython I2CTarget memory offset
    try:
        bus.write_i2c_block_data(AUDIO_I2C_ADDR, 0, list(audio_packet))
        _state["i2c_0x43_ok"] = True
    except OSError as e:
        _state["i2c_0x43_ok"] = False
        if verbose:
            print(f"[OUTPUT] I2C 0x43 write error: {e}")


def output_position(ballpos_mm, fieldSize_mm=(1200, 680), verbose: bool = False) -> None:
    """Update tracking state and transmit dual-format I2C packets."""
    now = time.monotonic()

    with _lock:
        if ballpos_mm is not None:
            x, y = ballpos_mm
        else:
            x, y = None, None

        _state["last_x"] = x
        _state["last_y"] = y

        if x is not None and _state["prev_pos"] is not None and _state["prev_time"] is not None:
            dt = now - _state["prev_time"]
            if dt > 0:
                dx = x - _state["prev_pos"][0]
                dy = y - _state["prev_pos"][1]
                _state["vx_mmps"] = dx / dt
                _state["speed_mmps"] = math.hypot(dx, dy) / dt

        if x is not None:
            _update_possession(x)

        goal_scored = _detect_goal(x, y, now, fieldSize_mm)

        if verbose:
            pos_str = f"x={x:.1f} y={y:.1f}" if x is not None else "None"
            print(
                f"[OUTPUT] Ball={pos_str} | Speed={_state['speed_mmps'] * _MMPS_TO_KMH:.1f} km/h | "
                f"Score={_state['score_left']}:{_state['score_right']}"
            )

        # Send immediately on goal, otherwise respect bus idle interval
        if goal_scored or (now - _state["_last_i2c_tx"]) >= I2C_MIN_INTERVAL_S:
            system_pkt = _build_system_packet(x, y, fieldSize_mm)
            audio_pkt = _build_audio_packet(x, y, fieldSize_mm)
            _send_i2c(system_pkt, audio_pkt, verbose=verbose)
            _state["_last_i2c_tx"] = now

        if x is not None:
            _state["prev_pos"] = (x, y)
            _state["prev_time"] = now
            _state["last_seen_pos"] = (x, y)
            _state["last_seen_time"] = now


def reset_score() -> None:
    """Reset score counters to 0:0."""
    with _lock:
        _state["score_left"] = 0
        _state["score_right"] = 0
        _state["_goal_cooldown"] = 0.0
        _state["_last_i2c_tx"] = 0.0


def reset_state() -> None:
    """Reset all tracking state."""
    with _lock:
        _state["prev_pos"] = None
        _state["prev_time"] = None
        _state["last_seen_pos"] = None
        _state["last_seen_time"] = None
        _state["vx_mmps"] = 0.0
        _state["speed_mmps"] = 0.0
        _state["last_possession"] = 0xFF
        _state["score_left"] = 0
        _state["score_right"] = 0
        _state["_goal_cooldown"] = 0.0
        _state["_last_i2c_tx"] = 0.0


def get_status() -> dict:
    """Return thread-safe snapshot of current tracking/I2C status."""
    with _lock:
        return {
            "ball_detected": _state["last_x"] is not None,
            "x_mm": round(_state["last_x"], 1) if _state["last_x"] is not None else None,
            "y_mm": round(_state["last_y"], 1) if _state["last_y"] is not None else None,
            "speed_kmh": round(_state["speed_mmps"] * _MMPS_TO_KMH, 1),
            "score_left": _state["score_left"],
            "score_right": _state["score_right"],
            "i2c_0x42_ok": _state["i2c_0x42_ok"],
            "i2c_0x43_ok": _state["i2c_0x43_ok"],
        }
