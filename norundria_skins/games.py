"""Foldery gry Minecraft na tym komputerze."""

import os
from pathlib import Path


def _children(folder: Path) -> list[Path]:
    try:
        return sorted(child for child in folder.iterdir() if child.is_dir())
    except OSError:
        return []


def game_folders(environ=None, home: Path | None = None) -> list[tuple[str, Path]]:
    """Foldery gry na tym komputerze: zwykły launcher (.minecraft), Prism Launcher, Modrinth i CurseForge."""
    environ = os.environ if environ is None else environ
    home = home or Path.home()
    roots: list[tuple[str, Path]] = []
    appdata = environ.get("APPDATA")
    if appdata:
        roots.append(("Minecraft", Path(appdata) / ".minecraft"))
        for instance in _children(Path(appdata) / "PrismLauncher" / "instances"):
            roots += [(f"Prism Launcher: {instance.name}", instance / name) for name in (".minecraft", "minecraft")]
        roots += [(f"Modrinth: {profile.name}", profile)
                  for profile in _children(Path(appdata) / "ModrinthApp" / "profiles")]
    else:
        roots.append(("Minecraft", home / ".minecraft"))
    for instance in _children(home / "curseforge" / "minecraft" / "Instances"):
        roots.append((f"CurseForge: {instance.name}", instance))
    return [(label, root) for label, root in roots if root.is_dir()]
