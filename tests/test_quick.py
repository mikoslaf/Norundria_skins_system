"""Skrót klawiszowy: ustawienie HOTKEY, rozpoznawanie schowka i wysyłanie ze schowka."""

import pyperclip
import pytest
from conftest import FakeStore, make_image, make_skin, make_vault

from norundria_skins import background, imaging, quick, updates, wizard
from norundria_skins.account import Account
from norundria_skins.app import App
from norundria_skins.catalog import Catalog
from norundria_skins.cli import Console
from norundria_skins.clipboard import Clip, classify, html_fragment, img_src
from norundria_skins.config import ConfigError, load_settings
from norundria_skins.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, parse_hotkey
from norundria_skins.imaging import ImageError
from norundria_skins.integrity import Registry
from norundria_skins.uploader import Uploader

OWN = "https://raw.githubusercontent.com/mikoslaf/Norundria_skins/main/skins/npc/kowal--0123456789ab.png"


# ---------------------------------------------------------------- HOTKEY

@pytest.mark.parametrize("text,modifiers,key,label", [
    ("ctrl+alt+v", MOD_CONTROL | MOD_ALT, ord("V"), "Ctrl+Alt+V"),
    (" Alt + Ctrl + V ", MOD_CONTROL | MOD_ALT, ord("V"), "Ctrl+Alt+V"),
    ("ctrl+shift+f9", MOD_CONTROL | MOD_SHIFT, 0x78, "Ctrl+Shift+F9"),
    ("shift+f5", MOD_SHIFT, 0x74, "Shift+F5"),
    ("f13", 0, 0x7C, "F13"),
    ("ctrl+alt+shift+f12", MOD_CONTROL | MOD_ALT | MOD_SHIFT, 0x7B, "Ctrl+Alt+Shift+F12"),
    ("ctrl+7", MOD_CONTROL, ord("7"), "Ctrl+7"),
])
def test_parse_hotkey(text, modifiers, key, label):
    hotkey = parse_hotkey(text)
    assert (hotkey.modifiers, hotkey.key, hotkey.label) == (modifiers, key, label)


@pytest.mark.parametrize("text", ["", "brak", "OFF", "false", "nie"])
def test_hotkey_can_be_turned_off(text):
    assert parse_hotkey(text) is None


@pytest.mark.parametrize("text,hint", [
    ("v", "ctrl albo alt"),
    ("shift+v", "ctrl albo alt"),
    ("f5", "ctrl albo alt"),
    ("ctrl+alt+a", "polską literę"),
    ("ctrl+alt+s", "polską literę"),
    ("ctrl+alt+shift+a", "polską literę"),
    ("super+v", "nie znam"),
    ("ctrl+alt+enter", "litera, cyfra"),
    ("ctrl+alt+", "litera, cyfra"),
])
def test_bad_hotkeys_explain_themselves(text, hint):
    with pytest.raises(ValueError, match=hint):
        parse_hotkey(text)


