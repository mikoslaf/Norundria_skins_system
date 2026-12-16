"""Wspólne pomoce testów: sztuczne skiny i GitHub udawany w pamięci."""

import io
import random
import zipfile

import pytest
from PIL import Image

from norundria_skins import wizard
from norundria_skins.account import SealError, Vault
from norundria_skins.catalog import Catalog, git_blob_sha
from norundria_skins.config import Settings
from norundria_skins.github_store import FileExists, GitHubError, TreeEntry
from norundria_skins.integrity import Registry
from norundria_skins.uploader import Uploader

SLIM_UNUSED = ((50, 16, 2, 4), (54, 20, 2, 12), (42, 48, 2, 4), (46, 52, 2, 12))


@pytest.fixture(autouse=True)
def no_code_repo_probe(monkeypatch):
    """Sprawdzenie, czy klucz pisze w repo kodu (wizard.code_access, np. w build_app), nie pyta w testach GitHuba."""
    monkeypatch.setattr(wizard, "code_access", lambda token, make_store=None: False)


def make_image(width=64, height=64, seed=0, slim=False) -> Image.Image:
    generator = random.Random(seed)
    image = Image.new("RGBA", (width, height))
    image.putdata([(generator.randrange(256), generator.randrange(256), generator.randrange(256), 255)
                   for _ in range(width * height)])
    if slim:
        scale = width // 64
        for x, y, w, h in SLIM_UNUSED:
            box = (x * scale, y * scale, (x + w) * scale, (y + h) * scale)
            if box[3] <= height:
                image.paste((0, 0, 0, 0), box)
    return image


def encode(image: Image.Image, fmt="PNG", **options) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, fmt, **options)
    return buffer.getvalue()


def make_skin(seed=0, **options) -> bytes:
    return encode(make_image(seed=seed, **options))


class FakeStore:
    def __init__(self, can_write=True):
        self.files: dict[str, bytes] = {}
        self.token = "t" if can_write else ""  # jak w prawdziwym: pisać pozwala klucz, którego GitHub nie odrzucił
        self.rejected_token = ""
        self.token_expiration = ""
        self.commits = 0
        self.downloads = 0
        self.zipballs = 0
        self.blobs: dict[str, bytes] = {}  # historia: treści zostają nawet po usunięciu plików
        self.added_in: dict[str, str] = {}  # ścieżka → commit, który dodał plik (jak commit_of na GitHubie)
        self.nudges: list[str] = []  # puste commity (szturchnięcia strażnika)
        self._seen = None

    @property
    def can_write(self):
        return bool(self.token) and self.token != self.rejected_token

    @can_write.setter
    def can_write(self, value):
        self.token = "t" if value else ""

    def get_tree(self):
        entries = [TreeEntry(path, git_blob_sha(data), len(data)) for path, data in sorted(self.files.items())]
        self.blobs.update({git_blob_sha(data): data for data in self.files.values()})
        changed = entries != self._seen
        self._seen = entries
        return entries, changed

    def _commit(self) -> str:
        self.commits += 1
        return f"{self.commits:040x}"

    def create_file(self, path, content, message):
        if path in self.files:
            raise FileExists("Plik o tej nazwie już istnieje.", 422)
        self.files[path] = content
        self.blobs[git_blob_sha(content)] = content
        commit = self.added_in[path] = self._commit()
        return commit, git_blob_sha(content)

    def commit_files(self, files, message, progress=None):
        added = {path: git_blob_sha(data) for path, data in files.items() if path not in self.files}
        commit = self._commit()
        for path in added:
            self.files[path] = files[path]
            self.added_in[path] = commit
        return commit, added

    def get_blob(self, sha):
        return self.blobs[sha]

    def commit_of(self, path):
        return self.added_in.get(path, "c" * 40)  # plik wpisany wprost do files: jakiś starszy commit

    def empty_commit(self, message):
        self.nudges.append(message)  # bez liczenia w commits: robi to osobny wątek, a testy liczą wysyłki
        return "e" * 40

    def download_raw(self, path, limit):
        self.downloads += 1
        if path not in self.files:
            raise GitHubError(f"Nie udało się pobrać {path} (błąd 404).", 404)
        return self.files[path]

    def download_zipball(self, out, limit):
        self.zipballs += 1
        with zipfile.ZipFile(out, "w") as archive:
            for path, data in self.files.items():
                archive.writestr(f"repo-abc/{path}", data)

    def rules(self):
        return {"deletion", "non_fast_forward", "required_linear_history"}


def fake_seal(data: bytes) -> bytes:
    """Zamiast DPAPI: „szyfrowanie”, które da się sprawdzić na każdym systemie."""
    return b"sealed:" + data[::-1]


def fake_unseal(data: bytes) -> bytes:
    if not data.startswith(b"sealed:"):
        raise SealError("Nieprawidłowe dane.")  # jak plik z innego komputera
    return data[len(b"sealed:"):][::-1]


def make_vault(base_dir) -> Vault:
    return Vault(base_dir / "data" / "konto.bin", seal=fake_seal, unseal=fake_unseal)


@pytest.fixture
def settings(tmp_path):
    return Settings(base_dir=tmp_path, token="t", data_dir=tmp_path / "data", uploader_name="Tester",
                    copy_to_clipboard=False)


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def uploader(settings, store):
    registry = Registry(settings.data_dir, settings.repo, settings.branch)
    return Uploader(settings, store, Catalog(store, settings.data_dir, registry))
