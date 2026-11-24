from micropython import const

_ADV_TYPE_MANUFACTURER_DATA = const(0xFF)
_ADV_TYPE_SHORT_NAME = const(0x08)
_ADV_TYPE_COMPLETE_NAME = const(0x09)
_ADV_TYPE_SERVICE_DATA = const(0x16)

def get_manufacturer_string(adv_data: bytes):
    i = 0
    while i + 1 < len(adv_data):
        length = adv_data[i]
        if length == 0:
            i += 1
            continue
        end = i + 1 + length
        if end > len(adv_data):
            break
        ad_type = adv_data[i + 1]
        payload = adv_data[i + 2 : end]

        if ad_type == _ADV_TYPE_MANUFACTURER_DATA:
            if len(payload) > 2:
                raw = bytes(payload[2:])  # skip company id bytes
                try:
                    return raw.decode("utf-8", "ignore")
                except UnicodeError:
                    return None

        if ad_type in (_ADV_TYPE_SHORT_NAME, _ADV_TYPE_COMPLETE_NAME, _ADV_TYPE_SERVICE_DATA):
            try:
                return bytes(payload).decode("utf-8", "ignore")
            except UnicodeError:
                return None

        i = end

    # Fallback: try to extract any ASCII command fragments
    ascii_bytes = bytes(b for b in adv_data if 32 <= b <= 126)
    if ascii_bytes:
        try:
            text = ascii_bytes.decode("utf-8", "ignore")
            if ":" in text or "PLAY" in text or "STOP" in text or "VOL" in text:
                return text
        except UnicodeError:
            return None

    return None


def parse_targeted_command(msg: str):
    """
    Returns (module_id, command_full, base_command)
      module_id: int or None
      command_full: e.g. "M0:P1_PLAY3#17"
      base_command: e.g. "P1_PLAY3"
    """
    cmd_full = msg.strip().upper()  # keep #ID
    if ":" not in cmd_full:
        return (None, cmd_full, cmd_full.split("#", 1)[0])

    left, right = cmd_full.split(":", 1)
    if not left.startswith("M"):
        return (None, cmd_full, cmd_full.split("#", 1)[0])

    try:
        module_id = int(left[1:])
    except Exception:
        return (None, cmd_full, cmd_full.split("#", 1)[0])

    base = right.split("#", 1)[0].strip()
    return (module_id, cmd_full, base)
