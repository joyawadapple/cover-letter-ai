"""Integration tests for POST /sessions and GET /."""

import re


class TestCreateSession:
    def test_returns_200(self, client):
        resp = client.post("/sessions")
        assert resp.status_code == 200

    def test_returns_session_id(self, client):
        data = client.post("/sessions").json()
        assert "session_id" in data

    def test_session_id_is_uuid(self, client):
        sid = client.post("/sessions").json()["session_id"]
        uuid_pattern = re.compile(
            r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
        )
        assert uuid_pattern.match(sid)

    def test_two_sessions_have_different_ids(self, client):
        id1 = client.post("/sessions").json()["session_id"]
        id2 = client.post("/sessions").json()["session_id"]
        assert id1 != id2

    def test_session_id_stored_in_manager(self, client, test_sm):
        sid = client.post("/sessions").json()["session_id"]
        assert test_sm.get(sid) is not None

    def test_root_endpoint_returns_app_info(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert "name" in data
        assert "version" in data

    def test_health_endpoint(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    def test_active_sessions_increments_when_running(self, client, test_sm, ready_session):
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "running"
        resp = client.get("/health")
        assert resp.json()["active_sessions"] == 1
