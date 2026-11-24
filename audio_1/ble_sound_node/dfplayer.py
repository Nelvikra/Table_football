from machine import UART, Pin
import time

class DFPlayer:
    def __init__(self, uart_id: int, tx_pin: int, baudrate: int = 9600):
        self.uart = UART(uart_id, baudrate=baudrate, tx=Pin(tx_pin))

    def _send(self, cmd: int, p1: int = 0, p2: int = 0):
        self.uart.write(bytes([0x7E, 0xFF, 0x06, cmd, 0x00, p1, p2, 0xEF]))

    def play(self, track: int):
        self._send(0x03, (track >> 8) & 0xFF, track & 0xFF)

    def stop(self):
        self._send(0x16)

    def set_volume(self, level: int):
        if level < 0:
            level = 0
        if level > 30:
            level = 30
        self._send(0x06, 0, level)
        time.sleep_ms(10)
