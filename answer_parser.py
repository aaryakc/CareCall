
import re


UNKNOWN_PATTERNS = [
    r"\bi don't know\b",
    r"\bi do not know\b",
    r"\bnot sure\b",
    r"\bunsure\b",
    r"\bno idea\b",
    r"\bi can't remember\b",
    r"\bi cannot remember\b",
    r"\bnot measured\b",
    r"\bhaven't measured\b",
    r"\bhave not measured\b",
    r"\bnot checked\b",
    r"\bhaven't checked\b",
    r"\bhave not checked\b",
]

FIELD_TERMS = {
    "age": r"\bage\b|\bhow old\b",
    "temperature": r"\btemperature\b|\btemp\b",
    "duration": r"\bduration\b|\bhow long\b|\bstarted\b",
}

AGE_PATTERN = re.compile(
    r"\b(?P<value>\d{1,3})\s*"
    r"(?P<unit>years?|yrs?|months?|weeks?|days?)\b",
    re.IGNORECASE,
)

TEMPERATURE_PATTERN = re.compile(
    r"\b(?P<value>\d{2,3}(?:\.\d+)?)\s*"
    r"(?P<unit>°?\s*[cf]\b|degrees?\s*(?:celsius|fahrenheit)\b)",
    re.IGNORECASE,
)

DURATION_PATTERN = re.compile(
    r"\b(?P<value>\d+(?:\.\d+)?|one|two|three|four|five|six|seven)\s*"
    r"(?P<unit>hours?|hrs?|days?|weeks?)\b",
    re.IGNORECASE,
)


def find_unknown(message: str) -> bool:
    """Legacy helper: checks whether any unknown phrase appears."""
    return any(
        re.search(pattern, message, re.IGNORECASE)
        for pattern in UNKNOWN_PATTERNS
    )


def _has_unknown_answer(message: str) -> bool:
    return find_unknown(message)


def _field_is_unknown(message: str, field: str) -> bool:
    explicit_unknown_patterns = UNKNOWN_PATTERNS[:7]

    if not any(
        re.search(pattern, message, re.IGNORECASE)
        for pattern in explicit_unknown_patterns
    ):
        return False

    return bool(
        re.search(FIELD_TERMS[field], message, re.IGNORECASE)
    )


def _normalise_age(value: int, unit: str) -> float:
    unit = unit.lower()

    if unit.startswith(("year", "yr")):
        return value * 365.25
    if unit.startswith("month"):
        return value * 30.4375
    if unit.startswith("week"):
        return value * 7
    return float(value)


def _normalise_temperature(value: float, unit: str) -> float:
    if unit == "F":
        return (value - 32) * 5 / 9
    return value


def _parse_number(value: str) -> float:
    words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
    }

    return float(words.get(value.lower(), value))


def _normalise_duration(value: float, unit: str) -> float:
    unit = unit.lower()

    if unit.startswith("week"):
        return value * 7 * 24
    if unit.startswith("day"):
        return value * 24
    return value


def _keep_corrected_matches(text: str, matches: list) -> list:
    correction_pattern = (
        r"\bsorry\s*,?\s*i\s+mean\b"
        r"|\bcorrection\b"
        r"|\bactually\b"
    )

    corrections = list(
        re.finditer(correction_pattern, text, re.IGNORECASE)
    )

    if not corrections:
        return matches

    correction_position = corrections[-1].end()

    corrected = [
        item for item in matches
        if item["_start"] >= correction_position
    ]

    return corrected if corrected else matches


def _make_result(matches, field):
    if not matches:
        return None

    unique = []
    for item in matches:
        if item not in unique:
            unique.append(item)

    if field == "age":
        normalised = [
            _normalise_age(item["value"], item["unit"])
            for item in unique
        ]
    elif field == "temperature":
        normalised = [
            _normalise_temperature(item["value"], item["unit"])
            for item in unique
        ]
    else:
        normalised = [
            _normalise_duration(item["value"], item["unit"])
            for item in unique
        ]

    if field == "age":
        valid = all(
            0 <= item["value"] <= 120
            if item["unit"].startswith(("year", "yr"))
            else (
                0 <= item["value"] <= 120
                if item["unit"].startswith("month")
                else (
                    0 <= item["value"] <= 520
                    if item["unit"].startswith("week")
                    else 0 <= item["value"] <= 36500
                )
            )
            for item in unique
        )

    elif field == "temperature":
        valid = all(
            30 <= item["value"] <= 45
            if item["unit"] == "C"
            else 86 <= item["value"] <= 113
            for item in unique
        )

    else:
        valid = all(
            0 < item["value"] <= 3650
            for item in unique
        )

    if not valid:
        return {
            "status": "invalid",
            "value": None,
            "candidates": unique,
        }

    if max(normalised) - min(normalised) > 0.6:
        return {
            "status": "conflict",
            "value": None,
            "candidates": unique,
        }

    result = unique[0].copy()
    result["status"] = "answered"
    return result


def extract_fever_details(
    message: str,
    expected_field: str | None = None,
) -> dict:
    text = message.strip()
    details = {}

    if expected_field not in {
        None, "age", "temperature", "duration"
    }:
        raise ValueError("Unknown expected_field")

    for field in ("age", "temperature", "duration"):
        if (
            expected_field == field
            and _has_unknown_answer(text)
        ) or _field_is_unknown(text, field):
            details[field] = {
                "status": "unknown",
                "value": None,
            }

    age_matches = []

    for match in AGE_PATTERN.finditer(text):
        before = text[max(0, match.start() - 25):match.start()]
        after = text[match.end():match.end() + 15]

        has_age_context = (
            re.search(
                r"\b(age|aged|am|is|baby|infant|child)\b",
                before,
            )
            or re.search(r"^\s*old\b", after)
        )

        if has_age_context:
            age_matches.append({
                "value": int(match.group("value")),
                "unit": match.group("unit").lower(),
                "_start": match.start(),
            })

    temperature_matches = []

    for match in TEMPERATURE_PATTERN.finditer(text):
        raw_unit = match.group("unit").lower()
        unit = "F" if "f" in raw_unit else "C"

        temperature_matches.append({
            "value": float(match.group("value")),
            "unit": unit,
            "_start": match.start(),
        })

    duration_matches = [
        {
            "value": _parse_number(match.group("value")),
            "unit": match.group("unit").lower(),
            "_start": match.start(),
        }
        for match in DURATION_PATTERN.finditer(text)
    ]

    for field, matches in (
        ("age", age_matches),
        ("temperature", temperature_matches),
        ("duration", duration_matches),
    ):
        if field in details:
            continue

        matches = _keep_corrected_matches(text, matches)

        matches = [
            {
                key: value
                for key, value in item.items()
                if key != "_start"
            }
            for item in matches
        ]

        result = _make_result(matches, field)

        if result is not None:
            details[field] = result

    return details
