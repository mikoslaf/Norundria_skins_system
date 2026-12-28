"""Testy strażnika: skrypt z pliku workflow uruchamiany na prawdziwym, lokalnym repozytorium git."""

import json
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


def png(width: int, height: int, padding: int = 0) -> bytes:
    """Początek pliku PNG z nagłówkiem IHDR (strażnik czyta tylko pierwsze 24 bajty)."""
    ihdr = width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x06\x00\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR" + ihdr + b"\x00" * (4 + padding)


def run_after_push(repo: Repo, before: str):
    event = repo.origin.parent / "event.json"
    event.write_text(json.dumps({"before": before}), encoding="utf-8")
    return repo.run_guard(GITHUB_EVENT_NAME="push", GITHUB_EVENT_PATH=str(event))


def test_clean_run_reports_nothing(repo):
    before = repo.head()
    repo.commit({"skins/npc/c--cccccccccccc.png": png(64, 64)})
    result = run_after_push(repo, before)
    assert result.returncode == 0, result.stderr
    assert "::warning::" not in result.stdout


def test_files_not_added_by_the_program_are_reported(repo):
    before = repo.head()
    repo.commit({
        "skins/npc/zla nazwa.png": png(64, 64),
        "skins/npc/c--cccccccccccc.png": b"to nie png",
        "skins/npc/d--dddddddddddd.png": png(4096, 4096),
        "skins/npc/e--eeeeeeeeeeee.png": png(64, 64, padding=2_000_000),
        "skins/npc/f--ffffffffffff.png": png(1024, 1024),
    })
    result = run_after_push(repo, before)
    assert result.returncode == 0, result.stderr
    assert "Nietypowe pliki w skins/" in result.stdout
    assert "`skins/npc/zla nazwa.png`: nazwa" in result.stdout
    assert "`skins/npc/c--cccccccccccc.png`: to nie jest PNG" in result.stdout
    assert "`skins/npc/d--dddddddddddd.png`: wymiary 4096×4096" in result.stdout
    assert "`skins/npc/e--eeeeeeeeeeee.png`: za duży plik" in result.stdout
    assert "f--ffffffffffff" not in result.stdout  # zwykły skin HD
    assert repo.read("skins/npc/c--cccccccccccc.png") == b"to nie png"  # ostrzega, niczego nie usuwa


def test_armour_builds_have_their_own_names(repo):
    before = repo.head()
    build = "skins/.pancerze/0123456789ab-1.json"
    repo.commit({build: b"{}", "skins/.pancerze/0123456789ab-12.json": b"{}"})
    assert "Nietypowe" not in run_after_push(repo, before).stdout
    before = repo.head()
    repo.commit({build: None, "skins/.pancerze/0123456789ab-0.json": b"{}", "skins/.pancerze/moj zestaw.json": b"{}"})
    result = run_after_push(repo, before)
    assert "`skins/.pancerze/0123456789ab-0.json`: nazwa" in result.stdout
    assert "`skins/.pancerze/moj zestaw.json`: nazwa" in result.stdout
    assert repo.read(build) == b"{}"  # zestawów też nie da się skasować


def test_file_added_and_removed_between_checks_is_still_reported(repo):
    before = repo.head()
    repo.commit({"skins/npc/c--cccccccccccc.png": b"to nie png"})
    repo.commit({"skins/npc/c--cccccccccccc.png": None})
    result = run_after_push(repo, before)
    assert "`skins/npc/c--cccccccccccc.png`: to nie jest PNG" in result.stdout
    assert repo.read("skins/npc/c--cccccccccccc.png") == b"to nie png"  # i tak wraca: tylko dodawanie


def test_changes_outside_skins_are_reported_but_not_workflows(repo):
    before = repo.head()
    repo.commit({"README.md": b"inny opis\n", ".github/FUNDING.yml": b"custom: x",
                 ".github/workflows/inny.yml": b"x"})
    result = run_after_push(repo, before)
    assert "Zmiany poza skins/" in result.stdout
    assert "`README.md`: zmieniony" in result.stdout and "`.github/FUNDING.yml`: dodany" in result.stdout
    assert "inny.yml" not in result.stdout  # tych kluczem bez uprawnienia Workflows nie da się zmienić
    assert repo.read("README.md") == b"inny opis\n"


def test_new_branch_push_has_nothing_to_compare(repo):
    repo.commit({"skins/npc/c--cccccccccccc.png": b"to nie png"})
    result = run_after_push(repo, "0" * 40)
    assert result.returncode == 0, result.stderr
    assert "Nietypowe" not in result.stdout


def test_merge_tags_and_foreign_branches_are_reported(repo):
    git(repo.work, "checkout", "-q", "-b", "bok", "HEAD~1")
    (repo.work / "notatki.md").write_bytes(b"z boku")
    git(repo.work, "add", "-A")
    git(repo.work, "commit", "--quiet", "-m", "bok")
    git(repo.work, "checkout", "-q", "main")
    git(repo.work, "merge", "--quiet", "--no-ff", "-m", "merge", "bok")
    git(repo.work, "tag", "v1")
    git(repo.work, "push", "--quiet", "origin", "HEAD:main", "v1", "bok:refs/heads/obca", "bok:refs/heads/test-x")
    result = repo.run_guard()
    assert result.returncode == 0, result.stderr
    assert "Merge w historii main" in result.stdout
    assert "Tagi w repozytorium" in result.stdout and "`v1`" in result.stdout
    assert "Obce gałęzie" in result.stdout and "`obca`" in result.stdout and "test-x" not in result.stdout


def test_state_is_not_checked_on_test_branches(repo):
    git(repo.work, "tag", "v1")
    git(repo.work, "push", "--quiet", "origin", "v1", "HEAD:refs/heads/test-x")
    result = repo.run_guard(branch="test-x")
    assert result.returncode == 0, result.stderr
    assert "::warning::" not in result.stdout


def test_nudge_after_silent_deletion_restores_without_false_alarms(repo):
    """Push z „[skip ci]” strażnika nie uruchamia. Pusty commit programu (integrity.nudge_guard) już tak,
    a sam w sobie niczego nie zgłasza."""
    before = repo.head()
    repo.commit({A: None})  # strażnik nie ruszył
    git(repo.work, "commit", "--quiet", "--allow-empty", "-m", "Sprawdzenie strażnika: program zauważył brakujące skiny")
    git(repo.work, "push", "--quiet", "origin", "HEAD:main")
    result = run_after_push(repo, before)
    assert result.returncode == 0, result.stderr
    assert repo.read(A) == PNG_A and "usunięty" in result.stdout
    assert "Nietypowe pliki" not in result.stdout and "Zmiany poza skins" not in result.stdout

