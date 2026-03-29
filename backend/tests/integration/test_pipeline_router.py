"""
Integration tests for the pipeline router.

Pipeline background tasks are NOT awaited here — we test only the
HTTP API contract (status codes, error conditions, state transitions).
For full end-to-end flow, see tests/e2e/test_full_pipeline.py.
"""

import pytest
from models.schemas import CompanyProfile, QualityScores


# ─── POST /pipeline/{id}/run ──────────────────────────────────────────────────

class TestRunPipeline:
    def test_requires_questionnaire_complete(self, client, session_id):
        """Pipeline must be blocked when questionnaire hasn't been submitted."""
        resp = client.post(
            f"/pipeline/{session_id}/run", json={"tone": "professional"}
        )
        assert resp.status_code == 400
        assert "questionnaire" in resp.json()["detail"].lower()

    def test_returns_202_when_questionnaire_complete(self, client, ready_session):
        resp = client.post(
            f"/pipeline/{ready_session}/run", json={"tone": "professional"}
        )
        assert resp.status_code == 202

    def test_returns_session_id_in_body(self, client, ready_session):
        data = client.post(
            f"/pipeline/{ready_session}/run", json={"tone": "professional"}
        ).json()
        assert data["session_id"] == ready_session

    def test_invalid_tone_returns_422(self, client, ready_session):
        resp = client.post(
            f"/pipeline/{ready_session}/run", json={"tone": "aggressive"}
        )
        assert resp.status_code == 422

    def test_unknown_session_returns_404(self, client):
        resp = client.post("/pipeline/nonexistent/run", json={"tone": "professional"})
        assert resp.status_code == 404

    def test_duplicate_run_returns_409(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "running"
        resp = client.post(
            f"/pipeline/{ready_session}/run", json={"tone": "professional"}
        )
        assert resp.status_code == 409

    def test_default_tone_accepted_without_body(self, client, ready_session):
        resp = client.post(f"/pipeline/{ready_session}/run", json={})
        assert resp.status_code == 202

    def test_run_resets_cover_letter(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.cover_letter = "old letter"
        client.post(f"/pipeline/{ready_session}/run", json={"tone": "professional"})
        assert session.state.cover_letter == ""


# ─── GET /pipeline/{id}/result ───────────────────────────────────────────────

class TestGetResult:
    def test_unknown_session_returns_404(self, client):
        resp = client.get("/pipeline/nonexistent/result")
        assert resp.status_code == 404

    def test_idle_session_returns_202(self, client, ready_session):
        """Pipeline hasn't started yet — should signal 'not ready'."""
        resp = client.get(f"/pipeline/{ready_session}/result")
        assert resp.status_code == 202

    def test_running_pipeline_returns_202(self, client, ready_session, test_sm):
        test_sm.require(ready_session).state.pipeline_status = "running"
        resp = client.get(f"/pipeline/{ready_session}/result")
        assert resp.status_code == 202

    def test_complete_pipeline_returns_200(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "complete"
        session.state.cover_letter = "Dear Hiring Manager,\n\nI am excited..."
        session.state.quality_scores = {
            "personalization_score": 8.0, "relevance_score": 7.0,
            "authenticity_score": 9.0, "overall_score": 8.0,
        }
        session.state.company_profile = {}

        resp = client.get(f"/pipeline/{ready_session}/result")
        assert resp.status_code == 200

    def test_result_contains_cover_letter(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "complete"
        session.state.cover_letter = "My cover letter content"
        session.state.quality_scores = {
            "personalization_score": 8.0, "relevance_score": 8.0,
            "authenticity_score": 8.0, "overall_score": 8.0,
        }
        session.state.company_profile = {}

        data = client.get(f"/pipeline/{ready_session}/result").json()
        assert data["cover_letter"] == "My cover letter content"

    def test_result_contains_quality_scores(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "complete"
        session.state.cover_letter = "letter"
        session.state.quality_scores = {
            "personalization_score": 9.0, "relevance_score": 7.5,
            "authenticity_score": 8.0, "overall_score": 8.2,
        }
        session.state.company_profile = {}

        data = client.get(f"/pipeline/{ready_session}/result").json()
        assert data["quality"]["overall_score"] == 8.2

    def test_result_with_no_quality_returns_null(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "complete"
        session.state.cover_letter = "letter"
        session.state.quality_scores = {}  # no evaluation
        session.state.company_profile = {}

        data = client.get(f"/pipeline/{ready_session}/result").json()
        assert data["quality"] is None

    def test_error_status_also_returns_200_result(self, client, ready_session, test_sm):
        """Even a failed pipeline should return whatever was generated."""
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "error"
        session.state.cover_letter = ""
        session.state.quality_scores = {}
        session.state.company_profile = {}

        resp = client.get(f"/pipeline/{ready_session}/result")
        assert resp.status_code == 200


# ─── POST /pipeline/{id}/regenerate ──────────────────────────────────────────

class TestRegenerate:
    def test_no_prior_research_returns_400(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        # No research_results and no company_profile
        session.state.research_results = []
        session.state.company_profile = {}

        resp = client.post(
            f"/pipeline/{ready_session}/regenerate", json={"tone": "confident"}
        )
        assert resp.status_code == 400

    def test_with_prior_profile_returns_202(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.company_profile = {"company_description": "Tech company"}

        resp = client.post(
            f"/pipeline/{ready_session}/regenerate", json={"tone": "confident"}
        )
        assert resp.status_code == 202

    def test_duplicate_regenerate_returns_409(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.pipeline_status = "running"
        session.state.company_profile = {"company_description": "Tech"}

        resp = client.post(
            f"/pipeline/{ready_session}/regenerate", json={"tone": "confident"}
        )
        assert resp.status_code == 409

    def test_unknown_session_returns_404(self, client):
        resp = client.post("/pipeline/nonexistent/regenerate", json={"tone": "confident"})
        assert resp.status_code == 404

    def test_regenerate_resets_letter_and_quality(self, client, ready_session, test_sm):
        session = test_sm.require(ready_session)
        session.state.cover_letter = "old letter"
        session.state.quality_scores = {"overall_score": 7.0}
        session.state.company_profile = {"company_description": "Tech"}

        client.post(f"/pipeline/{ready_session}/regenerate", json={"tone": "confident"})
        assert session.state.cover_letter == ""
        assert session.state.quality_scores == {}
