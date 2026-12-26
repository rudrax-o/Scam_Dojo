"""Security regression tests for signed visitor tokens, owner checks, rate limits and text caps."""
import os
import sys
import time
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["SCAM_DOJO_HTML"] = str(Path(__file__).resolve().parent.parent / "Scam_Dojo.html")
from fastapi.testclient import TestClient
import app as srv
import game

client = TestClient(srv.app)
client.get("/api/health")


def _reset():
    srv.client = None
    srv.CALLS_BY_VISITOR.clear()
    srv.CALL_STATE.clear()
    srv.IP_REQUESTS.clear()
    srv.VISITOR_REQUESTS.clear()
    game.CALLS.clear()


def test_signed_cookie_blocks_visitor_id_spoofing():
    _reset()
    old = srv.MAX_CALLS_PER_DEVICE_PER_DAY
    srv.MAX_CALLS_PER_DEVICE_PER_DAY = 2
    try:
        for i in range(2):
            r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": f"spoof-{i}"})
            assert r.status_code == 200, r.text
        # Changing visitor_id must not reset the signed-cookie daily counter.
        r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "new-id"})
        assert r.status_code == 429, r.text
        token = client.cookies.get(srv.VISITOR_COOKIE)
        assert token and srv._verify_visitor(token)
        assert srv._verify_visitor(token + "tampered") is None
    finally:
        srv.MAX_CALLS_PER_DEVICE_PER_DAY = old


def test_call_state_requires_owner_token():
    _reset()
    r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "owner"})
    assert r.status_code == 200, r.text
    cid = r.json()["call_id"]
    # No cookie: rejected.
    stranger = TestClient(srv.app)
    assert stranger.get(f"/api/calls/{cid}").status_code == 401
    assert stranger.post(f"/api/calls/{cid}/turns", json={"text": "No"}).status_code == 401
    # Different signed visitor: cannot see or use the call.
    stranger.get("/api/health")
    assert stranger.get(f"/api/calls/{cid}").status_code == 404
    assert stranger.post(f"/api/calls/{cid}/turns", json={"text": "No"}).status_code == 404
    # Owner still works.
    assert client.get(f"/api/calls/{cid}").status_code == 200


def test_live_endpoints_require_visitor_token():
    _reset()
    fresh = TestClient(srv.app)
    assert fresh.post("/api/tts", json={"text": "Hello", "language": "en-IN"}).status_code == 401
    assert fresh.post("/api/stt", files={"audio": ("a.webm", b"x", "audio/webm")}).status_code == 401
    assert fresh.post("/api/events", json={"event": "replay"}).status_code == 401
    assert fresh.get("/api/usage-events").status_code == 404


def test_turn_text_size_cap():
    _reset()
    r = client.post("/api/calls", json={"scenario_id": "bank_kyc", "language": "en-IN", "difficulty": "easy", "visitor_id": "size"})
    cid = r.json()["call_id"]
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "a" * (srv.MAX_TEXT_CHARS + 1)})
    assert r.status_code == 413, r.text
    r = client.post(f"/api/calls/{cid}/turns", json={"text": "No, I will not share my OTP."})
    assert r.status_code == 200, r.text


def test_per_ip_rate_limit():
    _reset()
    old = srv.API_RATE_LIMIT_PER_MINUTE
    srv.API_RATE_LIMIT_PER_MINUTE = 2
    try:
        fresh = TestClient(srv.app)
        assert fresh.get("/api/scenarios?lang=en-IN").status_code == 200
        assert fresh.get("/api/scenarios?lang=en-IN").status_code == 200
        assert fresh.get("/api/scenarios?lang=en-IN").status_code == 429
    finally:
        srv.API_RATE_LIMIT_PER_MINUTE = old


