"""Unit tests for Pydantic schema validators."""

import pytest
from pydantic import ValidationError

from models.schemas import (
    CompanyProfile,
    QualityScores,
    RegenerateRequest,
    RunPipelineRequest,
    SubmitAnswersRequest,
)


# ─── SubmitAnswersRequest ─────────────────────────────────────────────────────

class TestSubmitAnswersRequest:
    def test_valid_answers_accepted(self):
        req = SubmitAnswersRequest(phase="initial", answers={"name": "Jane"})
        assert req.answers["name"] == "Jane"

    def test_answer_over_2000_chars_raises(self):
        with pytest.raises(ValidationError, match="2000"):
            SubmitAnswersRequest(phase="initial", answers={"bio": "x" * 2001})

    def test_answer_exactly_2000_chars_is_valid(self):
        req = SubmitAnswersRequest(phase="initial", answers={"bio": "x" * 2000})
        assert len(req.answers["bio"]) == 2000

    def test_multiple_answers_all_validated(self):
        with pytest.raises(ValidationError):
            SubmitAnswersRequest(
                phase="initial",
                answers={"ok": "fine", "bad": "y" * 2001},
            )

    def test_empty_answers_dict_accepted(self):
        req = SubmitAnswersRequest(phase="initial", answers={})
        assert req.answers == {}


# ─── CompanyProfile ───────────────────────────────────────────────────────────

class TestCompanyProfile:
    def test_confidence_above_one_clamped(self):
        assert CompanyProfile(confidence=1.5).confidence == 1.0

    def test_confidence_below_zero_clamped(self):
        assert CompanyProfile(confidence=-0.3).confidence == 0.0

    def test_confidence_at_zero_boundary(self):
        assert CompanyProfile(confidence=0.0).confidence == 0.0

    def test_confidence_at_one_boundary(self):
        assert CompanyProfile(confidence=1.0).confidence == 1.0

    def test_confidence_mid_range_unchanged(self):
        assert CompanyProfile(confidence=0.75).confidence == 0.75

    def test_default_empty_lists(self):
        p = CompanyProfile()
        assert p.products_services == []
        assert p.culture_signals == []
        assert p.role_signals == []
        assert p.rejection_reasons == []


# ─── QualityScores ────────────────────────────────────────────────────────────

class TestQualityScores:
    def _make(self, **overrides):
        defaults = dict(
            personalization_score=7.0,
            relevance_score=7.0,
            authenticity_score=7.0,
            overall_score=7.0,
        )
        return QualityScores(**{**defaults, **overrides})

    def test_scores_above_ten_clamped(self):
        q = self._make(personalization_score=15.0, overall_score=100.0)
        assert q.personalization_score == 10.0
        assert q.overall_score == 10.0

    def test_negative_scores_clamped_to_zero(self):
        q = self._make(relevance_score=-5.0, authenticity_score=-0.01)
        assert q.relevance_score == 0.0
        assert q.authenticity_score == 0.0

    def test_valid_scores_unchanged(self):
        q = self._make(personalization_score=8.5, overall_score=7.2)
        assert q.personalization_score == 8.5
        assert q.overall_score == 7.2

    def test_boundary_scores_unchanged(self):
        q = self._make(
            personalization_score=0.0,
            relevance_score=10.0,
            authenticity_score=5.0,
            overall_score=0.0,
        )
        assert q.personalization_score == 0.0
        assert q.relevance_score == 10.0

    def test_suggestions_stored_correctly(self):
        q = self._make(suggestions=["Add metrics", "Be specific"])
        assert q.suggestions == ["Add metrics", "Be specific"]

    def test_suggestions_max_five_enforced(self):
        with pytest.raises(ValidationError):
            self._make(suggestions=["s1", "s2", "s3", "s4", "s5", "s6"])

    def test_empty_suggestions_default(self):
        q = self._make()
        assert q.suggestions == []


# ─── RunPipelineRequest / RegenerateRequest ───────────────────────────────────

class TestRunPipelineRequest:
    def test_professional_tone_accepted(self):
        assert RunPipelineRequest(tone="professional").tone == "professional"

    def test_confident_tone_accepted(self):
        assert RunPipelineRequest(tone="confident").tone == "confident"

    def test_conversational_tone_accepted(self):
        assert RunPipelineRequest(tone="conversational").tone == "conversational"

    def test_invalid_tone_raises(self):
        with pytest.raises(ValidationError):
            RunPipelineRequest(tone="aggressive")

    def test_default_tone_is_professional(self):
        assert RunPipelineRequest().tone == "professional"

    def test_regenerate_same_validation(self):
        with pytest.raises(ValidationError):
            RegenerateRequest(tone="formal")
