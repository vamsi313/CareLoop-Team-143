from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.services.seed_service import DEMO_PASSWORD, seed_database

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"


@pytest.fixture(scope="module")
def client():
    with SessionLocal() as db:
        seed_database(db, reset=True)
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, username: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": DEMO_PASSWORD})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_rbac_student_cannot_read_staff_or_others(client: TestClient):
    s_tok = _login(client, "s001")
    assert client.get("/api/v1/students", headers=_auth(s_tok)).status_code == 403
    assert client.get("/api/v1/students/2/360", headers=_auth(s_tok)).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=_auth(s_tok)).status_code == 403

    home = client.get("/api/v1/student/me", headers=_auth(s_tok))
    assert home.status_code == 200
    body = home.json()
    assert "current_tier" not in body["profile"]
    assert "current_score" not in body["profile"]


def test_rbac_financial_aid_sees_only_finance_routed_cases(client: TestClient):
    fa_tok = _login(client, "mr.sharma")
    cases = client.get("/api/v1/cases", headers=_auth(fa_tok))
    assert cases.status_code == 200
    codes = {c["student_code"] for c in cases.json()}
    assert "S003" in codes  # Rahul Verma
    assert "S002" not in codes  # Meera Nair is not finance-routed


def test_rbac_counselling_notes_hidden_from_mentor_and_admin(client: TestClient):
    c_tok = _login(client, "dr.lakshmi")
    m_tok = _login(client, "prof.rao")
    a_tok = _login(client, "admin")

    # Counsellor adds a counselling-restricted note on Arjun (S001 = id 1)
    r_add = client.post(
        "/api/v1/students/1/notes",
        headers=_auth(c_tok),
        json={"category": "counselling", "note": "Private clinical counselling context", "is_counselling_restricted": True},
    )
    assert r_add.status_code == 200

    # Mentor cannot create a restricted note
    r_mentor_add = client.post(
        "/api/v1/students/1/notes",
        headers=_auth(m_tok),
        json={"category": "counselling", "note": "Should fail", "is_counselling_restricted": True},
    )
    assert r_mentor_add.status_code == 403

    # Counsellor sees the restricted note; Mentor and Admin do NOT
    c_360 = client.get("/api/v1/students/1/360", headers=_auth(c_tok)).json()
    m_360 = client.get("/api/v1/students/1/360", headers=_auth(m_tok)).json()
    a_360 = client.get("/api/v1/students/1/360", headers=_auth(a_tok)).json()

    assert any(n["note"] == "Private clinical counselling context" for n in c_360["staff_notes"])
    assert not any(n["note"] == "Private clinical counselling context" for n in m_360["staff_notes"])
    assert not any(n["note"] == "Private clinical counselling context" for n in a_360["staff_notes"])

    # Peer concerns never expose reporter identity in 360
    s2_360 = client.get("/api/v1/students/2/360", headers=_auth(c_tok)).json()
    for p in s2_360["peer_concerns"]:
        assert p["source"] == "A peer"
        assert "reporter_student_id" not in p

    # VIEW_STUDENT_360 audit entry was recorded
    audits = client.get("/api/v1/audit-logs?action=VIEW_STUDENT_360", headers=_auth(a_tok)).json()
    assert len(audits) >= 3


def test_csv_import_validation_and_live_w11_w12_transitions(client: TestClient):
    a_tok = _login(client, "admin")

    # Invalid CSV preview reports errors rather than silently discarding
    bad_csv = b"student_id,type,week_no,value,text_value,reporter_student_id\nUNKNOWN99,logins,11,5,,\nS001,attendance,11,150,,\n"
    prev = client.post(
        "/api/v1/imports/preview",
        headers=_auth(a_tok),
        files={"file": ("bad.csv", bad_csv, "text/csv")},
        data={"file_type": "signals"},
    )
    assert prev.status_code == 200
    assert prev.json()["error_count"] == 2
    assert prev.json()["valid_count"] == 0

    # Confirm real held-back signals_w11_w12_LIVE.csv
    live_bytes = (SEED_DIR / "signals_w11_w12_LIVE.csv").read_bytes()
    conf = client.post(
        "/api/v1/imports/confirm",
        headers=_auth(a_tok),
        files={"file": ("signals_w11_w12_LIVE.csv", live_bytes, "text/csv")},
        data={"file_type": "signals", "run_detection": "true"},
    )
    assert conf.status_code == 200
    data = conf.json()
    assert data["max_week"] == 12
    transitions = {t["student_code"]: (t["from_tier"], t["to_tier"]) for t in data["tier_changes"]}
    assert transitions.get("S002") == ("watch", "urgent")
    assert transitions.get("S003") == ("watch", "priority")
    assert transitions.get("S006") == ("green", "watch")


