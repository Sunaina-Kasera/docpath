import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    db_file = tmp_path / "test_docpath.db"
    test_app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "AI_MODE": "mock",
            "SECRET_KEY": "test-secret",
        }
    )
    with test_app.test_client() as test_client:
        yield test_client


def register_and_login(client, name="Test User", email="test@example.com", password="password123"):
    return client.post(
        "/register",
        data={"name": name, "email": email, "password": password},
        follow_redirects=True,
    )


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "docpath"


def test_home_has_clean_header_dropdown_and_footer_disclaimer(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "DocPath" in html
    assert "scheme-dropdown" in html
    assert "Doctor Guide" in html
    assert "Nearby Hospitals" in html
    assert "Log in" in html
    assert "Popular Health Schemes" not in html
    assert "footer-disclaimer" in html


def test_search_and_scheme_require_login(client):
    res_search = client.get("/search?q=cghs")
    assert res_search.status_code == 302
    assert "/login" in res_search.headers["Location"]

    res_scheme = client.get("/scheme/ayushman-bharat")
    assert res_scheme.status_code == 302
    assert "/login" in res_scheme.headers["Location"]


def test_register_redirects_to_requested_scheme_with_popup(client):
    res = client.post(
        "/register",
        data={
            "name": "Sunaina",
            "email": "sunaina@example.com",
            "password": "password123",
            "next": "/scheme/ayushman-bharat",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "Ayushman Bharat (PM-JAY)" in html
    assert "What is covered" in html
    assert "https://beneficiary.nha.gov.in/" in html
    assert "Open Official PM-JAY Portal" in html
    assert "disclaimer-modal" in html


def test_login_and_search_single_match(client):
    register_and_login(client)
    client.get("/logout")

    login_res = client.post(
        "/login",
        data={"email": "test@example.com", "password": "password123"},
        follow_redirects=True,
    )
    assert login_res.status_code == 200
    assert "Test User" in login_res.get_data(as_text=True)

    res = client.get("/search?q=cghs", follow_redirects=True)
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "CGHS (Central Government Health Scheme)" in html
    assert "Who is eligible" in html


def test_search_multiple_matches_shows_results_page(client):
    register_and_login(client)
    res = client.get("/search?q=ayushman")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'Search results for "ayushman"' in html
    assert "Ayushman Bharat (PM-JAY)" in html


def test_analyze_post_opens_dedicated_result_page(client):
    register_and_login(client)
    res = client.post(
        "/analyze",
        data={
            "scheme_name": "Ayushman Bharat",
            "policy_text": "Ayushman Bharat covers hospitalization up to 5 lakh.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "Custom Policy Breakdown" in html
    assert "Original text you pasted" in html
    assert "disclaimer-modal" in html


def test_doctor_guide_and_hospitals_pages(client):
    register_and_login(client)

    doc_res = client.post("/doctor-guide", data={"symptoms": "skin rash and itching"})
    assert doc_res.status_code == 200
    assert "Dermatologist" in doc_res.get_data(as_text=True)

    hinglish_headache = client.post("/doctor-guide", data={"symptoms": "sirr dard"})
    assert hinglish_headache.status_code == 200
    assert "Neurologist" in hinglish_headache.get_data(as_text=True)

    hinglish_cold = client.post("/doctor-guide", data={"symptoms": "najla aur khansi"})
    assert hinglish_cold.status_code == 200
    assert "General Physician" in hinglish_cold.get_data(as_text=True)

    hinglish_ear = client.post("/doctor-guide", data={"symptoms": "kaan mai dard"})
    assert hinglish_ear.status_code == 200
    assert "ENT Specialist" in hinglish_ear.get_data(as_text=True)

    hosp_res = client.get("/hospitals?city=jaipur&specialist=Neurologist")
    assert hosp_res.status_code == 200
    html = hosp_res.get_data(as_text=True)
    assert "Jaipur" in html
    assert "Neurologist" in html


def test_api_schemes_list_and_filter(client):
    all_res = client.get("/api/schemes")
    assert all_res.status_code == 200
    assert len(all_res.get_json()["items"]) >= 8

    filtered_res = client.get("/api/schemes?q=maternity")
    assert filtered_res.status_code == 200
    items = filtered_res.get_json()["items"]
    assert len(items) >= 1
    assert items[0]["slug"] == "maternity-schemes"


def test_explain_policy_api_cghs(client):
    res = client.post(
        "/api/explain-policy",
        json={"policy_text": "CGHS beneficiaries get OPD and wellness centre medicines."},
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["scheme_name"] == "CGHS"
    assert data["mode"] == "mock"
    assert data["id"] >= 1


def test_explain_policy_api_empty_input(client):
    res = client.post("/api/explain-policy", json={"policy_text": "   "})
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_delete_history_entry(client):
    register_and_login(client)
    post_res = client.post(
        "/analyze",
        data={
            "scheme_name": "Temp Policy",
            "policy_text": "Family health plan with daycare and room rent cap.",
        },
        follow_redirects=False,
    )
    assert post_res.status_code == 302
    query_id = int(post_res.headers["Location"].rstrip("/").split("/")[-1])

    delete_res = client.post(f"/history/{query_id}/delete", follow_redirects=True)
    assert delete_res.status_code == 200

    history_res = client.get("/api/history")
    assert history_res.get_json()["items"] == []
