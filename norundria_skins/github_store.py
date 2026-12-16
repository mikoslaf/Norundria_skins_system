"""Jedyny moduł rozmawiający z GitHubem. Potrafi tylko dodawać pliki w skins/.

Każde zapytanie przechodzi przez listę dozwolonych operacji (_check_allowed), więc usuwanie,
nadpisywanie i wymuszanie historii jest niemożliwe, nawet gdyby ktoś o to poprosił.
"""

import base64
import io
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import BinaryIO
from urllib.parse import quote

import requests

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"


class GitHubError(Exception):
    """Komunikat przeznaczony dla użytkownika."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class FileExists(GitHubError):
    pass


class TooLarge(GitHubError):
    """Pobierany plik przekroczył limit. Treść repozytorium mógł dodać każdy z kluczem, więc jej nie ufamy."""


class ForbiddenOperation(Exception):
    """Próba operacji spoza listy dozwolonych. To zawsze błąd programu."""


@dataclass(frozen=True)
class TreeEntry:
    path: str
    sha: str
    size: int = 0


_ALLOWED = (
    ("GET", r"/git/trees/.+"),
    ("GET", r"/git/ref/heads/.+"),
    ("GET", r"/git/commits/[0-9a-f]{40}"),
    ("GET", r"/git/blobs/[0-9a-f]{40}"),
    ("GET", r"/rules/branches/.+"),
    ("GET", r"/commits"),
    ("GET", r"/zipball/.+"),
    ("PUT", r"/contents/skins/.+"),
    ("POST", r"/git/blobs"),
    ("POST", r"/git/trees"),
    ("POST", r"/git/commits"),
    ("PATCH", r"/git/refs/heads/.+"),
)


class GitHubStore:
    def __init__(self, repo: str, branch: str, token: str = "", session: requests.Session | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.repo = repo
        self.branch = branch
        self.token = token
        self.token_expiration = ""
        self.rejected_token = ""  # klucz, który GitHub odrzucił (wygasł albo cofnięty): już nie pozwala pisać
        self._session = session or requests.Session()
        self._sleep = sleep
        self._etag = ""
        self._tree: list[TreeEntry] = []

    @property
    def can_write(self) -> bool:
        return bool(self.token) and self.token != self.rejected_token

    # ---------------------------------------------------------------- transport

    def _check_allowed(self, method: str, path: str, body: dict | None) -> None:
        allowed = any(method == verb and re.fullmatch(pattern, path) for verb, pattern in _ALLOWED)
        if not allowed or ".." in path.split("/"):
            raise ForbiddenOperation(f"{method} {path}")
        body = body or {}
        if method == "PUT" and ("sha" in body or body.get("branch") != self.branch):
            raise ForbiddenOperation("Zapis pliku z „sha” (nadpisanie) albo na inną gałąź.")
        if method == "PATCH" and (body.get("force") is not False or path != f"/git/refs/heads/{self.branch}"):
            raise ForbiddenOperation("Gałąź wolno tylko przesuwać do przodu.")
        if method == "POST" and path == "/git/trees":
            if not body.get("base_tree"):
                raise ForbiddenOperation("Drzewo bez base_tree usunęłoby wszystkie inne pliki.")
            for entry in body.get("tree", []):
                if not entry.get("sha") or entry.get("type") != "blob" or not entry["path"].startswith("skins/"):
                    raise ForbiddenOperation(f"Niedozwolony wpis drzewa: {entry.get('path')}")

    def _request(self, method: str, path: str, *, params: dict | None = None, body: dict | None = None,
                 headers: dict | None = None, ok: tuple[int, ...] = (200, 201),
                 stream: bool = False) -> requests.Response:
        self._check_allowed(method, path, body)
        all_headers = {"Accept": "application/vnd.github+json", "User-Agent": "norundria-skins",
                       **(headers or {})}
        if self.token:
            all_headers["Authorization"] = f"Bearer {self.token}"
        try:
            response = self._session.request(method, f"{API}/repos/{self.repo}{path}", params=params,
                                             json=body, headers=all_headers, timeout=30, stream=stream)
        except requests.RequestException as error:
            raise GitHubError("Brak połączenia z GitHubem. Sprawdź internet.") from error
        expiration = response.headers.get("github-authentication-token-expiration")
        if expiration:
            self.token_expiration = expiration[:10]
        if response.status_code not in ok:
            raise self._error(response, method)
        return response

    def _error(self, response: requests.Response, method: str) -> GitHubError:
        status = response.status_code
        try:
            message = response.json().get("message", "")
        except ValueError:
            message = ""
        if status == 401:
            text = "Klucz jest nieprawidłowy albo wygasł. Poproś administratora o nowy."
            self.rejected_token = self.token
        elif status in (403, 429) and ("rate limit" in message.lower() or "retry-after" in response.headers):
            text = "GitHub chwilowo ogranicza liczbę zapytań. Spróbuj za kilka minut."
        elif status in (403, 404) and method != "GET":
            text = "Klucz nie pozwala na zapis (potrzebne: Contents – Read and write dla repozytorium skinów)."
        elif status == 404:
            text = f"Nie znaleziono repozytorium „{self.repo}” lub gałęzi „{self.branch}”."
        else:
            text = f"GitHub zwrócił błąd {status}: {message}"[:300]
        error = GitHubError(text, status)
        error.retry_after = response.headers.get("retry-after")
        return error

    # ---------------------------------------------------------------- odczyt

    def head_sha(self) -> str:
        return self._request("GET", f"/git/ref/heads/{self.branch}").json()["object"]["sha"]

    def _tree_at(self, ref: str) -> list[TreeEntry] | None:
        response = self._request("GET", f"/git/trees/{ref}", params={"recursive": "1"}, ok=(200, 404, 409))
        if response.status_code != 200:
            return None
        return self._entries(response.json())

    @staticmethod
    def _entries(data: dict) -> list[TreeEntry]:
        if data.get("truncated"):
            raise GitHubError("Repozytorium ma za dużo plików, żeby odczytać je naraz.")
        return [TreeEntry(item["path"], item["sha"], item.get("size", 0))
                for item in data["tree"] if item["type"] == "blob"]

    def get_tree(self) -> tuple[list[TreeEntry], bool]:
        """(pliki na gałęzi, czy coś się zmieniło od poprzedniego wywołania)."""
        headers = {"If-None-Match": self._etag} if self._etag else {}
        response = self._request("GET", f"/git/trees/{self.branch}", params={"recursive": "1"},
                                 headers=headers, ok=(200, 304, 404, 409))
        if response.status_code == 304:
            return self._tree, False
        if response.status_code != 200:
            self.head_sha()  # zgłosi błąd, jeśli gałąź nie istnieje; inaczej repo jest po prostu puste
            self._tree, self._etag = [], ""
            return [], True
        self._tree = self._entries(response.json())
        self._etag = response.headers.get("ETag", "")
        return self._tree, True

    def rules(self) -> set[str]:
        return {rule["type"] for rule in self._request("GET", f"/rules/branches/{self.branch}").json()}

    def commit_of(self, path: str) -> str:
        """Ostatni commit, który dotknął pliku (dla niezmiennych plików: ten, który go dodał)."""
        commits = self._request("GET", "/commits", params={"path": path, "sha": self.branch, "per_page": 1}).json()
        if not commits:
            raise GitHubError("Nie znaleziono commita dla tego pliku.")
        return commits[0]["sha"]

    @staticmethod
    def _copy(response: requests.Response, out: BinaryIO, limit: int, what: str) -> None:
        """Przepisuje treść odpowiedzi kawałkami i przerywa po przekroczeniu limitu bajtów."""
        total = 0
        try:
            with response:
                for chunk in response.iter_content(65536):
                    total += len(chunk)
                    if total > limit:
                        raise TooLarge(f"Za dużo danych do pobrania ({what}: ponad {limit // 1_000_000} MB). "
                                       "Zgłoś to administratorowi.", 413)
                    out.write(chunk)
        except requests.RequestException as error:
            raise GitHubError("Brak połączenia z GitHubem. Sprawdź internet.") from error

    def download_raw(self, path: str, limit: int) -> bytes:
        """Plik z gałęzi (raw.githubusercontent.com), najwyżej limit bajtów."""
        try:
            response = self._session.get(f"{RAW}/{self.repo}/{self.branch}/{quote(path)}", timeout=30, stream=True)
        except requests.RequestException as error:
            raise GitHubError("Brak połączenia z GitHubem. Sprawdź internet.") from error
        if response.status_code != 200:
            response.close()
            raise GitHubError(f"Nie udało się pobrać {path} (błąd {response.status_code}).", response.status_code)
        buffer = io.BytesIO()
        self._copy(response, buffer, limit, path)
        return buffer.getvalue()

    def get_blob(self, sha: str) -> bytes:
        """Treść pliku po sumie git. Działa też dla usuniętych, bo historii repo nie da się skasować."""
        return base64.b64decode(self._request("GET", f"/git/blobs/{sha}").json()["content"])

    def download_zipball(self, out: BinaryIO, limit: int) -> None:
        """Archiwum całej gałęzi zapisuje do out (plik albo bufor), najwyżej limit bajtów."""
        self._copy(self._request("GET", f"/zipball/{self.branch}", stream=True), out, limit, "Archiwum repozytorium")

    # ---------------------------------------------------------------- zapis (tylko dodawanie)

    def create_file(self, path: str, content: bytes, message: str) -> tuple[str, str]:
        """Dodaje NOWY plik. Zwraca (sha commita, sha pliku). Rzuca FileExists, gdy ścieżka jest zajęta."""
        body = {"message": message, "content": base64.b64encode(content).decode(), "branch": self.branch}
        for attempt in range(4):
            response = self._request("PUT", f"/contents/{quote(path)}", body=body, ok=(201, 409, 422))
            if response.status_code == 201:
                data = response.json()
                return data["commit"]["sha"], data["content"]["sha"]
            if response.status_code == 422:
                if "sha" in response.json().get("message", ""):
                    raise FileExists("Plik o tej nazwie już istnieje.", 422)
                raise self._error(response, "PUT")
            self._sleep(0.5 * (attempt + 1))  # 409: ktoś inny właśnie dodał plik
        raise GitHubError("GitHub jest zajęty (kilka wysyłek naraz). Spróbuj ponownie.", 409)

    def commit_files(self, files: dict[str, bytes], message: str,
                     progress: Callable[[int, int], None] | None = None) -> tuple[str, dict[str, str]]:
        """Dodaje wiele NOWYCH plików jednym commitem; istniejące ścieżki pomija.

        Zwraca (sha commita, {ścieżka: sha pliku} faktycznie dodanych).
        """
        interval = 1.0 if len(files) > 20 else 0.0  # GitHub ogranicza zapytania tworzące treść
        blobs = {}
        for number, (path, content) in enumerate(files.items(), start=1):
            started = time.monotonic()
            blobs[path] = self._create_blob(content)
            if progress:
                progress(number, len(files))
            if interval:
                self._sleep(max(0.0, interval - (time.monotonic() - started)))

        for attempt in range(5):
            head = self.head_sha()
            base_tree = self._request("GET", f"/git/commits/{head}").json()["tree"]["sha"]
            existing = {entry.path for entry in self._tree_at(base_tree) or []}
            added = {path: sha for path, sha in blobs.items() if path not in existing}
            if not added:
                return head, {}
            tree = self._request("POST", "/git/trees", body={
                "base_tree": base_tree,
                "tree": [{"path": path, "mode": "100644", "type": "blob", "sha": sha}
                         for path, sha in added.items()],
            }).json()["sha"]
            commit = self._request("POST", "/git/commits",
                                   body={"message": message, "tree": tree, "parents": [head]}).json()["sha"]
            response = self._request("PATCH", f"/git/refs/heads/{self.branch}",
                                     body={"sha": commit, "force": False}, ok=(200, 422))
            if response.status_code == 200:
                return commit, added
            self._sleep(0.5 * (attempt + 1))  # gałąź się przesunęła: budujemy commit od nowa
        raise GitHubError("Nie udało się zapisać commita (repozytorium stale się zmienia).")

    def empty_commit(self, message: str) -> str:
        """Commit bez zmian w plikach na końcu gałęzi: uruchamia workflow, które ruszają przy każdym pushu
        (strażnika). Gałąź tylko przesuwa się do przodu; gdy ktoś zdążył ją przesunąć, GitHub odrzuca zmianę
        i nic się nie dzieje (tamten push też uruchomił strażnika). Zwraca sha commita albo pusty napis."""
        head = self.head_sha()
        tree = self._request("GET", f"/git/commits/{head}").json()["tree"]["sha"]
        commit = self._request("POST", "/git/commits",
                               body={"message": message, "tree": tree, "parents": [head]}).json()["sha"]
        response = self._request("PATCH", f"/git/refs/heads/{self.branch}", body={"sha": commit, "force": False},
                                 ok=(200, 422))
        return commit if response.status_code == 200 else ""

    def check_write(self) -> None:
        """Sprawdza, czy klucz pozwala dodawać pliki, niczego nie zmieniając.

        Tworzy pusty obiekt git, którego nie wskazuje żadna gałąź (GitHub sam go potem sprząta).
        Bez uprawnienia do zapisu rzuca GitHubError z wyjaśnieniem.
        """
        self._request("POST", "/git/blobs", body={"content": "", "encoding": "utf-8"})

    def _create_blob(self, content: bytes) -> str:
        body = {"content": base64.b64encode(content).decode(), "encoding": "base64"}
        for _ in range(5):
            try:
                return self._request("POST", "/git/blobs", body=body).json()["sha"]
            except GitHubError as error:
                retry = getattr(error, "retry_after", None)
                if not retry:
                    raise
                self._sleep(min(float(retry), 900))
        raise GitHubError("GitHub stale ogranicza liczbę zapytań. Spróbuj później.")
