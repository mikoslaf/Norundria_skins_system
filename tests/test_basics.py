"""Nazwy i ustawienia."""

import pytest

from norundria_skins import naming
from norundria_skins.config import ConfigError, load_settings, parse_env


@pytest.mark.parametrize("text,expected", [
    ("Józef Łucznik (2)", "jozef-lucznik-2"),
    ("ŻÓŁĆ__a--b", "zolc-a-b"),
    ("***", ""),
    ("x" * 50, "x" * 32),
])
def test_slugify(text, expected):
    assert naming.slugify(text) == expected


@pytest.mark.parametrize("source,expected", [
    ("https://i.ibb.co/abc/Kowal%20J%C3%B3zek.png?x=1", "kowal-jozek"),
    (r"C:\Skiny\Straż Miejska.PNG", "straz-miejska"),
    ("https://textures.minecraft.net/texture/" + "a1b2" * 16, ""),
])
def test_slug_from_source(source, expected):
    assert naming.slug_from_source(source) == expected


@pytest.mark.parametrize("folder,expected", [
    ("npc", "npc"), ("/NPC/Miasto/", "npc/miasto"), ("skins/npc", "npc"), (r"a\b\c", "a/b/c"),
])
def test_normalize_folder(folder, expected):
    assert naming.normalize_folder(folder) == expected


@pytest.mark.parametrize("folder", ["", "../x", "a/b/c/d", ".hidden", "żaby", "a b"])
def test_normalize_folder_rejects(folder):
    with pytest.raises(ValueError):
        naming.normalize_folder(folder)


def test_skin_paths_and_links():
    path = naming.skin_path("npc/miasto", "kowal", "0123456789ab")
    assert path == "skins/npc/miasto/kowal--0123456789ab.png"
    assert naming.parse_skin_path(path, "f" * 40) == ("npc/miasto", "kowal", "0123456789ab")
    assert naming.parse_skin_path("skins/npc/reczny.png", "f" * 40) == ("npc", "reczny", "f" * 12)
    link = naming.raw_link("a/b", "main", "skins/npc/zły plik.png")
    assert link == "https://raw.githubusercontent.com/a/b/main/skins/npc/z%C5%82y%20plik.png"


@pytest.mark.parametrize("url,own", [
    ("https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/a.png", True),
    ("https://cdn.jsdelivr.net/gh/mikoslaf/norundria_skins@abc/skins/a.png", True),
    ("https://raw.githubusercontent.com/inny/repo/main/a.png", False),
    ("https://i.ibb.co/x/y.png", False),
])
def test_is_own_link(url, own):
    assert naming.is_own_link(url, "mikoslaf/Norundria_skins") is own


def test_parse_env_keeps_windows_paths():
    values = parse_env('# opis\nNPC_FOLDER=D:\\Serwer\\new\\clones\nA="x # y"\nB=1 # komentarz\nC=\nD= # nic\n')
    assert values == {"NPC_FOLDER": "D:\\Serwer\\new\\clones", "A": "x # y", "B": "1", "C": "", "D": ""}


def write_env(tmp_path, text, encoding="utf-8"):
    (tmp_path / ".env").write_text(text, encoding=encoding)


def test_defaults_without_env_file(tmp_path):
    settings = load_settings(tmp_path, {})
    assert settings.token == "" and settings.skin_folder == "npc" and settings.link_style == "commit"
    assert settings.data_dir == tmp_path / "data"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1250"])
def test_notepad_encodings(tmp_path, encoding):
    write_env(tmp_path, "UPLOADER_NAME=Zośka\nSKIN_FOLDER=gracze\n", encoding)
    settings = load_settings(tmp_path, {})
    assert settings.uploader_name == "Zośka" and settings.skin_folder == "gracze"


def test_old_imgbb_key_is_ignored(tmp_path):
    write_env(tmp_path, 'API_KEY="abc123"\n')
    settings = load_settings(tmp_path, {})
    assert settings.token == ""
    assert "API_KEY" in settings.warnings[0] and "abc123" not in settings.warnings[0]


def test_github_key_under_old_name(tmp_path):
    write_env(tmp_path, "API_KEY=github_pat_abc\n")
    assert load_settings(tmp_path, {}).token == "github_pat_abc"


def test_environment_override(tmp_path):
    write_env(tmp_path, "GITHUB_BRANCH=main\n")
    settings = load_settings(tmp_path, {"NORUNDRIA_GITHUB_BRANCH": "test-1", "GITHUB_TOKEN": "ignored"})
    assert settings.branch == "test-1" and settings.token == ""


@pytest.mark.parametrize("line", [
    "SKIN_FOLDER=../x", "WEB_PORT=80", "LINK_STYLE=krotki", "COPY_TO_CLIPBOARD=moze",
    "GITHUB_REPO=samanazwa", "GITHUB_TOKEN=ma spacje",
])
def test_invalid_values(tmp_path, line):
    write_env(tmp_path, line + "\n")
    with pytest.raises(ConfigError):
        load_settings(tmp_path, {})
