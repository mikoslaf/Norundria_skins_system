"""Skrót klawiszowy z pliku .env (HOTKEY), np. „ctrl+alt+v”."""

from dataclasses import dataclass

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 1, 2, 4, 8
DEFAULT = "ctrl+alt+v"
OFF = ("", "brak", "off", "false", "nie", "0")

_MODIFIERS = {"ctrl": MOD_CONTROL, "control": MOD_CONTROL, "ctl": MOD_CONTROL, "alt": MOD_ALT,
              "shift": MOD_SHIFT, "win": MOD_WIN, "windows": MOD_WIN}
_LABELS = ((MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"), (MOD_WIN, "Win"))
# Ctrl+Alt to w Windows to samo co prawy Alt: Ctrl+Alt+A pisze „ą” na polskiej klawiaturze.
_ALTGR_LETTERS = "acelnosuxz"


@dataclass(frozen=True)
class Hotkey:
    modifiers: int
    key: int  # kod klawisza Windows (virtual-key)
    label: str


def _key_code(name: str) -> tuple[int, str] | None:
    if len(name) == 1 and (name.isascii() and name.isalnum()):
        return ord(name.upper()), name.upper()
    if name.startswith("f") and name[1:].isdigit() and 1 <= int(name[1:]) <= 24:
        return 0x70 + int(name[1:]) - 1, name.upper()
    return None


def parse_hotkey(text: str) -> Hotkey | None:
    """None, gdy skrót jest wyłączony. ValueError z podpowiedzią, gdy wpis jest błędny."""
    text = text.strip().lower().replace(" ", "")
    if text in OFF:
        return None
    *modifier_names, key_name = text.split("+")
    modifiers = 0
    for name in modifier_names:
        if name not in _MODIFIERS:
            raise ValueError(f"nie znam klawisza „{name}”. Przykład: ctrl+alt+v")
        modifiers |= _MODIFIERS[name]
    code = _key_code(key_name)
    if code is None:
        raise ValueError(f"ostatni ma być litera, cyfra albo F1-F24 (jest „{key_name}”). Przykład: ctrl+alt+v")
    key, key_label = code
    function_key = key >= 0x70
    if not modifiers & (MOD_CONTROL | MOD_ALT | MOD_WIN) and not (function_key and (modifiers or key >= 0x7C)):
        raise ValueError("dodaj ctrl albo alt, żeby skrót nie przeszkadzał w pisaniu. Przykład: ctrl+alt+v")
    if modifiers & (MOD_CONTROL | MOD_ALT) == MOD_CONTROL | MOD_ALT and key_label.lower() in _ALTGR_LETTERS:
        raise ValueError(f"ctrl+alt+{key_label.lower()} zabrałby polską literę (prawy Alt+{key_label}). "
                         "Wybierz inną literę, np. ctrl+alt+v")
    label = "+".join([name for flag, name in _LABELS if modifiers & flag] + [key_label])
    return Hotkey(modifiers, key, label)
