"""Integration tests for the questionnaire router."""

import pytest

VALID = {
    "full_name": "Jane Doe",
    "company_name": "Acme Corp",
    "job_title": "Software Engineer",
    "years_experience": "5",
    "top_skills": "Python, FastAPI, AWS",
    "key_achievement": "Led migration to microservices cutting latency by 40%",
}

FOLLOWUP_RESPONSE = {
    "followup_questions": [
        {"key": "q1", "question": "What draws you to this role?", "context": "motivation"},
    ]
}


# ─── GET /questionnaire/{id} ──────────────────────────────────────────────────

class TestGetQuestionnaire:
    def test_returns_initial_phase(self, client, session_id):
        resp = client.get(f"/questionnaire/{session_id}")
        assert resp.status_code == 200
        assert resp.json()["phase"] == "initial"

    def test_returns_question_list(self, client, session_id):
        resp = client.get(f"/questionnaire/{session_id}")
        questions = resp.json()["questions"]
        assert isinstance(questions, list)
        assert len(questions) >= 5  # we have 9 initial questions

    def test_question_has_required_fields(self, client, session_id):
        resp = client.get(f"/questionnaire/{session_id}")
        q = resp.json()["questions"][0]
        assert "key" in q
        assert "label" in q

    def test_unknown_session_returns_404(self, client):
        resp = client.get("/questionnaire/nonexistent-id")
        assert resp.status_code == 404


# ─── POST initial ─────────────────────────────────────────────────────────────

class TestSubmitInitial:
    def test_valid_answers_returns_followup_phase(self, client, session_id, fake_claude):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": VALID},
        )
        assert resp.status_code == 200
        assert resp.json()["phase"] == "followup"

    def test_valid_answers_returns_followup_questions(self, client, session_id, fake_claude):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": VALID},
        )
        fqs = resp.json()["followup_questions"]
        assert len(fqs) >= 1
        assert "key" in fqs[0]
        assert "question" in fqs[0]

    def test_missing_company_name_returns_422(self, client, session_id):
        answers = {k: v for k, v in VALID.items() if k != "company_name"}
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": answers},
        )
        assert resp.status_code == 422

    def test_missing_job_title_returns_422(self, client, session_id):
        answers = {k: v for k, v in VALID.items() if k != "job_title"}
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": answers},
        )
        assert resp.status_code == 422

    def test_missing_key_achievement_returns_422(self, client, session_id):
        answers = {k: v for k, v in VALID.items() if k != "key_achievement"}
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": answers},
        )
        assert resp.status_code == 422

    def test_empty_required_field_returns_422(self, client, session_id):
        answers = {**VALID, "company_name": ""}
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": answers},
        )
        assert resp.status_code == 422

    def test_whitespace_only_required_field_returns_422(self, client, session_id):
        answers = {**VALID, "company_name": "   "}
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": answers},
        )
        assert resp.status_code == 422

    def test_negative_years_experience_returns_422(self, client, session_id):
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": {**VALID, "years_experience": "-1"}},
        )
        assert resp.status_code == 422

    def test_non_numeric_years_experience_returns_422(self, client, session_id):
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": {**VALID, "years_experience": "five"}},
        )
        assert resp.status_code == 422

    def test_zero_years_experience_is_valid(self, client, session_id, fake_claude):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": {**VALID, "years_experience": "0"}},
        )
        assert resp.status_code == 200

    def test_float_years_truncated_to_int(self, client, session_id, fake_claude, test_sm):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": {**VALID, "years_experience": "3.9"}},
        )
        assert resp.status_code == 200
        stored = test_sm.require(session_id).state.initial_answers["years_experience"]
        assert stored == "3"  # truncated to int

    def test_answer_over_2000_chars_returns_422(self, client, session_id):
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": {**VALID, "key_achievement": "x" * 2001}},
        )
        assert resp.status_code == 422

    def test_unknown_session_returns_404(self, client):
        resp = client.post(
            "/questionnaire/nonexistent-id/submit",
            json={"phase": "initial", "answers": VALID},
        )
        assert resp.status_code == 404

    def test_initial_answers_stored_in_session(self, client, session_id, fake_claude, test_sm):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": VALID},
        )
        stored = test_sm.require(session_id).state.initial_answers
        assert stored["company_name"] == "Acme Corp"
        assert stored["job_title"] == "Software Engineer"


# ─── POST followup ────────────────────────────────────────────────────────────

class TestSubmitFollowup:
    def test_followup_returns_ready_phase(self, client, session_id, fake_claude):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": VALID},
        )
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "followup", "answers": {"q1": "I love distributed systems"}},
        )
        assert resp.status_code == 200
        assert resp.json()["phase"] == "ready"

    def test_followup_sets_questionnaire_complete(self, client, session_id, fake_claude, test_sm):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": VALID},
        )
        client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "followup", "answers": {"q1": "My answer"}},
        )
        session = test_sm.require(session_id)
        assert session.state.questionnaire_complete is True

    def test_followup_stores_answers(self, client, session_id, fake_claude, test_sm):
        fake_claude.set_json(FOLLOWUP_RESPONSE)
        client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "initial", "answers": VALID},
        )
        client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "followup", "answers": {"q1": "Distributed systems passion"}},
        )
        stored = test_sm.require(session_id).state.followup_answers
        assert stored["q1"] == "Distributed systems passion"

    def test_unknown_phase_returns_400(self, client, session_id):
        resp = client.post(
            f"/questionnaire/{session_id}/submit",
            json={"phase": "unknown", "answers": {}},
        )
        assert resp.status_code == 400
