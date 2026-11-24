import struct
import socket
import threading
import time


class HCIStringAdvertiser:
    """
    Raw-HCI BLE advertiser for ManufacturerData (works on Raspberry Pi Linux).
    Needs root (sudo).

    We intentionally OMIT LocalName to keep payload small enough:
      ADV data must be <= 31 bytes.
    """

    def __init__(self, device="hci0", interval=0.1, company_id=0xFFFF):
        self.device = device
        self.dev_id = int(device.replace("hci", ""))
        self.interval = interval
        self.company_id = company_id

        self.running = False
        self.thread = None
        self.sock = None
        self.custom_payload = b""

        # Flags AD structure (3 bytes)
        self.flags_ad = bytes.fromhex("020106")
        self.base_header = self.flags_ad

    def _opcode(self, ogf, ocf):
        return (ocf & 0x03FF) | (ogf << 10)

    def _hci_send_cmd(self, ogf, ocf, data=b""):
        opcode = self._opcode(ogf, ocf)
        pkt = struct.pack("<HHB", 0x0001, opcode, len(data)) + data
        self.sock.send(pkt)

    def _open_socket(self):
        self.sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_HCI)
        self.sock.setblocking(True)
        self.sock.bind((self.dev_id,))

    def _close_socket(self):
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None

    def _set_adv_enable(self, enable: bool):
        self._hci_send_cmd(0x08, 0x000A, struct.pack("<B", 0x01 if enable else 0x00))

    def _set_adv_params(self):
        # interval in units of 0.625ms
        itv = int(max(0.02, self.interval) / 0.000625)
        itv = max(0x0020, min(itv, 0x4000))

        # adv type 0x03 = non-connectable undirected
        data = struct.pack(
            "<HHBBBB6sBB",
            itv, itv,
            0x03,  # adv type
            0x00,  # own addr type
            0x00,  # direct addr type
            0x00,  # direct addr
            b"\x00\x00\x00\x00\x00\x00",
            0x07,  # channel map
            0x00   # filter policy
        )
        self._hci_send_cmd(0x08, 0x0006, data)

    def _set_adv_data(self, packet: bytes):
        if len(packet) > 31:
            raise ValueError("Advertising data > 31 bytes")
        data = struct.pack("<B", len(packet)) + packet + bytes(31 - len(packet))
        self._hci_send_cmd(0x08, 0x0008, data)

    def _build_packet(self):
        return self.base_header + self.custom_payload

    def set_text(self, text: str):
        payload = text.encode("utf-8", errors="ignore")

        # ManufacturerData AD structure:
        # len = (type + company_id(2) + payload)
        mfg = bytes([len(payload) + 3, 0xFF]) + self.company_id.to_bytes(2, "little") + payload

        packet = self.base_header + mfg
        if len(packet) > 31:
            raise ValueError(f"Command too long for BLE ADV (len={len(packet)}). Shorten text.")
        self.custom_payload = mfg

    def start(self):
        if self.running:
            return
        self.running = True
        self._open_socket()
        self._set_adv_enable(False)
        self._set_adv_params()

        def loop():
            while self.running:
                pkt = self._build_packet()
                self._set_adv_data(pkt)
                self._set_adv_enable(True)
                time.sleep(self.interval)

        self.thread = threading.Thread(target=loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        try:
            self._set_adv_enable(False)
        except Exception:
            pass
        self._close_socket()
