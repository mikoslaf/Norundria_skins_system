"""Klient GitHuba: przede wszystkim to, czego NIE wolno mu zrobić."""

import pytest
import requests

from norundria_skins.github_store import FileExists, ForbiddenOperation, GitHubError, GitHubStore


class Response:
    def __init__(self, status, data=None, headers=None):
        self.status_code = status
        self._data = data or {}
        self.headers = requests.structures.CaseInsensitiveDict(headers or {})

    def json(self):
        return self._data


class Session:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def request(self, method, url, **kwargs):
        self.requests.append((method, url, kwargs))
        return self.responses.pop(0)


def make_store(*responses, token="github_pat_tajny"):
    session = Session(*responses)
    return GitHubStore("a/b", "main", token, session=session, sleep=lambda _: None), session


@pytest.mark.parametrize("method,path,body", [
    ("DELETE", "/contents/skins/x.png", {"sha": "1", "branch": "main"}),
    ("DELETE", "/git/refs/heads/main", None),
    ("PUT", "/contents/skins/x.png", {"sha": "1", "branch": "main"}),
    ("PUT", "/contents/skins/x.png", {"branch": "inna"}),
    ("PUT", "/contents/README.md", {"branch": "main"}),
    ("PUT", "/contents/skins/../.github/x.yml", {"branch": "main"}),
    ("PATCH", "/git/refs/heads/main", {"sha": "1", "force": True}),
    ("PATCH", "/git/refs/heads/main", {"sha": "1"}),
    ("PATCH", "/git/refs/heads/inna", {"sha": "1", "force": False}),
    ("POST", "/git/trees", {"tree": []}),
    ("POST", "/git/trees", {"base_tree": "t", "tree": [{"path": "skins/a.png", "type": "blob", "sha": None}]}),
    ("POST", "/git/trees", {"base_tree": "t", "tree": [{"path": "README.md", "type": "blob", "sha": "1"}]}),
    ("POST", "/git/refs", {"ref": "refs/heads/x"}),
    ("PATCH", "", {"private": True}),
])
def test_forbidden_operations_never_reach_github(method, path, body):
    store, session = make_store()
    with pytest.raises(ForbiddenOperation):
        store._request(method, path, body=body)
    assert session.requests == []


def test_create_file_sends_no_sha():
    store, session = make_store(Response(201, {"commit": {"sha": "c1"}, "content": {"sha": "b1"}}))
    assert store.create_file("skins/npc/a.png", b"x", "m") == ("c1", "b1")
    method, url, kwargs = session.requests[0]
    assert method == "PUT" and url.endswith("/repos/a/b/contents/skins/npc/a.png")
    assert "sha" not in kwargs["json"] and kwargs["json"]["branch"] == "main"


def test_create_file_existing_path():
    store, _ = make_store(Response(422, {"message": "Invalid request.\n\n\"sha\" wasn't supplied."}))
    with pytest.raises(FileExists):
        store.create_file("skins/npc/a.png", b"x", "m")


def test_create_file_retries_conflict():
    store, session = make_store(Response(409), Response(201, {"commit": {"sha": "c"}, "content": {"sha": "b"}}))
    assert store.create_file("skins/npc/a.png", b"x", "m") == ("c", "b")
    assert len(session.requests) == 2


def test_tree_uses_etag_and_reports_expiry():
    tree = {"tree": [{"path": "skins/a.png", "sha": "1", "type": "blob", "size": 3},
                     {"path": "skins", "sha": "2", "type": "tree"}]}
    store, session = make_store(
        Response(200, tree, {"ETag": "W/1", "github-authentication-token-expiration": "2027-01-02 10:00:00 UTC"}),
        Response(304))
    first, changed = store.get_tree()
    second, changed_again = store.get_tree()
    assert changed and not changed_again and first == second and [e.path for e in first] == ["skins/a.png"]
    assert session.requests[1][2]["headers"]["If-None-Match"] == "W/1"
    assert store.token_expiration == "2027-01-02"


def test_empty_repository():
    store, _ = make_store(Response(404), Response(200, {"object": {"sha": "h"}}))
    assert store.get_tree() == ([], True)


@pytest.mark.parametrize("status,message,fragment", [
    (401, "Bad credentials", "nieprawidłowy"),
    (403, "API rate limit exceeded", "ogranicza"),
    (403, "Resource not accessible", "nie pozwala na zapis"),
])
def test_errors_are_readable_and_hide_token(status, message, fragment):
    store, _ = make_store(Response(status, {"message": message}))
    with pytest.raises(GitHubError, match=fragment) as error:
        store.create_file("skins/npc/a.png", b"x", "m")
    assert "tajny" not in str(error.value)
    assert store.can_write is (status != 401)  # odrzucony klucz blokuje program, brak uprawnień tylko tę operację


def test_commit_files_adds_only_new_paths():
    store, session = make_store(
        Response(201, {"sha": "blob1"}), Response(201, {"sha": "blob2"}),
        Response(200, {"object": {"sha": "a" * 40}}),
        Response(200, {"tree": {"sha": "base"}}),
        Response(200, {"tree": [{"path": "skins/stary.png", "sha": "x", "type": "blob"}]}),
        Response(201, {"sha": "newtree"}), Response(201, {"sha": "newcommit"}), Response(200, {}),
    )
    commit, added = store.commit_files({"skins/stary.png": b"1", "skins/nowy.png": b"2"}, "m")
    assert commit == "newcommit" and added == {"skins/nowy.png": "blob2"}
    assert session.requests[-3][2]["json"]["base_tree"] == "base"
    assert session.requests[-1][2]["json"] == {"sha": "newcommit", "force": False}
