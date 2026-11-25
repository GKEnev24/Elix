import pytest

from app.blueprints.pages import safe_next


@pytest.mark.parametrize(
    "target, expected",
    [
        ("/journal?q=a", "/journal?q=a"),
        (None, "/"),
        ("", "/"),
        ("https://example.com", "/"),
        ("//example.com", "/"),
        ("/\\example.com", "/"),
    ],
)
def test_safe_next(target, expected):
    assert safe_next(target) == expected


def test_language_switch_sets_cookie_and_goes_back(client):
    res = client.get("/lang/en?next=/journal")
    assert res.status_code == 302
    assert res.headers["Location"] == "/journal"
    assert "elix_lang=en" in res.headers["Set-Cookie"]


def test_language_switch_refuses_outside_targets(client):
    res = client.get("/lang/bg?next=https://example.com")
    assert res.headers["Location"] == "/"
    assert client.get("/lang/de").status_code == 404


@pytest.mark.parametrize("path", ["/dashboard", "/journal", "/settings", "/mood-map"])
def test_private_pages_send_visitors_to_login(client, path):
    res = client.get(path)
    assert res.status_code == 302
    assert res.headers["Location"].startswith("/login?next=")


def test_private_api_answers_401_json(client, app):
    from flask_login import login_required

    @app.get("/api/_private")
    @login_required
    def private():
        return {}

    res = client.get("/api/_private")
    assert res.status_code == 401
    assert res.get_json()["error"] == "login_required"


SIGNED_IN_PAGES = [
    "/dashboard", "/mood", "/analysis", "/mood-map", "/assistant", "/journal",
    "/stats", "/activities", "/settings",
]


@pytest.mark.parametrize("lang", ["bg", "en"])
def test_every_page_renders(signed_in, lang):
    client, _ = signed_in
    client.set_cookie("elix_lang", lang)
    entry = client.post("/api/journal", json={"body": "A page test entry"}).get_json()
    assert client.get("/journal/00000000-0000-0000-0000-000000000001").status_code == 404
    for path in [*SIGNED_IN_PAGES, f"/journal/{entry['id']}"]:
        res = client.get(path)
        assert res.status_code == 200, path
        assert "<html" in res.get_data(as_text=True).lower()
    client.post("/api/auth/logout")
    for path in ["/", "/register", "/login", "/forgot-password", "/reset-password/some-token"]:
        assert client.get(path).status_code == 200, path


def test_csp_header(client):
    res = client.get("/api/health")
    assert "script-src 'self'" in res.headers["Content-Security-Policy"]


@pytest.mark.parametrize("lang", ["bg", "en"])
def test_help_page_is_open_to_everyone(client, api_db, lang):
    client.set_cookie("elix_lang", lang)
    res = client.get("/help")
    assert res.status_code == 200
    assert f'<html lang="{lang}"' in res.get_data(as_text=True)
    assert res.headers["Cache-Control"] == "private, no-store"
