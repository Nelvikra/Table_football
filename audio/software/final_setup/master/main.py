from access_point import AccessPoint
from ball_i2c import BallI2C
import emulator

# Create WLAN Access Point
wap = AccessPoint(password="kicker1234", essid="Kicker-TFF")
wap.wap_create()
wap.server_start()

# I2C1-Target fuer die Ball-Eventdaten.
# Der Master stellt seine Kennzahlen nun als I2C-Target bereit,
# statt den Bus per Polling aktiv auszulesen.
ball_i2c = BallI2C()

emulator.start(wap)