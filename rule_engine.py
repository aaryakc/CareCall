"""Deterministic draft triage rules transcribed from CareCall reference v0.1.

IMPORTANT: Every rule is marked draft_pending_clinical_review. This engine is
for development/testing only and must not be used to make real-world clinical
decisions until each rule and its response has been approved by a named clinician.

Facts use explicit None for unknown values. Symptom flags are booleans or None.
"""

from dataclasses import dataclass
from typing import Any

URGENCY_ORDER = {
    "GENERAL_GUIDANCE": 0,
    "ROUTINE": 1,
    "URGENT": 2,
    "EMERGENCY": 3,
}
RULE_STATUS = "draft_pending_clinical_review"


@dataclass(frozen=True)
class Rule:
    rule_id: str
    category: str
    urgency: str
    source_ids: tuple[str, ...]
    required_fields: tuple[str, ...]
    description: str


# The predicates below deliberately use the reference's stated thresholds.
# Any disputed/design-choice criteria remain visibly labelled in descriptions.
FEVER_RULES = (
    Rule("F-E01", "fever", "EMERGENCY", ("S1", "S2"), ("age_months", "temperature_c"), "Under 3 months and temperature >= 38 C"),
    Rule("F-E02", "fever", "EMERGENCY", ("S1",), ("age_months", "temperature_c"), "3 to under 6 months and temperature >= 39 C; source disagreement noted in reference"),
    Rule("F-E03", "fever", "EMERGENCY", ("S1",), ("age_months", "temperature_c"), "Under 5 years and temperature < 36 C"),
    Rule("F-E04", "fever", "EMERGENCY", ("S1", "S3"), ("age_months", "under5_emergency_sign"), "Under 5 years with any listed under-5 emergency sign"),
    Rule("F-E05", "fever", "EMERGENCY", ("S6", "S7"), ("age_months", "age5plus_emergency_sign"), "Age 5 years or older with any listed emergency sign"),
    Rule("F-E06", "fever", "EMERGENCY", ("S9",), ("fever_present", "dengue_warning_sign"), "Fever with any dengue warning sign"),
    Rule("F-E07", "fever", "EMERGENCY", ("S11",), ("temperature_c", "on_chemotherapy"), "Temperature >= 38 C during chemotherapy"),
    Rule("F-U01", "fever", "URGENT", ("design_choice",), ("age_months", "temperature_c"), "3 to under 6 months and temperature 38 to under 39 C"),
    Rule("F-U02", "fever", "URGENT", ("S1", "S3"), ("age_months", "duration_days"), "Under 18 years and fever duration >= 5 days; adolescent threshold needs review"),
    Rule("F-U04", "fever", "URGENT", ("S4", "S10"), ("age_months", "temperature_c", "fever_worsening"), "Adult temperature >= 40 C, worsening, or not improving"),
    Rule("F-U05", "fever", "URGENT", ("design_choice", "S10"), ("pregnant", "temperature_c"), "Pregnant and temperature >= 38 C; design choice"),
    Rule("F-U06", "fever", "URGENT", ("design_choice",), ("immunocompromised", "chronic_illness"), "Fever with weak immunity or significant long-term illness; design choice"),
    Rule("F-R01", "fever", "ROUTINE", ("S10",), ("age_months", "duration_days", "fever_worsening", "fever_not_improving"), "Adult fever duration >= 3 days with explicit confirmation of no worsening and no failure to improve"),
)

CUT_RULES = (
    Rule("C-E01", "cut", "EMERGENCY", ("S8",), ("bleeding_will_not_stop", "bleeding_spurting"), "Bleeding will not stop with pressure or blood spurts"),
    Rule("C-E02", "cut", "EMERGENCY", ("S8",), ("numbness", "cannot_move_normally"), "Numbness or inability to move normally"),
    Rule("C-E03", "cut", "EMERGENCY", ("S8",), ("bad_cut_face_or_palm",), "Bad cut on face or palm; 'bad' requires clinical definition"),
    Rule("C-E04", "cut", "EMERGENCY", ("S8",), ("very_large_or_deep",), "Reported very large/deep wound or deeper tissue visible"),
    Rule("C-E05", "cut", "EMERGENCY", ("S8",), ("embedded_object",), "Object stuck in wound"),
    Rule("C-E06", "cut", "EMERGENCY", ("S6",), ("sepsis_sign",), "Sepsis sign with a wound"),
    Rule("C-U02", "cut", "URGENT", ("S8", "design_choice"), ("bite",), "Human or animal bite; same-day rabies assessment proposed for Nepal"),
    Rule("C-U03", "cut", "URGENT", ("S8",), ("infection_sign",), "Redness, swelling, increasing pain, pus, fever or feeling unwell"),
    Rule("C-U04", "cut", "URGENT", ("S8",), ("wound_length_cm",), "Wound longer than about 5 cm"),
    Rule("C-U05", "cut", "URGENT", ("S12",), ("puncture_crush_or_dirty",), "Puncture, crush or dirty wound"),
    Rule("C-U06", "cut", "URGENT", ("S12",), ("clean_wound_tetanus_status_concern",), "Clean wound with unknown/incomplete tetanus history or last dose >= 10 years"),
    Rule("C-U07", "cut", "URGENT", ("design_choice",), ("gaping_edges", "diabetes", "blood_thinners", "immunocompromised"), "Gaping wound or specified higher-risk health factor; design choice"),
)