def test_student_checkin_crisis_friend_limits_and_parent_link(client: TestClient):
    s_tok = _login(client, "s007")
    c_tok = _login(client, "dr.lakshmi")

    # 1. Crisis phrase triggers helplines (no auto-reply) and urgent counsellor case
    chk = client.post(
        "/api/v1/student/checkin",
        headers=_auth(s_tok),
        json={"mood": 1, "chips": ["Studies"], "text": "Using the test crisis phrase for verification"},
    )
    assert chk.status_code == 200
    cs = chk.json()["crisis_support"]
    assert cs["show_helplines"] is True
    assert any(h["number"] == "14416" for h in cs["helplines"])

    # 2. Friend concern duplicate guard & weekly 3-report limit
    fc1 = client.post(
        "/api/v1/student/friend-concern",
        headers=_auth(s_tok),
        json={"target_student_id": 8, "reason_chip": "missing_classes", "note": "Missed 3 labs"},
    )
    assert fc1.status_code == 200
    # Duplicate same friend same week -> 409
    fc_dup = client.post(
        "/api/v1/student/friend-concern",
        headers=_auth(s_tok),
        json={"target_student_id": 8, "reason_chip": "stopped_talking"},
    )
    assert fc_dup.status_code == 409

    assert client.post("/api/v1/student/friend-concern", headers=_auth(s_tok), json={"target_student_id": 9, "reason_chip": "seems_very_low"}).status_code == 200
    assert client.post("/api/v1/student/friend-concern", headers=_auth(s_tok), json={"target_student_id": 10, "reason_chip": "seems_very_low"}).status_code == 200
    # 4th in same week -> 429
    fc4 = client.post(
        "/api/v1/student/friend-concern",
        headers=_auth(s_tok),
        json={"target_student_id": 11, "reason_chip": "seems_very_low"},
    )
    assert fc4.status_code == 429

    # 3. Parent single-use one-way link + honeypot check
    s1_360 = client.get("/api/v1/students/1/360", headers=_auth(c_tok)).json()
    tc_id = s1_360["trusted_contacts"][0]["id"]
    inv = client.post(
        "/api/v1/students/1/parent-invite",
        headers=_auth(c_tok),
        json={"trusted_contact_id": tc_id},
    )
    assert inv.status_code == 200
    token = inv.json()["token"]

    meta = client.get(f"/api/v1/parent/form/{token}")
    assert meta.status_code == 200
    assert "score" not in meta.json()
    assert "tier" not in meta.json()

    # Honeypot filled -> rejected
    bot_try = client.post(
        f"/api/v1/parent/form/{token}",
        json={"chips": ["mood_seems_low"], "frequency": "Often", "since_when": "2 weeks", "website_url": "http://spam.example"},
    )
    assert bot_try.status_code == 400

    # Valid submission succeeds once, second use returns 410
    ok_sub = client.post(
        f"/api/v1/parent/form/{token}",
        json={"chips": ["mood_seems_low"], "frequency": "Often", "since_when": "2 weeks", "website_url": ""},
    )
    assert ok_sub.status_code == 200
    second_sub = client.post(
        f"/api/v1/parent/form/{token}",
        json={"chips": ["mood_seems_low"], "frequency": "Often", "since_when": "2 weeks", "website_url": ""},
    )
    assert second_sub.status_code == 410


def test_case_intervention_followup_sla_and_eval_lab(client: TestClient):
    c_tok = _login(client, "dr.lakshmi")
    a_tok = _login(client, "admin")

    cases = client.get("/api/v1/cases", headers=_auth(c_tok)).json()
    open_case = next(c for c in cases if c["status"] == "NEW")
    cid = open_case["id"]

    assert client.post(f"/api/v1/cases/{cid}/acknowledge", headers=_auth(c_tok)).status_code == 200
    iv = client.post(
        f"/api/v1/cases/{cid}/interventions",
        headers=_auth(c_tok),
        json={"category": "Counselling referral", "action_plan": "Scheduled same-day supportive check-in", "next_followup_days": 7},
    )
    assert iv.status_code == 200
    assert iv.json()["first_contact_hours"] is not None
    fu_id = iv.json()["followup_id"]

    # Recording unable_to_contact NEVER closes the loop!
    fu_res = client.patch(
        f"/api/v1/followups/{fu_id}",
        headers=_auth(c_tok),
        json={"outcome": "unable_to_contact", "notes": "No reply yet; retry scheduled"},
    )
    assert fu_res.status_code == 200
    assert fu_res.json()["loop_closed"] is False

    # Shorten timers & check SLA escalation
    esc = client.post("/api/v1/demo/shorten-timers", headers=_auth(a_tok))
    assert esc.status_code == 200
    assert esc.json()["sla"]["escalations"] >= 1

    # Dashboards & Evaluation Lab
    admin_dash = client.get("/api/v1/dashboards/admin", headers=_auth(a_tok))
    assert admin_dash.status_code == 200
    assert admin_dash.json()["total_students"] == 120

    eval_lab = client.get("/api/v1/evaluation/backtest", headers=_auth(a_tok))
    assert eval_lab.status_code == 200
    assert "Synthetic data" in eval_lab.json()["banner"]
    assert eval_lab.json()["classic_ruleset"]["avg_lead_time_weeks"] > 0
