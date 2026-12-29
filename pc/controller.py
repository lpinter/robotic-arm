"""Send Xbox controller input to the arm (Windows, uses built-in XInput).

python pc/controller.py --test              print values only
python pc/controller.py --serial COM5       over USB (pip install pyserial)
python pc/controller.py --host 192.168.1.50 over WiFi

Left stick: turn / tilt.  Right stick X: head.  A: center.  Ctrl+C: quit.
"""
import argparse
import ctypes
import socket
import time

DEADZONE = 8000
BUTTON_A = 0x1000


class Gamepad(ctypes.Structure):
    _fields_ = [("buttons", ctypes.c_uint16),
                ("lt", ctypes.c_uint8), ("rt", ctypes.c_uint8),
                ("lx", ctypes.c_int16), ("ly", ctypes.c_int16),
                ("rx", ctypes.c_int16), ("ry", ctypes.c_int16)]


class State(ctypes.Structure):
    _fields_ = [("packet", ctypes.c_uint32), ("pad", Gamepad)]


def speed(raw):
    """Stick value to -1000..1000, with a dead zone around center."""
    size = min(abs(raw), 32767)
    if size < DEADZONE:
        return 0
    value = round((size - DEADZONE) * 1000 / (32767 - DEADZONE))
    return value if raw > 0 else -value


def read_pad(xinput):
    state = State()
    for index in range(4):
        if xinput.XInputGetState(index, ctypes.byref(state)) == 0:
            return state.pad
    return None


def arm_command(pad):
    """The "pan,tilt,head,center" command the firmware expects."""
    center = int(bool(pad.buttons & BUTTON_A))
    return f"{speed(pad.lx)},{speed(pad.ly)},{speed(pad.rx)},{center}"


def load_xinput():
    return ctypes.windll.LoadLibrary("xinput1_4.dll")


def open_output(args):
    if args.host:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        return lambda data: sock.sendto(data, (args.host, 4210))
    if args.serial:
        import serial
        port = serial.Serial(baudrate=115200, write_timeout=1)
        port.port = args.serial
        port.dtr = port.rts = False  # avoid resetting the board
        port.open()
        return port.write
    return lambda data: None


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--host", help="IP address of the arm")
    target.add_argument("--serial", help="COM port of the arm")
    target.add_argument("--test", action="store_true")
    args = parser.parse_args()

    xinput = load_xinput()
    send = open_output(args)
    try:
        while True:
            pad = read_pad(xinput)
            if pad is None:
                # Send nothing: the arm stops itself after 300 ms.
                print("\rNo controller found" + " " * 20, end="", flush=True)
                time.sleep(0.5)
                continue
            command = arm_command(pad)
            send((command + "\n").encode())
            print(f"\r{command:<40}", end="", flush=True)
            time.sleep(0.02)
    except KeyboardInterrupt:
        send(b"0,0,0,0\n")
        print("\nStopped")


if __name__ == "__main__":
    main()
