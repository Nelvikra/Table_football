import struct
from machine import I2CTarget, Pin
from game_state import GameState
import event_handler as eh

# ---- I2C1 Konfiguration ----
I2C_ID    = 1
SCL_PIN   = 19          
SDA_PIN   = 18
I2C_FREQ  = 9600        # wie vorgegeben
TARGET_ADDR = 0x43      # Adresse, unter der der Master am I2C-Bus erreichbar ist

# ---- Paket-Layout (18 Byte, little-endian) ----
# X, Y, letztes X, letztes Y, Feldlaenge, Feldbreite   -> int16_t
# Ballgeschwindigkeit                                  -> float
# letzter Ballbesitz                                   -> uint8_t
# Spielstand (2x4 Bit gepackt)                         -> uint8_t
PACKET_FORMAT = "<6hfBB"
PACKET_SIZE   = struct.calcsize(PACKET_FORMAT)  # 18 Byte


class BallI2C:
    def on_i2c_received(self, i2c_target):
        flags = i2c_target.irq().flags()
        if flags & I2CTarget.IRQ_END_WRITE:
            eh.on_new_game_state(self.read_packet())
    
    def __init__(self, i2c_id=I2C_ID, scl=SCL_PIN, sda=SDA_PIN,
                 freq=I2C_FREQ, addr=TARGET_ADDR):
        self.packet_buffer = bytearray(PACKET_SIZE)
        self.addr = addr
        self.i2c = I2CTarget(id=i2c_id, addr=addr,
                              scl=Pin(scl), sda=Pin(sda),
                              mem=self.packet_buffer)
        self.i2c.irq(self.on_i2c_received)

    # Utility function that reads a GameState from the buffer
    def read_packet(self) -> GameState:
        try:
            x, y, last_x, last_y, length, width, speed, owner, score = \
                struct.unpack(PACKET_FORMAT, self.packet_buffer)
            
            x, y = self.convert_coordinates(x, y, length, width)
            last_x, last_y = self.convert_coordinates(last_x, last_y, length, width)
            
            game_state = GameState()
            game_state.current_x_coordinate = x
            game_state.current_y_coordinate = y
            game_state.previous_x_coordinate = last_x
            game_state.previous_y_coordinate = last_y
            game_state.playing_field_length = length
            game_state.playing_field_width = width
            game_state.ball_speed = speed
            game_state.last_possession = owner
            game_state.score_left = ((score & 0xF0) >> 4)
            game_state.score_right = (score & 0x0F)

            return game_state
        except Exception:
            return None
        
    # Utility function that converts the coordinates from the other groups layout into our own
    def convert_coordinates(self, x, y, length, width):
        # Their layout:
        # (x,y) -- (-x,y)
        #   |        |
        # (x,-y) -- (-x,-y)

        # Our layout:
        # (0,y) -- (x,y)
        #   |        |
        # (0,0) -- (x,0)

        return  (length // 2) - x, (width // 2) + y
