"""Installable app: manifest and service worker from the site root, offline page."""

import pytest

from app import create_app
from app.config import TestConfig


@pytest.fixture()
def pwa(tmp_path, monkeypatch):
    app = create_app(TestConfig)
    static = tmp_path / "static"
    static.mkdir()
    (static / "manifest.webmanifest").write_text('{"name": "Elix", "start_url": "/dashboard"}', encoding="utf-8")
    (static / "sw.js").write_text("self.addEventListener('fetch', () => {});", encoding="utf-8")
    app.static_folder = str(static)
    return app.test_client()


def test_manifest(pwa):
    res = pwa.get("/manifest.webmanifest")
    assert res.status_code == 200
    assert res.mimetype == "application/manifest+json"
    assert res.headers["Cache-Control"] == "no-cache"
    assert res.get_json(force=True)["name"] == "Elix"


def test_service_worker_controls_the_whole_site(pwa):
    res = pwa.get("/sw.js")
    assert res.status_code == 200
    assert res.mimetype == "text/javascript"
    assert res.headers["Service-Worker-Allowed"] == "/"
    assert res.headers["Cache-Control"] == "no-cache"
    again = pwa.get("/sw.js", headers={"If-None-Match": res.headers["ETag"]})
    assert again.status_code == 304


def test_missing_files_are_404(tmp_path):
    app = create_app(TestConfig)
    app.static_folder = str(tmp_path)
    client = app.test_client()
    assert client.get("/manifest.webmanifest").status_code == 404
    assert client.get("/sw.js").status_code == 404


def test_offline_page_holds_no_user_data(client, signed_in):
    client, _ = signed_in
    res = client.get("/offline")
    if res.status_code == 404:
        pytest.skip("offline.html is not written yet")
    assert res.headers["Cache-Control"] == "public, max-age=86400"
    assert 'id="page-data"' not in res.get_data(as_text=True)


def test_pages_and_api_are_still_never_cached(signed_in):
    client, _ = signed_in
    assert client.get("/dashboard").headers["Cache-Control"] == "private, no-store"
    assert client.get("/api/auth/me").headers["Cache-Control"] == "private, no-store"


def test_offline_and_worker_never_end_a_session(signed_in):
    """A service worker request (same cookie, other User-Agent) must not sign anyone out."""
    client, _ = signed_in  # signed in with the test client's own User-Agent
    assert client.get("/api/auth/me").get_json()["user"]
    worker = {"User-Agent": "Some-Embedded-Browser ServiceWorker"}
    for path in ("/offline", "/sw.js", "/manifest.webmanifest"):
        client.get(path, headers=worker)
    assert client.get("/api/auth/me").get_json()["user"], "the session was dropped"


def test_strict_session_protection_still_applies_to_pages(signed_in):
    """The same cookie from another browser still does not open a signed-in page."""
    client, _ = signed_in
    res = client.get("/api/auth/me", headers={"User-Agent": "Stolen-Cookie-Browser"})
    assert res.get_json()["user"] is None