def test_security_headers_https_and_permissions_policy():
    _reset()
    https = TestClient(srv.app, base_url="https://testserver")
    r = https.get("/")
    assert r.status_code == 200
    assert "strict-transport-security" in {k.lower() for k in r.headers}
    assert "permissions-policy" in {k.lower() for k in r.headers}
    http = TestClient(srv.app, base_url="http://testserver")
    r2 = http.get("/", headers={"X-Forwarded-Proto": "https"})
    assert "strict-transport-security" not in {k.lower() for k in r2.headers}
    assert "permissions-policy" in {k.lower() for k in r2.headers}
    csp = r.headers.get("content-security-policy", "")
    for directive in ("object-src 'none'", "frame-src 'none'", "worker-src 'self'", "manifest-src 'self'", "upgrade-insecure-requests"):
        assert directive in csp, (directive, csp)


def test_rate_maps_and_visitor_counters_are_pruned_and_capped():
    _reset()
    old_v = srv.MAX_VISITOR_COUNTERS
    old_r = srv.MAX_RATE_KEYS
    try:
        srv.IP_REQUESTS.clear(); srv.VISITOR_REQUESTS.clear(); srv.CALLS_BY_VISITOR.clear()
        srv.IP_REQUESTS["old-ip"] = [time.time() - 120]
        srv.VISITOR_REQUESTS["old-v"] = [time.time() - 120]
        srv.CALLS_BY_VISITOR["old-day"] = ["2000-01-01"]
        srv._prune_rate_maps()
        srv._prune_visitor_counters()
        assert "old-ip" not in srv.IP_REQUESTS and "old-v" not in srv.VISITOR_REQUESTS
        assert "old-day" not in srv.CALLS_BY_VISITOR
        srv.MAX_VISITOR_COUNTERS = 2
        srv.MAX_RATE_KEYS = 2
        today = srv._today()
        for i in range(3):
            srv.CALLS_BY_VISITOR[f"v{i}"] = [today]
            srv.IP_REQUESTS[f"ip{i}"] = [time.time()]
            srv.VISITOR_REQUESTS[f"vr{i}"] = [time.time()]
        srv._prune_visitor_counters()
        srv._prune_rate_maps()
        assert len(srv.CALLS_BY_VISITOR) <= 2
        assert len(srv.IP_REQUESTS) <= 2
        assert len(srv.VISITOR_REQUESTS) <= 2
    finally:
        srv.MAX_VISITOR_COUNTERS = old_v
        srv.MAX_RATE_KEYS = old_r


def test_visitor_secret_configuration_validation():
    assert len(srv.validate_visitor_secret(None, False)) >= 64
    for bad in (None, "", "short", "change-me", "a" * 32):
        try:
            srv.validate_visitor_secret(bad, True)
            raise AssertionError("production accepted insecure secret: " + repr(bad))
        except RuntimeError:
            pass
    good = "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"
    assert srv.validate_visitor_secret(good, True) == good


def test_production_import_rejects_missing_secret():
    env = os.environ.copy()
    env["SCAM_DOJO_ENV"] = "production"
    env.pop("VISITOR_TOKEN_SECRET", None)
    root = Path(__file__).resolve().parent
    r = subprocess.run([sys.executable, "-c", "import app"], cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert r.returncode != 0
    env["VISITOR_TOKEN_SECRET"] = "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"
    r2 = subprocess.run([sys.executable, "-c", "import app"], cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert r2.returncode == 0, r2.stderr.decode()[:300]


if __name__ == "__main__":
    for t in (test_signed_cookie_blocks_visitor_id_spoofing, test_call_state_requires_owner_token,
              test_live_endpoints_require_visitor_token, test_turn_text_size_cap, test_per_ip_rate_limit,
              test_security_headers_https_and_permissions_policy, test_rate_maps_and_visitor_counters_are_pruned_and_capped,
              test_visitor_secret_configuration_validation, test_production_import_rejects_missing_secret):
        t(); print("PASS", t.__name__)
    print("ALL SECURITY TESTS PASSED")