ALL_RULES = FEVER_RULES + CUT_RULES


def _is_true(value: Any) -> bool:
    return value is True


def _has_any_true(facts: dict, fields: tuple[str, ...]) -> bool:
    return any(_is_true(facts.get(field)) for field in fields)


def _matches(rule: Rule, facts: dict) -> bool:
    f = facts
    rid = rule.rule_id

    if rid == "F-E01": return f.get("age_months") is not None and f["age_months"] < 3 and f.get("temperature_c") is not None and f["temperature_c"] >= 38.0
    if rid == "F-E02": return f.get("age_months") is not None and 3 <= f["age_months"] < 6 and f.get("temperature_c") is not None and f["temperature_c"] >= 39.0
    if rid == "F-E03": return f.get("age_months") is not None and f["age_months"] < 60 and f.get("temperature_c") is not None and f["temperature_c"] < 36.0
    if rid == "F-E04": return f.get("age_months") is not None and f["age_months"] < 60 and _is_true(f.get("under5_emergency_sign"))
    if rid == "F-E05": return f.get("age_months") is not None and f["age_months"] >= 60 and _is_true(f.get("age5plus_emergency_sign"))
    if rid == "F-E06": return _is_true(f.get("fever_present")) and _is_true(f.get("dengue_warning_sign"))
    if rid == "F-E07": return _is_true(f.get("on_chemotherapy")) and f.get("temperature_c") is not None and f["temperature_c"] >= 38.0
    if rid == "F-U01": return f.get("age_months") is not None and 3 <= f["age_months"] < 6 and f.get("temperature_c") is not None and 38.0 <= f["temperature_c"] < 39.0
    if rid == "F-U02": return f.get("age_months") is not None and f["age_months"] < 216 and f.get("duration_days") is not None and f["duration_days"] >= 5
    if rid == "F-U04": return f.get("age_months") is not None and f["age_months"] >= 216 and ((f.get("temperature_c") is not None and f["temperature_c"] >= 40.0) or _is_true(f.get("fever_worsening")) or _is_true(f.get("fever_not_improving")))
    if rid == "F-U05": return _is_true(f.get("pregnant")) and f.get("temperature_c") is not None and f["temperature_c"] >= 38.0
    if rid == "F-U06": return _is_true(f.get("fever_present")) and (_is_true(f.get("immunocompromised")) or _is_true(f.get("chronic_illness")))
    if rid == "F-R01": return f.get("age_months") is not None and f["age_months"] >= 216 and f.get("duration_days") is not None and f["duration_days"] >= 3 and f.get("fever_worsening") is False and f.get("fever_not_improving") is False

    if rid == "C-E01": return _has_any_true(f, ("bleeding_will_not_stop", "bleeding_spurting"))
    if rid == "C-E02": return _has_any_true(f, ("numbness", "cannot_move_normally"))
    if rid == "C-E03": return _is_true(f.get("bad_cut_face_or_palm"))
    if rid == "C-E04": return _is_true(f.get("very_large_or_deep"))
    if rid == "C-E05": return _is_true(f.get("embedded_object"))
    if rid == "C-E06": return _is_true(f.get("sepsis_sign"))
    if rid == "C-U02": return _is_true(f.get("bite"))
    if rid == "C-U03": return _is_true(f.get("infection_sign"))
    if rid == "C-U04": return f.get("wound_length_cm") is not None and f["wound_length_cm"] > 5.0
    if rid == "C-U05": return _is_true(f.get("puncture_crush_or_dirty"))
    if rid == "C-U06": return _is_true(f.get("clean_wound_tetanus_status_concern"))
    if rid == "C-U07": return _has_any_true(f, ("gaping_edges", "diabetes", "blood_thinners", "immunocompromised"))
    return False


def _unwrap_facts(facts: dict) -> tuple[dict, list[str]]:
    """Accept plain values or conversation answer records.

    Conversation records such as {"status": "answered", "value": True}
    are unwrapped. Unknown, unclear, not-asked and invalid records become None.
    """
    normalized = {}
    unresolved = []
    for field, raw in facts.items():
        if isinstance(raw, dict) and "status" in raw:
            status = raw.get("status")
            if status == "answered":
                normalized[field] = raw.get("value")
                if raw.get("value") is None:
                    unresolved.append(field)
            else:
                normalized[field] = None
                unresolved.append(field)
        else:
            normalized[field] = raw
            if raw is None:
                unresolved.append(field)
    return normalized, sorted(set(unresolved))


