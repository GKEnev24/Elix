"""The personal safety plan: saved per user, private, exported and deleted with the rest."""

from tests.conftest import PASSWORD


def test_an_empty_plan_then_saving_parts(signed_in):
    client, _ = signed_in
    empty = client.get("/api/safety-plan").get_json()
    assert empty["coping"] == [] and empty["contacts"] == [] and empty["updated_at"] is None

    res = client.put("/api/safety-plan", json={"coping": ["Breathe for 1 minute", "  A walk  "]})
    assert res.status_code == 200 and res.get_json()["coping"] == ["Breathe for 1 minute", "A walk"]
    res = client.put("/api/safety-plan", json={"contacts": [{"name": "Mum", "phone": "+359 888 123"}]})
    data = res.get_json()
    assert data["contacts"] == [{"name": "Mum", "phone": "+359 888 123"}]
    assert data["coping"] == ["Breathe for 1 minute", "A walk"]  # parts not sent stay


def test_bad_input_is_refused(signed_in):
    client, _ = signed_in
    assert client.put("/api/safety-plan", json={"coping": ["x" * 121]}).status_code == 400
    assert client.put("/api/safety-plan", json={"coping": ["a"] * 11}).status_code == 400
    assert client.put("/api/safety-plan", json={"contacts": [{"name": "Mum", "phone": "call me"}]}).status_code == 400
    assert client.put("/api/safety-plan", json={"other": []}).status_code == 400


def test_nobody_else_sees_it(signed_in, other_client):
    client, _ = signed_in
    client.put("/api/safety-plan", json={"reasons": ["My-private-reason"]})
    assert other_client.get("/api/safety-plan").get_json()["reasons"] == []
    assert "My-private-reason" not in other_client.get("/safety-plan").get_data(as_text=True)


def test_page_export_and_wipe(signed_in):
    client, _ = signed_in
    client.put("/api/safety-plan", json={"warning_signs": ["Sleepless nights"]})
    assert "Sleepless nights" in client.get("/safety-plan").get_data(as_text=True)
    exported = client.get("/api/privacy/export").get_json()
    assert exported["safety_plan"][0]["warning_signs"] == ["Sleepless nights"]
    assert client.delete("/api/privacy/data", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/safety-plan").get_json()["warning_signs"] == []


def test_a_visitor_gets_nothing(client):
    assert client.get("/api/safety-plan").status_code == 401
