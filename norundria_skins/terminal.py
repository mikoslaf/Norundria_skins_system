"""Kolory w czarnym oknie: zielone „√”, czerwone „×”, żółte „!” i wyróżnione linki."""

import os
import sys

_RESET = "\033[0m"
_STYLES = {"√": "\033[92m", "×": "\033[91m", "!": "\033[93m"}
_LINK = "\033[96m"
_PROMPT = "\033[1m"


def enable() -> bool:
    """Włącza kolory, gdy wyjście to okno konsoli. W Windows trzeba to włączyć osobno."""
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if sys.platform != "win32":
        return True
    try:
        import ctypes

        kernel = ctypes.windll.kernel32
        handle = kernel.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel.SetConsoleMode(handle, mode.value | 0x0004))  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except (AttributeError, OSError):
        return False


def colorize(text: str) -> str:
    lines = []
    for line in text.split("\n"):
        stripped = line.lstrip()
        style = _STYLES.get(stripped[:1]) if stripped[1:2] == " " else None
        if stripped.startswith(("https://", "http://")):
            style = _LINK
        lines.append(f"{style}{line}{_RESET}" if style else line)
    return "\n".join(lines)


def prompt(text: str) -> str:
    return f"{_PROMPT}{text}{_RESET}"
