"""Zmyślone logi gry do testów sesji: ten sam układ linii co w prawdziwych, wymyślone nicki, postacie i słowa."""

import gzip
import os
from datetime import datetime, timedelta
from pathlib import Path

MONTHS = "sty lut mar kwi maj cze lip sie wrz paź lis gru".split()
NARRATOR = "Mistrz"  # konto, na które uruchomiono grę
HEADER = "[Render thread/INFO] [net.minecraft.client.gui.NewChatGui/]: [CHAT] "


def stamp(at: datetime) -> str:
    return f"[{at:%d}{MONTHS[at.month - 1]}.{at:%Y %H:%M:%S}.{at.microsecond // 1000:03}]"


def moment(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M")


class Log:
    """Linie jednego pliku; każda następna jest o step sekund później."""

    def __init__(self, start: str, step: int = 20, account: str = NARRATOR):
        self.at = moment(start)
        self.step = timedelta(seconds=step)
        self.rows: list[str] = []
        if account:
            self.raw(f"[main/INFO] [mojang/Minecraft]: Setting user: {account}")

    def raw(self, text: str) -> "Log":
        self.rows.append(f"{stamp(self.at)} {text}")
        self.at += self.step
        return self

    def chat(self, *messages: str) -> "Log":
        for message in messages:
            self.raw(HEADER + message)
        return self

    def say(self, who: str, nick: str, *texts: str, how: str = "L", speech: str = "wsp") -> "Log":
        return self.chat(*(f"[{how}][{who}][{nick}]{f'({speech})' if speech else ''}: {text}" for text in texts))

    def talk(self, people: dict[str, str], lines: int) -> "Log":
        """Zwykła rozmowa: postacie {nick: postać} mówią po kolei."""
        speakers = list(people.items())
        for number in range(lines):
            nick, who = speakers[number % len(speakers)]
            self.say(who, nick, f"Kwestia numer {number}.")
        return self

    def wait(self, minutes: float) -> "Log":
        self.at += timedelta(minutes=minutes)
        return self

    def quit(self) -> "Log":
        return self.raw("[Render thread/INFO] [net.minecraft.client.Minecraft/]: Stopping!")

    def text(self) -> str:
        return "".join(f"{row}\r\n" for row in self.rows)

    def write(self, folder: Path, name: str, encoding: str = "cp1250") -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path, data = folder / name, self.text().encode(encoding)
        path.write_bytes(gzip.compress(data) if name.endswith(".gz") else data)
        os.utime(path, (self.at.timestamp(), self.at.timestamp()))
        return path


# Drużyna używana w większości testów: nick gracza → postać tak, jak zapisuje ją czat
TEAM = {"Kasia_K": "BaldrikMiedziobrody", "Tomek99": "Mira", NARRATOR: "Kapitan_Borys"}
