"""Public guest version (app/public.py): visitors are separated, limited, and the AI key stays server-side."""
import httpx
import pytest
from fastapi.testclient import TestClient

from app.public import CloudLLM, Config, Limiter
from app.server import create_app
from kp_llm import LLMClient, LLMError

PERSON = {"name": "Asha", "birth_date": "1990-05-01", "birth_time": "10:30", "lat": 13.08, "lon": 80.27,
          "tz": "Asia/Kolkata"}


def cfg(tmp_path, **env):
    return Config({"KP_PUBLIC_HOST": "kp.example.com", "KP_GUEST_DIR": str(tmp_path), "KP_LLM_KEY": "secret", **env})


def visitor(app, ip):
    return TestClient(app, base_url="https://kp.example.com", headers={"x-forwarded-for": ip})


def test_visitors_cannot_see_each_other(tmp_path):
    app = create_app(public=cfg(tmp_path))
    a, b = visitor(app, "1.1.1.1"), visitor(app, "2.2.2.2")
    cid = a.post("/api/clients", json=PERSON).json()["id"]
    assert a.get(f"/api/clients/{cid}").json()["name"] == "Asha"
    assert "Asha" not in b.get("/api/clients").text
    assert b.get(f"/api/clients/{cid}").status_code == 404
    cookie = b.cookies.jar._cookies["kp.example.com"]["/"]["kp_guest"]
    assert cookie.secure and "HttpOnly" in cookie._rest
    again = a.get("/", headers={"cookie": ""})
    assert "samesite=lax" in again.headers["set-cookie"].lower()
    sid = a.cookies["kp_guest"]
    assert sid in a.get("/api/clients").headers["set-cookie"]          # same visitor, expiry pushed forward


def test_background_job_reads_the_visitors_own_data(tmp_path):
    a = visitor(create_app(public=cfg(tmp_path)), "1.1.1.1")
    cid = a.post("/api/clients", json=PERSON).json()["id"]
    r = a.post(f"/api/clients/{cid}/yearly", json={"mode": "print"}).json()
    for _ in range(300):
        job = a.get(f"/api/jobs/{r['job']}").json()
        if job["status"] != "running":
            break
    assert job["status"] == "done", job
    assert a.get(job["result"]["url"]).status_code == 200


def test_other_hosts_and_key_stay_out(tmp_path):
    app = create_app(public=cfg(tmp_path))
    a = visitor(app, "1.1.1.1")
    assert a.get("/api/settings", headers={"host": "evil.example"}).status_code == 403
    st = a.get("/api/llm/status")
    assert st.json()["state"] == "ready" and "secret" not in st.text and "secret" not in a.get("/api/about").text
    with pytest.raises(ValueError):             # without a key the address must still be this computer
        LLMClient("https://api.groq.com/openai/v1")


def test_question_limit(tmp_path):
    a = visitor(create_app(public=cfg(tmp_path, KP_AI_PER_IP="0")), "1.1.1.1")
    cid = a.post("/api/clients", json=PERSON).json()["id"]
    assert a.post(f"/api/clients/{cid}/ask", json={"question": "marriage?"}).status_code == 429


def test_cloud_client_sends_key_spends_budget_and_hides_provider_errors(tmp_path):
    seen = []

    def reply(req):
        seen.append(req.headers.get("authorization"))
        return httpx.Response(429, text="org_123 is over quota")
    llm = CloudLLM(cfg(tmp_path, KP_AI_TOTAL="1"), Limiter())
    llm._transport = httpx.MockTransport(reply)
    with pytest.raises(LLMError) as e:
        llm.chat([{"role": "user", "content": "hi"}])
    assert seen == ["Bearer secret"] and "org_123" not in str(e.value)
    with pytest.raises(LLMError, match="used up"):
        llm.chat([{"role": "user", "content": "hi"}])
    assert len(seen) == 1


def test_old_sessions_are_deleted(tmp_path):
    import os
    application = create_app(public=cfg(tmp_path, KP_GUEST_HOURS="0.000001"))
    a = visitor(application, "1.1.1.1")
    a.get("/api/clients")
    (old,) = tmp_path.iterdir()
    os.utime(old, (0, 0))
    import app.public as pub  # noqa: F401  (sweep is throttled to once a minute)
    real = pub.time.time
    pub.time.time = lambda: real() + 120
    try:
        visitor(application, "2.2.2.2").get("/api/clients")
    finally:
        pub.time.time = real
    assert not old.exists()
