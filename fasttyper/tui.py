import os
import sys
import termios

UP = "\x1b[A"
DOWN = "\x1b[B"
LEFT = "\x1b[D"
RIGHT = "\x1b[C"
ENTER = ("\r", "\n")
ESC = "\x1b"


def read_key():
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        attributes = termios.tcgetattr(fd)
        attributes[3] &= ~(termios.ICANON | termios.ECHO)
        attributes[6][termios.VMIN] = 1
        attributes[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSADRAIN, attributes)

        sequence = os.read(fd, 1)
        if sequence == b"\x1b":
            attributes[6][termios.VMIN] = 0
            attributes[6][termios.VTIME] = 1
            termios.tcsetattr(fd, termios.TCSADRAIN, attributes)

            while len(sequence) < 3:
                more = os.read(fd, 1)
                if not more:
                    break
                sequence += more

        return sequence.decode(errors="replace")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
