"""Testy strażnika: skrypt z pliku workflow uruchamiany na prawdziwym, lokalnym repozytorium git."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).parents[1] / "skins_repo" / ".github" / "workflows" / "append-only-guard.yml"
A = "skins/npc/a--0123456789ab.png"
B = "skins/npc/b--ba9876543210.png"
PNG_A = b"\x89PNG\r\n\x1a\n\x00\x00obraz A"
PNG_B = b"\x89PNG\r\n\x1a\n\x00\x00obraz B"

ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "core.autocrlf",
    "GIT_CONFIG_VALUE_0": "false",
}
for variable in ("GITHUB_TOKEN", "GITHUB_REPOSITORY", "GITHUB_EVENT_PATH", "GITHUB_EVENT_NAME"):
    ENV.pop(variable, None)


def guard_script() -> str:
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["straznik"]["steps"]
    return next(step["run"] for step in steps if "run" in step)


def git(cwd, *args) -> bytes:
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, check=True, capture_output=True).stdout


class Repo:
    def __init__(self, root: Path):
        self.origin = root / "origin.git"
        self.work = root / "work"
        self.runner = root / "runner"
        self.script = root / "guard.py"
        self.script.write_text(guard_script(), encoding="utf-8")
        git(root, "init", "--bare", "-b", "main", str(self.origin))
        git(root, "clone", "--quiet", str(self.origin), str(self.work))
        git(self.work, "checkout", "-q", "-B", "main")
        self.commit({"README.md": b"repo\n"})

    def commit(self, changes: dict):
        """changes: ścieżka -> treść; None oznacza usunięcie. Commit trafia od razu do origin."""
        git(self.work, "pull", "--quiet", "--rebase", "origin", "main") if self.has_main() else None
        for path, content in changes.items():
            target = self.work / path
            if content is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        git(self.work, "add", "-A")
        git(self.work, "commit", "--quiet", "-m", "zmiana")
        git(self.work, "push", "--quiet", "origin", "HEAD:main")

    def has_main(self) -> bool:
        return subprocess.run(["git", "rev-parse", "--verify", "-q", "main"], cwd=self.origin,
                              env=ENV, capture_output=True).returncode == 0

    def run_guard(self, branch="main", **extra_env):
        if not self.runner.exists():
            git(self.origin.parent, "clone", "--quiet", str(self.origin), str(self.runner))
        else:
            git(self.runner, "fetch", "--quiet", "origin")
            git(self.runner, "reset", "--quiet", "--hard", "origin/main")
        return subprocess.run([sys.executable, str(self.script)], cwd=self.runner, capture_output=True,
                              env={**ENV, "GUARD_BRANCH": branch, "PYTHONUTF8": "1", **extra_env},
                              text=True, encoding="utf-8")

    def head(self) -> str:
        return git(self.origin, "rev-parse", "main").decode().strip()

    def read(self, path: str) -> bytes | None:
        result = subprocess.run(["git", "cat-file", "blob", f"main:{path}"], cwd=self.origin, env=ENV,
                                capture_output=True)
        return result.stdout if result.returncode == 0 else None


@pytest.fixture
def repo(tmp_path):
    repo = Repo(tmp_path)
    repo.commit({A: PNG_A})
    repo.commit({B: PNG_B})
    return repo


def test_nothing_to_restore(repo):
    head = repo.head()
    result = repo.run_guard()
    assert result.returncode == 0, result.stderr
    assert repo.head() == head
    assert "na miejscu" in result.stdout


def test_restores_deleted_and_modified(repo):
    repo.commit({A: None, B: b"\x89PNG podmieniony"})
    result = repo.run_guard()
    assert result.returncode == 0, result.stderr
    assert repo.read(A) == PNG_A
    assert repo.read(B) == PNG_B
    assert "usunięty" in result.stdout and "zmieniony" in result.stdout


def test_restores_even_when_many_commits_were_missed(repo):
    repo.commit({A: None})
    repo.commit({"notatki.md": b"x"})
    repo.commit({B: None})
    repo.commit({"notatki.md": b"y"})
    assert repo.run_guard().returncode == 0
    assert repo.read(A) == PNG_A
    assert repo.read(B) == PNG_B
    assert repo.read("notatki.md") == b"y"


def test_restores_first_version_after_delete_and_readd(repo):
    repo.commit({A: None})
    repo.commit({A: b"\x89PNG inny obraz"})
    assert repo.run_guard().returncode == 0
    assert repo.read(A) == PNG_A


def test_restores_hidden_marker_and_path_with_polish_characters(repo):
    marker = "skins/.hidden/0123456789ab.json"
    odd = "skins/npc/żółty plik.png"
    repo.commit({marker: b"{}", odd: PNG_A})
    repo.commit({marker: None, odd: None})
    result = repo.run_guard()
    assert result.returncode == 0, result.stderr
    assert repo.read(marker) == b"{}"
    assert repo.read(odd) == PNG_A


def test_exceptions_are_not_restored(repo):
    repo.commit({A: None, B: None})
    assert repo.run_guard(WYJATKI=f"{A}\n").returncode == 0
    assert repo.read(A) is None
    assert repo.read(B) == PNG_B


def test_missing_branch_is_ignored(repo):
    result = repo.run_guard(branch="test-nie-ma-takiej")
    assert result.returncode == 0, result.stderr
    assert "nie istnieje" in result.stdout


def test_second_run_changes_nothing(repo):
    repo.commit({A: None})
    repo.run_guard()
    head = repo.head()
    repo.run_guard()
    assert repo.head() == head
