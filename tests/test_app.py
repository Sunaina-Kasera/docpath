from app import app


def test_health():
    client = app.test_client()
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "docpath"
    assert data["ai_mode"] == "mock"


def test_home_loads_with_disclaimer():
    client = app.test_client()
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "DocPath" in html
    assert "not a substitute for professional medical advice" in html


def test_explain_policy_api():
    client = app.test_client()
    res = client.post(
        "/api/explain-policy",
        json={"policy_text": "Ayushman Bharat covers hospitalization up to 5 lakh."},
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["mode"] == "mock"
    assert len(data["covered"]) > 0
    assert len(data["excluded"]) > 0
    assert len(data["claim_steps"]) > 0


def test_explain_policy_empty_input():
    client = app.test_client()
    res = client.post("/api/explain-policy", json={"policy_text": "   "})
    assert res.status_code == 400
    assert "error" in res.get_json()
