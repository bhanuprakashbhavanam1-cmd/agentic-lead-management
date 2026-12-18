import pytest

from app.core.exceptions import AppException
from app.domain.enums import LeadCategory, LeadStatus
from app.domain.policies.status_policy import validate_status_transition
from app.schemas.lead import AIQualificationStructured
from app.services.notification_service import DEFAULT_WORKSPACE_SETTINGS
from app.services.scoring_service import compute_deterministic_score
from app.utils.validators import normalize_email, normalize_phone, verify_hmac_sha256


def test_status_transition_rules():
    validate_status_transition(LeadStatus.NEW, LeadStatus.AI_QUALIFIED)
    validate_status_transition(LeadStatus.AI_QUALIFIED, LeadStatus.MEETING_BOOKED)
    validate_status_transition(LeadStatus.MEETING_BOOKED, LeadStatus.CONVERTED)

    with pytest.raises(AppException) as exc:
        validate_status_transition(LeadStatus.CONVERTED, LeadStatus.NEW)
    assert exc.value.code == "invalid_status_transition"


def test_deterministic_scoring_hot_vs_cold():
    hot_ai = AIQualificationStructured(
        category="hot",
        score=90,
        confidence=0.94,
        requirement="Custom HIPAA patient portal & FHIR API integration",
        budget="$50,000",
        timeline="Immediate",
        decision_maker=True,
        reason="Strong enterprise readiness",
        signals=["Budget confirmed"],
        missing_information=[],
        recommended_action="Book consultation",
        human_review_required=False,
    )
    hot_res = compute_deterministic_score(
        requirement="Custom portal & FHIR API integration",
        budget="$50,000",
        timeline="Immediate",
        decision_maker=True,
        company="Verve Health",
        ai_output=hot_ai,
        settings_json=DEFAULT_WORKSPACE_SETTINGS,
    )
    assert hot_res.category == LeadCategory.HOT
    assert hot_res.score >= 75

    cold_ai = AIQualificationStructured(
        category="cold",
        score=25,
        confidence=0.85,
        requirement="Just browsing",
        budget="Not specified",
        timeline="No rush",
        decision_maker=False,
        reason="Exploratory inquiry",
        signals=[],
        missing_information=["budget", "timeline"],
        recommended_action="Nurture",
        human_review_required=False,
    )
    cold_res = compute_deterministic_score(
        requirement="Just browsing",
        budget="Not specified",
        timeline="No rush",
        decision_maker=False,
        company=None,
        ai_output=cold_ai,
        settings_json=DEFAULT_WORKSPACE_SETTINGS,
    )
    assert cold_res.category == LeadCategory.COLD
    assert cold_res.score < 52


def test_human_review_triggers_on_low_confidence_and_complaints():
    low_conf = AIQualificationStructured(
        category="warm",
        score=65,
        confidence=0.58,
        requirement="Need on-prem deployment",
        budget="$20,000",
        timeline="1-2 months",
        decision_maker=True,
        reason="Unclear infra",
        signals=[],
        missing_information=[],
        recommended_action="Clarify",
        human_review_required=False,
    )
    res = compute_deterministic_score(
        requirement="Need deployment",
        budget="$20,000",
        timeline="1-2 months",
        decision_maker=True,
        company="Acme",
        ai_output=low_conf,
        settings_json=DEFAULT_WORKSPACE_SETTINGS,
    )
    assert res.human_review_required is True
    assert res.approval_type == "low_confidence"

    complaint_ai = low_conf.model_copy(update={"confidence": 0.92, "is_complaint": True})
    res_complaint = compute_deterministic_score(
        requirement="No one replied to my form",
        budget="$20,000",
        timeline="Immediate",
        decision_maker=True,
        company="Acme",
        ai_output=complaint_ai,
        settings_json=DEFAULT_WORKSPACE_SETTINGS,
    )
    assert res_complaint.human_review_required is True
    assert res_complaint.approval_type == "complaint"


def test_normalization_and_hmac():
    assert normalize_email("  Alex@Example.COM ") == "alex@example.com"
    assert normalize_phone("+1 (415) 890-3321") == "14158903321"
    import hashlib, hmac
    body = b'{"hello":"world"}'
    sig = "sha256=" + hmac.new(b"secret123", body, hashlib.sha256).hexdigest()
    assert verify_hmac_sha256("secret123", body, sig) is True
    assert verify_hmac_sha256("secret123", body, "sha256=bad") is False