def test_hotkey_setting(tmp_path):
    assert load_settings(tmp_path, {}).hotkey.label == "Ctrl+Alt+V"
    assert load_settings(tmp_path, {"NORUNDRIA_HOTKEY": "brak"}).hotkey is None
    (tmp_path / ".env").write_text("HOTKEY=ctrl+alt+z\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="HOTKEY"):
        load_settings(tmp_path, {})


# ---------------------------------------------------------------- schowek

def test_img_src():
    assert img_src('<p><img alt="x" src="https://a.pl/s.png?a=1&amp;b=2"></p>') == "https://a.pl/s.png?a=1&b=2"
    assert img_src("<IMG SRC='http://a.pl/s.png'>") == "http://a.pl/s.png"
    assert img_src("<img src=https://a.pl/s.png width=64>") == "https://a.pl/s.png"
    assert img_src('<img src="data:image/png;base64,AAAA">') == ""
    assert img_src('<img src="/s.png">') == ""
    assert img_src("<p>bez obrazka</p>") == ""


def test_html_fragment_uses_offsets():
    body = '<html><body><!--StartFragment--><img src="https://a.pl/ż.png"><!--EndFragment--></body></html>'
    header = "Version:0.9\r\nStartHTML:{:010d}\r\nEndHTML:{:010d}\r\nStartFragment:{:010d}\r\nEndFragment:{:010d}\r\n"
    size = len(header.format(0, 0, 0, 0))
    raw_body = body.encode("utf-8")
    start = size + raw_body.index(b"<img")
    end = size + raw_body.index(b"<!--EndFragment")
    raw = header.format(size, size + len(raw_body), start, end).encode() + raw_body
    assert html_fragment(raw) == '<img src="https://a.pl/ż.png">'
    assert html_fragment(b"<img src='x'>") == "<img src='x'>"


def test_classify(tmp_path):
    repo = "mikoslaf/Norundria_skins"
    skin = tmp_path / "mój skin.png"
    skin.write_bytes(b"x")
    page = '<img src="https://a.pl/s.png">'
    cases = [
        (Clip(text="  https://a.pl/s.png \r\n"), ("url", "https://a.pl/s.png")),
        (Clip(text="<https://a.pl/s.png>"), ("url", "https://a.pl/s.png")),
        (Clip(text=OWN), ("own", OWN)),
        (Clip(text=f'"{skin}"'), ("file", str(skin))),
        (Clip(text=str(skin)), ("file", str(skin))),
        (Clip(files=(str(skin),)), ("file", str(skin))),
        (Clip(files=("a.png", "b.png")), ("many", "")),
        (Clip(text="Zobacz https://a.pl/s.png"), ("text", "Zobacz https://a.pl/s.png")),
        (Clip(text="Kowal", html=page, png=b"png"), ("text", "Kowal")),
        (Clip(html=page, png=b"png"), ("url", "https://a.pl/s.png")),
        (Clip(html=f'<img src="{OWN}">'), ("own", OWN)),
        (Clip(png=b"png", bitmap=True), ("png", "")),
        (Clip(bitmap=True), ("bitmap", "")),
        (Clip(), ("empty", "")),
    ]
    for clip, expected in cases:
        source = classify(clip, repo)
        assert (source.kind, source.value) == expected, clip
    assert classify(Clip(html=page, png=b"png"), repo).png == b"png"  # zapas, gdyby link nie działał


# ---------------------------------------------------------------- wysyłanie ze schowka

class Clipboard:
    def __init__(self, clip=None, error=None):
        self.clip = clip or Clip()
        self.error = error
        self.copied = []

    def read(self):
        if self.error:
            raise self.error
        return self.clip

    def copy(self, text):
        self.copied.append(text)


@pytest.fixture
def app(settings, store, uploader):
    return App(settings, store, uploader.catalog, uploader)


def sender_for(app, clip=None, **options):
    board = Clipboard(clip, **options)
    return quick.QuickSender(app, lambda: "npc/miasto", read_clipboard=board.read, copy=board.copy), board


def test_send_link_from_clipboard(app, store, monkeypatch):
    monkeypatch.setattr(imaging, "fetch_image", lambda url, **_: (make_skin(seed=3), url))
    sender, board = sender_for(app, Clip(text="https://a.pl/kowal.png"))
    outcome = sender.send()
    assert outcome.ok and outcome.title.startswith("Skin wysłany (")
    assert "„kowal”, folder npc/miasto" in outcome.text and "w schowku" in outcome.text
    assert board.copied == [outcome.link] and sender.last_link == outcome.link
    assert outcome.link.endswith(f"skins/npc/miasto/kowal--{outcome.skin_id}.png")
    assert list(store.files) == [f"skins/npc/miasto/kowal--{outcome.skin_id}.png"]

    again = sender.send()
    assert again.ok and again.title == "Ten skin już był w repo" and again.link == outcome.link
    assert store.commits == 1


def test_send_file_and_image_bytes(app, store, tmp_path):
    path = tmp_path / "Łucznik.png"
    path.write_bytes(make_skin(seed=4))
    sender, _ = sender_for(app, Clip(files=(str(path),)))
    outcome = sender.send()
    assert outcome.ok and "„lucznik”" in outcome.text

    sender, board = sender_for(app, Clip(png=make_skin(seed=5), bitmap=True))
    outcome = sender.send()
    assert outcome.ok and board.copied == [outcome.link]
    meta = app.catalog.find(outcome.skin_id).meta
    assert meta["source"]["type"] == "clipboard" and meta["name"] == "schowek"


def test_falls_back_to_copied_image_when_link_fails(app, monkeypatch):
    def broken(url, **_):
        raise ImageError("Serwer odpowiedział błędem 403.")

    monkeypatch.setattr(imaging, "fetch_image", broken)
    sender, _ = sender_for(app, Clip(html='<img src="https://cdn.pl/s.png">', png=make_skin(seed=6)))
    outcome = sender.send()
    assert outcome.ok
    assert app.catalog.find(outcome.skin_id).meta["source"]["url"] == "https://cdn.pl/s.png"

    sender, board = sender_for(app, Clip(text="https://cdn.pl/s.png"))
    outcome = sender.send()
    assert not outcome.ok and outcome.text == "Serwer odpowiedział błędem 403." and board.copied == []


@pytest.mark.parametrize("clip,hint", [
    (Clip(), "Schowek jest pusty"),
    (Clip(text="kowal"), "jest tekst"),
    (Clip(files=("a.png", "b.png")), "kilka plików"),
    (Clip(bitmap=True), "bez przezroczystości"),
])
def test_nothing_is_sent_without_an_image(app, store, clip, hint):
    sender, board = sender_for(app, clip)
    outcome = sender.send()
    assert not outcome.ok and hint in outcome.text
    assert store.files == {} and board.copied == []


def test_own_link_is_left_alone(app, store):
    sender, board = sender_for(app, Clip(text=OWN))
    outcome = sender.send()
    assert outcome.ok and outcome.link == OWN and board.copied == [] and store.files == {}


def test_problems_become_messages(app, store, settings, tmp_path, monkeypatch):
    store.can_write = False
    sender, _ = sender_for(app, Clip(png=make_skin()))
    assert "klucz dostępu" in sender.send().text and "otworzyć galerię" in sender.send().text
    store.can_write = True

    from conftest import encode
    sender, _ = sender_for(app, Clip(png=encode(make_image(100, 50))))
    outcome = sender.send()
    assert not outcome.ok and "100×50" in outcome.text and "konsolę albo stronę" in outcome.text

    sender, _ = sender_for(app, error=OSError("zajęty"))
    assert "Nie udało się odczytać schowka" in sender.send().text

    monkeypatch.setattr(app.uploader, "add", lambda *a, **k: 1 / 0)
    sender, _ = sender_for(app, Clip(png=make_skin()))
    outcome = sender.send()
    assert not outcome.ok and "Nieoczekiwany błąd" in outcome.text
    assert "ZeroDivisionError" in (settings.data_dir / "errors.log").read_text(encoding="utf-8")
    assert store.files == {}


class KeyedStore(FakeStore):
    """Jak prawdziwy: może pisać tylko z kluczem. Na start klucza nie ma."""

    def __init__(self):
        super().__init__(can_write=False)


def test_key_typed_in_another_window_is_picked_up(settings, monkeypatch):
    for name in ("NORUNDRIA_GITHUB_TOKEN", "NORUNDRIA_GITHUB_BRANCH", "NORUNDRIA_GITHUB_REPO"):
        monkeypatch.delenv(name, raising=False)
    settings = settings.__class__(**{**settings.__dict__, "token": ""})
    store = KeyedStore()
    catalog = Catalog(store, settings.data_dir, Registry(settings.data_dir, settings.repo, settings.branch))
    app = App(settings, store, catalog, Uploader(settings, store, catalog), vault=make_vault(settings.base_dir))
    sender, _ = sender_for(app, Clip(png=make_skin(seed=11)))
    assert "klucz dostępu" in sender.send().text

    make_vault(settings.base_dir).save(Account("github_pat_nowy_klucz_123", "Tester"))  # galeria albo :klucz
    outcome = sender.send()
    assert outcome.ok and store.token == app.settings.token == "github_pat_nowy_klucz_123"


def test_nick_typed_in_another_window_is_picked_up(settings, store, monkeypatch):
    monkeypatch.delenv("NORUNDRIA_UPLOADER_NAME", raising=False)
    settings = settings.__class__(**{**settings.__dict__, "uploader_name": ""})
    catalog = Catalog(store, settings.data_dir, Registry(settings.data_dir, settings.repo, settings.branch))
    vault = make_vault(settings.base_dir)
    vault.save(Account(store.token, ""))
    app = App(settings, store, catalog, Uploader(settings, store, catalog), vault=vault)
    sender, _ = sender_for(app, Clip(png=make_skin(seed=12)))
    refused = sender.send()
    assert not refused.ok and "nick" in refused.text and not store.files

    make_vault(settings.base_dir).save(Account(store.token, "Kasia"))  # nick wpisany w galerii albo w konsoli
    assert sender.send().ok and app.uploader.settings.uploader_name == "Kasia"


def test_copy_failure_is_reported_but_link_kept(app):
    def broken(_):
        raise pyperclip.PyperclipException("zajęty")

    sender = quick.QuickSender(app, lambda: "npc", read_clipboard=lambda: Clip(png=make_skin(seed=8)), copy=broken)
    outcome = sender.send()
    assert outcome.ok and ":historia" in outcome.text and sender.last_link == outcome.link


def test_second_press_while_sending(app):
    sender, _ = sender_for(app, Clip(png=make_skin()))
    sender._busy.acquire()
    try:
        outcome = sender.send()
    finally:
        sender._busy.release()
    assert not outcome.ok and "jeszcze się wysyła" in outcome.text


# ---------------------------------------------------------------- ikonka i konsola (bez pokazywania ikonki)

def test_tray_menu(app, monkeypatch):
    monkeypatch.setattr(background, "autostart_enabled", lambda: True)
    controller = background.TrayApp(app, folder=lambda: "npc", gallery_url="http://localhost:8765")
    labels = [(item.label, item.enabled, item.checked) for item in controller.menu()]
    assert labels == [("Wyślij skin ze schowka\tCtrl+Alt+V", True, False), ("Skopiuj ostatni link", False, False),
                      ("Otwórz galerię", True, False), ("Raporty z sesji", True, False), ("", True, False),
                      ("Uruchamiaj w tle razem z Windows", True, True)]
    quitting = background.TrayApp(app, folder=lambda: "npc", gallery_url="", on_quit=lambda: None).menu()
    assert quitting[-1].label == "Zakończ" and not quitting[2].enabled
    assert "Raporty z sesji" not in [item.label for item in quitting]  # strona nie ruszyła, więc nie ma czego otworzyć


def test_tray_offers_the_update(app, monkeypatch):
    monkeypatch.setattr(background, "autostart_enabled", lambda: False)
    app.update = updates.Update("9.0.0", "https://github.com/mikoslaf/Norundria_skins_system/releases/tag/v9.0.0")
    opened, shown = [], []
    monkeypatch.setattr(background.webbrowser, "open", opened.append)
    for gallery, page, hint in (("http://localhost:8765", "http://localhost:8765/#/tools", "jednym przyciskiem"),
                                ("", app.update.url, "stronę wydania")):  # strona nie ruszyła
        controller = background.TrayApp(app, folder=lambda: "npc", gallery_url=gallery)
        monkeypatch.setattr(controller.tray, "notify", lambda *args: shown.append(args))
        item = controller.menu()[-1]
        assert item.label == "Zaktualizuj do wersji 9.0.0…"
        item.action()
        controller.notify_update(app.update)
        assert shown[-1][0] == "Jest nowa wersja programu (9.0.0)" and hint in shown[-1][1]
        controller.open_last()  # kliknięcie powiadomienia
        assert opened[-2:] == [page, page]


def test_tray_send_notifies_and_reports(app, monkeypatch):
    shown, reported = [], []
    sender, _ = sender_for(app, Clip(png=make_skin(seed=9)))
    controller = background.TrayApp(app, folder=lambda: "npc", gallery_url="http://localhost:8765",
                                    on_outcome=reported.append, sender=sender)
    monkeypatch.setattr(controller.tray, "notify", lambda *args: shown.append(args))
    opened = []
    monkeypatch.setattr(background.webbrowser, "open", opened.append)
    controller.send()
    assert shown[0][0].startswith("Skin wysłany") and shown[0][2] is False
    assert reported[0].link and controller.last_skin == reported[0].skin_id
    controller.open_last()
    assert opened == [f"http://localhost:8765/#/skin/{reported[0].skin_id}"]


def test_console_reports_hotkey_results(app):
    lines, prompts = [], []
    console = Console(app, say=lines.append)
    console.reprompt = lambda: prompts.append(1)
    console.report_quick(quick.Outcome(True, "Skin wysłany (1,2 s)", "„kowal”, folder npc.", link="https://x/y.png",
                                       warnings=("Źródło to JPEG.",)))
    assert lines == ["\n  √ Skin wysłany (1,2 s). „kowal”, folder npc.", "  ! Źródło to JPEG.", "  https://x/y.png"]
    assert prompts == [1]


def test_shortcut_items_reach_powershell(tmp_path, monkeypatch):
    calls = []

    class Done:
        returncode = 0
        stdout = "C:\\a.lnk\r\n".encode()

    monkeypatch.setattr(wizard.subprocess, "run", lambda command, env, **_: calls.append(env) or Done())
    wizard.create_shortcuts(tmp_path, tmp_path / "Autostart", (background.AUTOSTART,))
    assert calls[0]["NS_ITEMS"] == "Norundria Skins w tle>w_tle.bat>--cicho>7"
    assert calls[0]["NS_FOLDER"] == str(tmp_path / "Autostart")
    wizard.create_shortcuts(tmp_path)
    assert calls[1]["NS_ITEMS"] == "Norundria Skins>galeria.bat>>7|Norundria konsola>start.bat>>1"


# ---------------------------------------------------------------- uruchamianie w tle (bez prawdziwych procesów)

class Launcher:
    """Udawany Windows dla background.launch: ikonka, proces w tle, stan strony i przeglądarka."""

    def __init__(self, monkeypatch, tmp_path, running=False, locked=""):
        from norundria_skins.web import runner

        (tmp_path / ".env.example").write_text("SKIN_FOLDER=npc\n", encoding="utf-8")
        self.running, self.started, self.opened, self.boxes, self.said = running, [], [], [], []
        monkeypatch.setattr(background.sys, "platform", "win32")
        monkeypatch.setattr(background.tray, "is_running", lambda: self.running)
        monkeypatch.setattr(background.tray, "message_box", lambda text, error=False: self.boxes.append(text))
        monkeypatch.setattr(background.subprocess, "Popen", self.popen)
        monkeypatch.setattr(background.webbrowser, "open", self.opened.append)
        monkeypatch.setattr(runner, "page_state", lambda port: {"app": "norundria-skins", "locked": locked})

    def popen(self, command, **options):
        self.started.append(command)
        self.running = True  # ikonka pojawia się od razu

        class Process:
            def poll(self):
                return None
        return Process()


@pytest.mark.parametrize("quiet,gallery,locked,opened", [
    (False, True, "", True),  # skrót „Norundria Skins”: zawsze galeria
    (False, False, "", False),  # w_tle.bat z kluczem: tylko ikonka
    (False, False, "missing", True),  # w_tle.bat bez klucza: galeria, żeby go wpisać
    (True, False, "missing", False),  # autostart: bez okien (powiadomienie pokaże proces w tle)
])
def test_launch_opens_the_gallery_when_needed(tmp_path, monkeypatch, quiet, gallery, locked, opened):
    launcher = Launcher(monkeypatch, tmp_path, locked=locked)
    assert background.launch(tmp_path, quiet, launcher.said.append, open_gallery=gallery) == 0
    assert (tmp_path / ".env").is_file() and launcher.started[0][-2:] == (["--tlo", "--cicho"] if quiet else
                                                                          ["norundria_skins", "--tlo"])
    assert launcher.opened == (["http://localhost:8765"] if opened else []) and launcher.boxes == []


def test_launch_when_already_running_or_failing(tmp_path, monkeypatch):
    launcher = Launcher(monkeypatch, tmp_path, running=True)
    background.launch(tmp_path, False, launcher.said.append, open_gallery=True)
    assert launcher.opened == ["http://localhost:8765"] and launcher.started == [] and launcher.boxes == []
    background.launch(tmp_path, False, launcher.said.append)
    assert "już działa" in launcher.boxes[0] and launcher.started == []

    launcher = Launcher(monkeypatch, tmp_path)
    monkeypatch.setattr(background, "wait_for", lambda ready, process, seconds=10: False)  # ikonka się nie pojawiła
    background.launch(tmp_path, False, launcher.said.append, open_gallery=True)
    assert "Nie udało się uruchomić programu w tle" in launcher.boxes[0] and launcher.opened == []


def test_wait_for_returns_as_soon_as_ready():
    answers = iter([False, False, True])

    class Process:
        def poll(self):
            return None
    assert background.wait_for(lambda: next(answers), Process(), seconds=5)
