import time
from machine import Pin
from dfplayer import DFPlayer
from access_point import AccessPoint
from master_comm import MasterComm

# Communication with Slaves
master = MasterComm(clk_pin=12, data_pin=13)
SLAVES = [0x41, 0x42]                           # Adjust here the slave addresses

# DFPlayer
player_1 = DFPlayer(uart_id=0, tx=16, rx=17)
player_1.volume(20)
player_2 = DFPlayer(uart_id=1, tx=4, rx=5)   
player_2.volume(20)

# Commands
CMD = {
    'ANPFIFF':      0x10,
    'JUBEL':        0x11,
    'AWWW':         0x12,
    'GOAL':         0x13,
    'HYMNE_GER':    0x20,
    'HYMNE_FCB':    0x21,
    'LAOLA_HR':     0x31,
    'LAOLA_VR':     0x32,
    'SCHIRI':       0x40,
    'BOO':          0x41,
    'GRILLEN':      0x42,
    'VOLUME_0':     0x66,
    'VOLUME_5':     0x60,
    'VOLUME_10':    0x61,
    'VOLUME_15':    0x62,
    'VOLUME_20':    0x63,
    'VOLUME_25':    0x64,
    'VOLUME_30':    0x65
}

# Sound Steuerung
def spiele_anpfiff():
    print("Spiele: Anpfiff")
    player_1.play_folder(1, 1)
    player_2.play_folder(1, 1)
    for slave in SLAVES:
        master.send(slave, CMD['ANPFIFF'])

def spiele_jubel():
    print("Spiele: Jubel")
    player_1.play_folder(1, 2)
    player_2.play_folder(1, 2)
    for slave in SLAVES:
        master.send(slave, CMD['JUBEL'])

def spiele_awww():
    print("Spiele: Awww")
    player_1.play_folder(1, 3)
    player_2.play_folder(1, 3)
    for slave in SLAVES:
        master.send(slave, CMD['AWWW'])

def spiele_goal():
    print("Spiele: Gooooalll")
    player_1.play_folder(1, 4)
    player_2.play_folder(1, 4)
    for slave in SLAVES:
        master.send(slave, CMD['GOAL'])

def spiele_hymne_ger():
    print("Spiele: Hymne Germany")
    player_1.play_folder(2, 1)
    player_2.play_folder(2, 1)
    for slave in SLAVES:
        master.send(slave, CMD['HYMNE_GER'])

def spiele_hymne_fcb():
    print("Spiele: Hymne FCB")
    player_1.play_folder(2, 2)
    player_2.play_folder(2, 2)
    for slave in SLAVES:
        master.send(slave, CMD['HYMNE_FCB'])

def spiele_laola_welle():
    print("Spiele: Laola Welle")
    player_1.play_folder(3, 1)
    time.sleep_ms(300)
    player_2.play_folder(3, 1)
    time.sleep_ms(300)
    for slave in SLAVES:
        master.send(slave, CMD['LAOLA_HR'])
    time.sleep_ms(300)
    for slave in SLAVES:
        master.send(slave, CMD['LAOLA_VR'])
    time.sleep_ms(300)
    for slave in SLAVES:
        master.send(slave, CMD['LAOLA_HR'])
    time.sleep_ms(300)
    for slave in SLAVES:
        master.send(slave, CMD['LAOLA_VR'])

def spiele_boo():
    print("Spiele: Boooo")
    player_1.play_folder(4, 1)
    player_2.play_folder(4, 1)
    for slave in SLAVES:
        master.send(slave, CMD['BOO'])

def spiele_grillen():
    print("Spiele: Grillen")
    player_1.play_folder(4, 2)
    player_2.play_folder(4, 2)
    for slave in SLAVES:
        master.send(slave, CMD['GRILLEN'])

def spiele_schiri():
    print("Spiele: Schiri")
    player_1.play_folder(4, 3)
    player_2.play_folder(4, 3)
    for slave in SLAVES:
        master.send(slave, CMD['SCHIRI'])

def set_volume(level: int, wap: AccessPoint):
    if level not in [5, 10, 15, 20, 25, 30]:
        return
    print(f"Set volume to {level}")
    wap.set_volume(level)
    player_1.volume(level)
    player_2.volume(level)
    for slave in SLAVES:
        master.send(slave, CMD[f'VOLUME_{level}'])