def _serialize_matches(rules: list[Rule]) -> list[dict]:
    return [
        {
            "rule_id": rule.rule_id,
            "category": rule.category,
            "urgency": rule.urgency,
            "urgency_rank": URGENCY_ORDER[rule.urgency],
            "source_ids": list(rule.source_ids),
            "description": rule.description,
            "review_status": RULE_STATUS,
        }
        for rule in sorted(
            rules,
            key=lambda item: (-URGENCY_ORDER[item.urgency], item.rule_id),
        )
    ]


def evaluate_rules(
    category: str,
    facts: dict,
    required_fields: tuple[str, ...] | list[str] | None = None,
    conflicts: tuple[str, ...] | list[str] | None = None,
) -> dict:
    """Evaluate all draft rules for one category without inferring negatives.

    `required_fields` must be supplied by the conversation/intake layer based on
    the safety questions actually required for that caller. The engine does not
    pretend the current draft rule catalogue defines a complete clinical intake.
    A no-match result never authorizes general guidance.
    """
    category_rules = [rule for rule in ALL_RULES if rule.category == category]
    if not category_rules:
        return {
            "category": category,
            "status": "unsupported",
            "decision": "UNSUPPORTED_CATEGORY",
            "matches": [],
            "urgency": None,
            "general_guidance_allowed": False,
            "clinical_review": "pending",
        }

    normalized, unresolved_from_answers = _unwrap_facts(facts)
    required = set(required_fields or ())
    required_unresolved = sorted(required.intersection(set(unresolved_from_answers) | {
        field for field in required if field not in normalized
    }))
    # Keep an audit list of all possible rule inputs that have not been
    # supplied, while only gating on fields explicitly required by the intake.
    candidate_fields = {field for rule in category_rules for field in rule.required_fields}
    unresolved = sorted(
        candidate_fields.intersection(set(unresolved_from_answers) | {
            field for field in candidate_fields if field not in normalized
        })
    )
    conflict_fields = sorted(set(conflicts or ()))

    matched = [rule for rule in category_rules if _matches(rule, normalized)]
    highest = max(
        (rule.urgency for rule in matched),
        key=lambda urgency: URGENCY_ORDER[urgency],
        default=None,
    )

    if highest == "EMERGENCY":
        decision = "EMERGENCY"
    elif highest == "URGENT":
        decision = "URGENT"
    elif highest == "ROUTINE":
        decision = "ROUTINE"
    elif required_unresolved or conflict_fields:
        decision = "NEED_MORE_INFORMATION"
    else:
        # No matching draft rule is not proof that the caller is low-risk.
        decision = "NO_MATCH_REQUIRES_REVIEW"

    return {
        "category": category,
        "status": RULE_STATUS,
        "decision": decision,
        "urgency": highest,
        "urgency_rank": URGENCY_ORDER[highest] if highest else None,
        "matches": _serialize_matches(matched),
        "unresolved_fields": unresolved,
        "required_unresolved_fields": required_unresolved,
        "conflicting_fields": conflict_fields,
        "general_guidance_allowed": False,
        "clinical_review": "pending",
        "note": (
            "Draft decision support only. No result authorizes real-world triage "
            "or general medical guidance before clinician approval."
        ),
    }


def evaluate_all_rules(
    categories: list[str] | tuple[str, ...],
    facts: dict,
    required_fields_by_category: dict[str, list[str] | tuple[str, ...]] | None = None,
    conflicts: tuple[str, ...] | list[str] | None = None,
) -> dict:
    """Evaluate each selected category and return the highest draft urgency."""
    required_fields_by_category = required_fields_by_category or {}
    results = {
        category: evaluate_rules(
            category,
            facts,
            required_fields=required_fields_by_category.get(category, ()),
            conflicts=conflicts,
        )
        for category in dict.fromkeys(categories)
    }
    supported = [result for result in results.values() if result.get("urgency")]
    highest_result = max(
        supported,
        key=lambda result: URGENCY_ORDER[result["urgency"]],
        default=None,
    )
    unresolved = sorted({
        field
        for result in results.values()
        for field in result.get("required_unresolved_fields", [])
    })
    conflicting = sorted({
        field
        for result in results.values()
        for field in result.get("conflicting_fields", [])
    })
    if highest_result:
        decision = highest_result["decision"]
        urgency = highest_result["urgency"]
    elif unresolved or conflicting:
        decision, urgency = "NEED_MORE_INFORMATION", None
    else:
        decision, urgency = "NO_MATCH_REQUIRES_REVIEW", None

    return {
        "status": RULE_STATUS,
        "decision": decision,
        "urgency": urgency,
        "urgency_rank": URGENCY_ORDER[urgency] if urgency else None,
        "matches": [
            match
            for result in results.values()
            for match in result.get("matches", [])
        ],
        "unresolved_fields": unresolved,
        "conflicting_fields": conflicting,
        "category_results": results,
        "general_guidance_allowed": False,
        "clinical_review": "pending",
    }
