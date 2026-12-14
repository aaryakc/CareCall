"""Adapter between caller conversation answers and the draft rule engine.

This adapter only normalizes explicit numeric answers currently collected by
CareCall. It does not infer absent warning signs or clinical negatives.
All returned decisions remain draft-only until clinician review.
"""

from __future__ import annotations

from typing import Any

from voice.rule_engine import evaluate_rules


# Development-only intake gates. These are not a clinically complete
# screening protocol and must be reviewed by a qualified clinician.
REQUIRED_FACTS_BY_CATEGORY = {
    "fever": ("age_months", "temperature_c"),
    # The current cut intake does not collect all of these reliably. Keeping
    # them required intentionally prevents a no-match from being treated as
    # reassuring when the emergency screen is incomplete.
    "cut": (
        "bleeding_will_not_stop",
        "bleeding_spurting",
        "very_large_or_deep",
    ),
}


def _answered_value(answers: dict[str, Any], field: str) -> dict[str, Any] | None:
    answer = answers.get(field)
    if not isinstance(answer, dict) or answer.get("status") != "answered":
        return None
    return answer


def _age_months(answers: dict[str, Any]) -> float | None:
    answer = _answered_value(answers, "age")
    if answer is None:
        return None
    try:
        value = float(answer["value"])
        unit = str(answer["unit"]).lower()
    except (KeyError, TypeError, ValueError):
        return None

    if unit.startswith(("year", "yr")):
        return value * 12
    if unit.startswith("month"):
        return value
    if unit.startswith("week"):
        return value * 12 / 52.1775
    if unit.startswith("day"):
        return value * 12 / 365.25
    return None


def _duration_days(answers: dict[str, Any]) -> float | None:
    answer = _answered_value(answers, "duration")
    if answer is None:
        return None
    try:
        value = float(answer["value"])
        unit = str(answer["unit"]).lower()
    except (KeyError, TypeError, ValueError):
        return None

    if unit.startswith("week"):
        return value * 7
    if unit.startswith("day"):
        return value
    if unit.startswith(("hour", "hr")):
        return value / 24
    return None



def _temperature_c(answers: dict[str, Any]) -> float | None:
    """Normalize an explicitly measured temperature to Celsius."""
    answer = _answered_value(answers, "temperature")
    if answer is None:
        return None
    try:
        value = float(answer["value"])
        unit = str(answer["unit"]).strip().lower()
    except (KeyError, TypeError, ValueError):
        return None

    if unit in {"c", "°c", "celsius", "centigrade"}:
        return value
    if unit in {"f", "°f", "fahrenheit"}:
        return (value - 32) * 5 / 9
    return None

def build_decision_assessment(category: str, answers: dict[str, Any]) -> dict:
    """Evaluate the draft engine using only explicitly collected, supported facts.

    Fever currently has a small numeric mapping. Cut intake fields are not yet
    sufficiently structured to map safely to the wound rule predicates. The
    remaining categories have no rule catalogue in the current engine.
    """
    facts: dict[str, Any] = {}

    if category == "fever":
        # The selected category means the caller reported a fever problem; it
        # does not imply any particular warning sign or severity.
        facts["fever_present"] = True

        age_months = _age_months(answers)
        if age_months is not None:
            facts["age_months"] = age_months

        temperature_c = _temperature_c(answers)
        if temperature_c is not None:
            facts["temperature_c"] = temperature_c

        duration_days = _duration_days(answers)
        if duration_days is not None:
            facts["duration_days"] = duration_days

    elif category == "cut":
        # Only map narrow, explicit answers. "Still bleeding" is NOT enough
        # to infer bleeding that will not stop, and location alone is not
        # enough to label a wound dangerous.
        depth = _answered_value(answers, "depth")
        if depth is not None and str(depth.get("value", "")).strip().lower() in {
            "deep", "very deep"
        }:
            facts["very_large_or_deep"] = True

        bleeding = _answered_value(answers, "bleeding")
        if bleeding is not None:
            value = str(bleeding.get("value", "")).strip().lower()
            if value in {"spurting", "spurting blood", "blood is spurting"}:
                facts["bleeding_spurting"] = True
            elif value in {
                "will not stop", "won't stop", "does not stop with pressure",
                "doesn't stop with pressure", "not stopping with pressure",
            }:
                facts["bleeding_will_not_stop"] = True

    # Headache, stomach and cold answers remain unmapped. Free text is not
    # converted into Boolean clinical predicates by keyword guesswork.
    conflicting_fields = sorted(
        field for field, answer in answers.items()
        if isinstance(answer, dict) and answer.get("status") == "conflict"
    )
    required_fields = REQUIRED_FACTS_BY_CATEGORY.get(category, ())
    result = evaluate_rules(
        category,
        facts,
        required_fields=required_fields,
        conflicts=conflicting_fields,
    )

    answer_statuses = {
        field: (
            answer.get("status", "invalid_record")
            if isinstance(answer, dict) else "invalid_record"
        )
        for field, answer in answers.items()
    }
    unresolved_answers = sorted(
        field for field, status in answer_statuses.items()
        if status != "answered"
    )
    result["answer_quality"] = {
        "statuses": answer_statuses,
        "unresolved_fields": unresolved_answers,
        "conflicting_fields": conflicting_fields,
        "answered_fields": sorted(
            field for field, status in answer_statuses.items()
            if status == "answered"
        ),
    }
    if category == "fever":
        result["integration_status"] = "partial_numeric_mapping_with_required_intake_gate"
    elif category == "cut":
        result["integration_status"] = "partial_explicit_mapping_intake_incomplete"
    else:
        result["integration_status"] = "awaiting_structured_fact_mapping"
    result["required_fact_fields"] = sorted(required_fields)
    result["mapped_fact_fields"] = sorted(facts)
    result["note"] = (
        "Development-only draft assessment. The conversation adapter currently "
        "maps explicit fever age/temperature and a narrow subset of cut answers. "
        "It does not infer missing warning signs. Required intake gates are "
        "provisional and incomplete. No result authorizes real-world triage "
        "or medical guidance before clinician approval."
    )
    return result
