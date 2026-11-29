"""Pages come from the server with their data already in them."""

import json
import re

import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.seed import DEMO_EMAIL, run_seed
from markupsafe import escape

DEMO_PW = "render-test-password-1"


@pytest.fixture()
def demo(monkeypatch):
    """A client signed in as the seeded demo user (six weeks of entries)."""
    from app.services import accounts

    accounts._failures.clear()
    monkeypatch.setenv("DEMO_PASSWORD", DEMO_PW)
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        run_seed(db.session)
        db.session.commit()
    client = app.test_client()
    assert client.post("/api/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PW}).status_code == 200
    yield app, client
    with app.app_context():
        db.session.remove()
        db.drop_all()


def page_data(res) -> dict:
    html = res.get_data(as_text=True)
    match = re.search(r'<script type="application/json" id="page-data">(.*?)</script>', html, re.S)
    assert match, "page-data block missing"
    return json.loads(match.group(1))


# the contract agreed with Frontend: each value is the matching API answer
PAGES = {
    "/dashboard": {"dashboard", "summary", "next_exam", "insights"},
    "/mood": {"emotions", "moods", "calendar", "school_events"},
    "/journal": {"emotions", "privacy", "journal"},
    "/analysis": {"privacy", "summary_week", "summary_month"},
    "/stats": {"emotions", "overview", "distribution", "trend", "compare_weeks", "correlations", "insights"},
    "/mood-map": {"emotions", "moodmap"},
    "/activities": {"factors", "goals", "recommendations", "correlations"},
    "/settings": {"user", "privacy", "notification_settings", "notifications"},
    "/assistant": {"privacy", "conversations"},
}


@pytest.mark.parametrize("lang", ["bg", "en"])
def test_pages_carry_the_same_data_as_the_api(demo, lang):
    _, client = demo
    client.set_cookie("elix_lang", lang)
    for path, keys in PAGES.items():
        res = client.get(path)
        assert res.status_code == 200, path
        assert res.headers["Cache-Control"] == "private, no-store", path
        assert f'<html lang="{lang}"' in res.get_data(as_text=True), path
        data = page_data(res)
        assert set(data) == keys, path

    # spot checks: the page has exactly what the API returns
    data = page_data(client.get("/dashboard"))
    api = client.get("/api/dashboard").get_json()
    assert data["dashboard"]["week"] == api["week"]
    assert data["dashboard"]["display_name"] == api["display_name"]
    assert data["dashboard"]["motivation"] == api["motivation"]

    stats = page_data(client.get("/stats?period=month"))
    assert stats["overview"] == client.get("/api/stats/overview?period=month").get_json()
    assert stats["trend"] == client.get("/api/stats/trend?period=month").get_json()
    assert stats["correlations"] == client.get("/api/stats/correlations?period=month").get_json()
    assert stats["overview"]["top_triggers"][0]["key"] == "school"

    moodmap = page_data(client.get("/mood-map"))["moodmap"]  # a month by default
    assert moodmap["wheel"] and moodmap == client.get("/api/moodmap?period=month").get_json()
    assert page_data(client.get("/mood-map?period=week"))["moodmap"]["period"] == "week"

    me = client.get("/api/auth/me").get_json()["user"]
    assert page_data(client.get("/settings"))["user"] == me

    # saved suggestions only with AI consent
    client.patch("/api/privacy", json={"ai_consent": False})
    assert page_data(client.get("/activities"))["recommendations"] is None
    client.patch("/api/privacy", json={"ai_consent": True})
    assert page_data(client.get("/activities"))["recommendations"] is not None


def test_dashboard_html_is_filled_in(demo):
    _, client = demo
    client.set_cookie("elix_lang", "en")
    html = client.get("/dashboard").get_data(as_text=True)
    data = page_data(client.get("/dashboard"))
    # the motivational message of the day is in the page itself, not only in the JSON
    # (HTML-escaped there: some messages have an apostrophe)
    assert str(escape(data["dashboard"]["motivation"])) in html.split('id="page-data"')[0]


def test_journal_page_takes_filters_from_the_address(demo):
    _, client = demo
    first = page_data(client.get("/journal"))["journal"]
    found = page_data(client.get("/journal?q=контролно&from=2020-01-01&bogus=1"))["journal"]
    assert found == client.get("/api/journal?q=контролно&from=2020-01-01&limit=20").get_json()
    assert 0 < len(found["items"]) < len(first["items"])
    # the next page through the cursor, like the API
    later = page_data(client.get(f"/journal?cursor={first['next_cursor']}"))["journal"]
    assert later["items"][0]["id"] not in {i["id"] for i in first["items"]}
    # broken filters or cursors are dropped instead of failing the page
    assert page_data(client.get("/journal?from=not-a-date"))["journal"] == first
    assert page_data(client.get("/journal?cursor=00000000-0000-0000-0000-000000000000"))["journal"] == first

    moods = page_data(client.get("/mood?emotion=stress"))["moods"]
    assert moods == client.get("/api/moods?emotion=stress&limit=20").get_json()


def test_journal_entry_page(demo):
    _, client = demo
    entry_id = client.get("/api/journal?limit=1").get_json()["items"][0]["id"]
    data = page_data(client.get(f"/journal/{entry_id}"))
    assert data["entry"] == client.get(f"/api/journal/{entry_id}").get_json()
    assert client.get("/journal/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get("/journal/not-an-id").status_code == 404


def test_pages_never_call_the_model(demo):
    app, client = demo

    class Exploding:
        def chat_json(self, *a, **k):
            raise AssertionError("a page asked the model")

        chat_text = chat_json

    app.extensions["elix_ai_client"] = Exploding()
    client.patch("/api/privacy", json={"ai_consent": True})
    for path in PAGES:
        assert client.get(path).status_code == 200, path


def test_page_data_is_escaped_inside_the_script_block(demo):
    _, client = demo
    client.post("/api/journal", json={"body": "</script><script>alert(1)</script>"})
    html = client.get("/journal").get_data(as_text=True)
    block = html.split('id="page-data">', 1)[1].split("</script>", 1)[0]
    assert "<script>" not in block and "\\u003c" in block


def test_pages_are_private_to_their_user(demo, api_db):
    app, client = demo
    other = app.test_client()
    other.post("/api/auth/register", json={"email": "x@example.test", "display_name": "X", "password": "x-pass-1234"})
    entry_id = client.get("/api/journal?limit=1").get_json()["items"][0]["id"]
    assert other.get(f"/journal/{entry_id}").status_code == 404
    assert page_data(other.get("/journal"))["journal"]["items"] == []
    assert page_data(other.get("/dashboard"))["dashboard"]["recent_entries"] == []


# ------------------------------------------------------------- speed


def test_html_and_json_are_compressed(demo):
    _, client = demo
    for path in ("/dashboard", "/api/dashboard"):
        res = client.get(path, headers={"Accept-Encoding": "br, gzip"})
        assert res.headers.get("Content-Encoding") in ("br", "gzip"), path
        assert "Accept-Encoding" in res.headers.get("Vary", "")


def test_static_files_are_versioned_and_cached(demo):
    app, client = demo
    html = client.get("/dashboard").get_data(as_text=True)
    match = re.search(r'src="(/static/js/app\.js\?v=([0-9a-f]{12}))"', html)
    assert match, "app.js should be linked with a content hash"
    url = match.group(1)
    first = client.get(url)
    assert first.status_code == 200
    assert "immutable" in first.headers["Cache-Control"] and "max-age=31536000" in first.headers["Cache-Control"]
    etag = first.headers["ETag"]
    again = client.get(url, headers={"If-None-Match": etag})
    assert again.status_code == 304
    plain = client.get("/static/js/app.js")
    assert "must-revalidate" in plain.headers["Cache-Control"]


def test_error_pages_render_on_the_server(demo):
    _, client = demo
    res = client.get("/no-such-page")
    assert res.status_code == 404
    assert "text/html" in res.headers["Content-Type"]
    assert "Traceback" not in res.get_data(as_text=True)


def test_security_headers_are_unchanged(demo):
    _, client = demo
    res = client.get("/dashboard")
    assert res.headers["Content-Security-Policy"].startswith("default-src 'self'; script-src 'self';")
    assert res.headers["X-Frame-Options"] == "DENY"


def test_pages_show_stored_ai_results_without_the_model(demo):
    """Summary and suggestions: stored by the API route, then read by the page with no model call."""
    from tests.test_api_journal import FakeModel

    app, client = demo
    client.patch("/api/privacy", json={"ai_consent": True})
    client.post("/api/journal", json={"body": "Stressful maths test today."})

    before = page_data(client.get("/dashboard"))["summary"]
    assert before["needs_refresh"] is True and before["text"] is None

    fake = FakeModel()
    app.extensions["elix_ai_client"] = fake
    assert client.get("/api/ai/summary?period=week").get_json()["text"]
    assert client.get("/api/ai/recommendations").get_json()["items"]
    calls = fake.calls

    # the API answers again from the store while the data is unchanged
    client.get("/api/ai/summary?period=week")
    client.get("/api/ai/recommendations")
    assert fake.calls == calls

    class Exploding:
        def chat_json(self, *a, **k):
            raise AssertionError("a page asked the model")

        chat_text = chat_json

    app.extensions["elix_ai_client"] = Exploding()
    after = page_data(client.get("/dashboard"))["summary"]
    assert after["text"] and after["needs_refresh"] is False
    recs = page_data(client.get("/activities"))["recommendations"]
    assert recs["items"] and recs["needs_refresh"] is False

    # new data makes the stored summary stale, and the page says so
    app.extensions["elix_ai_client"] = fake
    client.post("/api/journal", json={"body": "A calmer evening."})
    app.extensions["elix_ai_client"] = Exploding()
    assert page_data(client.get("/dashboard"))["summary"]["needs_refresh"] is True

    # withdrawing consent hides them
    client.patch("/api/privacy", json={"ai_consent": False})
    assert page_data(client.get("/dashboard"))["summary"] is None
    assert page_data(client.get("/activities"))["recommendations"] is None
