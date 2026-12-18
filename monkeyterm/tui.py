import os
import re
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


ANSI_CODE = re.compile(r"\033\[[0-9;]*m")


def truncate_ansi(line, width):
    out = []
    visible = 0
    colored = False
    index = 0
    while index < len(line):
        match = ANSI_CODE.match(line, index)
        if match:
            out.append(match.group())
            colored = True
            index = match.end()
            continue
        if visible >= width:
            break
        out.append(line[index])
        visible += 1
        index += 1
    if colored:
        out.append("\033[0m")
    return "".join(out)


def set_cursor_shape(style):
    """Apply a DECSCUSR cursor shape; best-effort, no-op when unsupported."""
    shapes = {"block": 2, "underline": 4, "bar": 6}
    code = shapes.get(style)
    if not code:
        return
    try:
        with open("/dev/tty", "w") as tty:
            tty.write(f"\x1b[{code} q")
    except OSError:
        pass


def reset_cursor_shape():
    try:
        with open("/dev/tty", "w") as tty:
            tty.write("\x1b[0 q")
    except OSError:
        pass


def print_frame(lines, last_height):
    """Redraw a frame in place; returns the new height for the next call."""
    import shutil

    width = shutil.get_terminal_size().columns - 1
    lines = [
        truncate_ansi(part, width)
        for line in lines
        for part in (str(line).splitlines() or [""])
    ] or [""]

    if last_height:
        sys.stdout.write(f"\x1b[{last_height - 1}A")
    sys.stdout.write("\r")

    for line_text in lines[:-1]:
        sys.stdout.write(f"\x1b[2K{line_text}\n")
    sys.stdout.write(f"\x1b[2K{lines[-1]}")

    new_height = len(lines)
    if last_height > new_height:
        extra = last_height - new_height
        sys.stdout.write(f"\x1b[{extra}B")
        for _ in range(extra):
            sys.stdout.write("\x1b[2K\x1b[1A")
    sys.stdout.flush()
    return new_height
