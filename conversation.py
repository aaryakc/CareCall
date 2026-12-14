from voice.guidance import build_guidance
from voice.decision_integration import build_decision_assessment
import re

from voice.answer_parser import extract_fever_details
from voice.safety import check_emergency


def message_is_affirmative(message: str) -> bool:
    return bool(re.fullmatch(
        r"\s*(yes|yeah|yep|correct|that's right|that is right|i do|i am)\s*[.!]?\s*",
        message,
        re.IGNORECASE,
    ))


class CareCallConversation:

    # Each category has at least five focused follow-up questions. The common
    # context fields (age and onset/duration) are included where relevant.
    # Location is deliberately conditional rather than an automatic question
    # for every caller. These are intake prompts, not validated triage rules.
    FLOWS = {
        "fever": [
            ("age", "How old is the person with the fever?"),
            (
                "temperature",
                "Have you measured the temperature? What was the reading, "
                "and was it in Celsius or Fahrenheit?"
            ),
            ("duration", "How long has the fever been present?"),
            ("symptoms", "What other symptoms or changes have you noticed?"),
            ("medicines", "Have any medicines been taken for this problem?"),
        ],
        "cut": [
            ("age", "How old is the person with the wound?"),
            ("injury_time", "When did the injury happen?"),
            ("bleeding", "Is the wound bleeding now, has the bleeding stopped, or is blood spurting?"),
            ("depth", "Does the wound look shallow or deep? Please do not touch or probe it."),
            ("cause", "What caused the wound, for example a sharp object, fall, bite, or something else?"),
            ("cleaned", "Has the wound been gently rinsed or cleaned?"),
            ("sensation", "Is there any numbness or difficulty moving the nearby body part?"),
        ],
        "headache": [
            ("age", "How old is the person with the headache?"),
            ("onset", "When did the headache start?"),
            ("severity", "How would you describe the pain: mild, moderate, or severe?"),
            ("symptoms", "What other symptoms or changes are happening with it?"),
            ("pattern", "Is this similar to headaches you have had before, or is it different?"),
            ("medicines", "Have you taken any medicine for the headache?"),
        ],
        "stomach": [
            ("age", "How old is the person with the stomach discomfort?"),
            ("duration", "When did the discomfort start, and how long has it lasted?"),
            ("severity", "How would you describe the discomfort: mild, moderate, or severe?"),
            ("symptoms", "What other symptoms or changes have you noticed?"),
            ("vomiting", "Have you had vomiting or diarrhoea?"),
            ("fluid_intake", "Are you able to drink and keep fluids down?"),
        ],
        "cold": [
            ("age", "How old is the person with these symptoms?"),
            ("duration", "How long have these symptoms been present?"),
            ("symptoms", "Which symptoms are present, such as cough, sore throat, or a blocked or runny nose?"),
            ("fever", "Is there also a fever, or has the temperature been measured?"),
            ("breathing", "Are you having any difficulty breathing?"),
            ("medicines", "Have any medicines been taken for these symptoms?"),
        ],
    }

    CONDITIONAL_QUESTIONS = {
        "stomach": ("location", "Where exactly is the discomfort located?"),
        "cut": ("location", "Where on the body is the wound?"),
    }

    CATEGORY_KEYWORDS = {
        "fever": ["fever", "high temperature"],
        "cut": ["cut", "wound", "injury"],
        "headache": ["headache", "head pain"],
        "stomach": [
            "stomachache",
            "stomach pain",
            "stomach discomfort",
            "belly pain",
            "tummy pain",
            "abdominal pain",
            "abdominal discomfort",
            "nausea",
        ],
        "cold": [
            "common cold",
            "cold symptoms",
            "runny nose",
            "blocked nose",
            "sore throat",
            "cough",
            "sneezing",
        ],
    }

    MAX_ATTEMPTS = 2

    UNKNOWN_PATTERN = re.compile(
        r"\b(i don't know|i do not know|not sure|"
        r"unsure|no idea|i can't remember|"
        r"i cannot remember)\b",
        re.IGNORECASE,
    )

    CORRECTION_PATTERN = re.compile(
        r"\b(actually|correction|i meant|i mean|"
        r"to correct that|that's wrong|that is wrong|"
        r"no,? that's not right|no,? i said)\b",
        re.IGNORECASE,
    )


    REPEAT_PATTERN = re.compile(
        r"^\s*(what|pardon|sorry|again|repeat|"
        r"come again|say that again|"
        r"can you repeat|could you repeat|"
        r"repeat the question|"
        r"i didn't hear|i did not hear|"
        r"please repeat|again please)[?.!,\s]*$",
        re.IGNORECASE,
    )

    CLARIFICATION_PATTERN = re.compile(
        r"\b(what do you mean|what does .+ mean|"
        r"can you explain|could you explain|"
        r"i don't understand|i do not understand|"
        r"explain that|explain the question)\b",
        re.IGNORECASE,
    )

    FIELD_EXPLANATIONS = {
        "age": "Please tell me the person's age in years. If the person is under one year old, tell me their age in months.",
        "temperature": "I am asking for a thermometer reading, if one is available. Please include the number and whether it is in Celsius or Fahrenheit. If you have not measured it, you can say so.",
        "duration": "I am asking how long the symptom has been present, such as a few hours, two days, or since yesterday.",
        "symptoms": "Please describe any other changes or symptoms the person is experiencing. If there are none, you can say none.",
        "medicines": "Please tell me whether any medicine has been taken for this problem. If yes, share its name if you know it.",
        "location": "Please tell me the part of the body affected, as specifically as you can.",
        "bleeding": "I am asking whether blood is still coming from the cut, has stopped, or is only appearing occasionally.",
        "depth": "I am asking whether the cut appears shallow (only on the surface) or deep. Do not touch or probe the wound to check.",
        "cleaned": "I am asking whether the wound has been rinsed or cleaned since the injury.",
        "onset": "I am asking when the headache began, for example this morning, yesterday, or suddenly a few minutes ago.",
        "severity": "Please describe the pain as mild, moderate, or severe. Also tell me if it started suddenly.",
        "fever": "I am asking whether the person also has a fever. You can answer yes, no, or not sure.",
        "injury_time": "I am asking when the injury happened, such as a few minutes ago, this morning, or yesterday.",
        "cause": "Please describe what caused the wound. Do not touch or remove anything embedded in it.",
        "sensation": "I am asking whether the area feels numb or whether movement is difficult. Do not force movement to test it.",
        "pattern": "I am asking whether this headache feels like previous headaches or is new or different for the person.",
        "vomiting": "Please say whether vomiting or diarrhoea has occurred. If neither has occurred, you can say no.",
        "fluid_intake": "I am asking whether the person can drink fluids and keep them down.",
        "breathing": "I am checking whether breathing feels normal or difficult. If breathing is difficult, seek emergency help immediately.",
    }

    def __init__(self):
        self.messages = []
        self.category = None
        self.answers = {}
        self.question_index = 0
        self.finished = False
        self.attempts = {}
        self.guidance = None
        self.decision_assessment = None
        self.emergency_triggered = False
        self.initial_concern = None

    def start(self):
        return self._save_response(
            "Hello, you've reached CareCall. What made you call today? "
            "What health concern would you like help with?"
        )

    def process_message(self, user_message: str):

        user_message = user_message.strip()

        if not user_message:
            return "Could you repeat that?"

        if self.finished:
            return (
                "This conversation has ended. "
                "Please start a new conversation."
            )

        # Safety screening runs on every caller turn, before repeat handling,
        # category detection, parsing, or the next intake question.
        safety_result = check_emergency(user_message)

        # A short yes/no answer must be interpreted in the context of a direct
        # emergency-screening question. This prevents "yes" to difficulty
        # breathing or wound numbness from being treated as an ordinary answer.
        current_field_before_answer = (
            self._current_field() if self.category is not None else None
        )
        affirmative = message_is_affirmative(user_message)
        contextual_warning = (
            (
                self.category == "cold"
                and current_field_before_answer == "breathing"
                and bool(re.search(r"\b(difficult|difficulty|hard to breathe|short of breath|can't breathe|cannot breathe)\b", user_message, re.IGNORECASE))
            )
            or (
                self.category == "cut"
                and current_field_before_answer == "sensation"
                and bool(re.search(r"\b(numb|numbness|can't move|cannot move|difficulty moving)\b", user_message, re.IGNORECASE))
            )
        )
        if (
            not safety_result["emergency"]
            and (affirmative or contextual_warning)
            and (
                (self.category == "cold" and current_field_before_answer == "breathing")
                or (self.category == "cut" and current_field_before_answer == "sensation")
            )
        ):
            safety_result = {
                "emergency": True,
                "matched_phrase": "affirmative answer to an emergency screening question",
                "message": (
                    "This could be serious and may require urgent medical attention. "
                    "Please call 102 for an ambulance or go to the nearest hospital "
                    "emergency department now. Do not wait to finish these questions."
                ),
            }

        if safety_result["emergency"]:
            self.emergency_triggered = True
            self.finished = True
            self.messages.append({"role": "user", "content": user_message})
            return self._save_response(safety_result["message"])

        self.messages.append({
            "role": "user",
            "content": user_message,
        })

        message = user_message.lower()

        if self.REPEAT_PATTERN.search(message):
            return self._handle_repeat()

        if self.CLARIFICATION_PATTERN.search(message):
            clarification = self._handle_clarification()
            if clarification is not None:
                return clarification

        if self.category is None:
            category = self._detect_category(message)

            if category is None:
                matches = self._detect_category_matches(message)
                if len(matches) > 1:
                    names = {
                        "fever": "fever", "cut": "a cut or wound",
                        "headache": "headache", "stomach": "stomach discomfort",
                        "cold": "common cold symptoms",
                    }
                    options = ", ".join(names[item] for item in matches)
                    return self._save_response(
                        f"I heard more than one health concern: {options}. "
                        "Which one would you like to discuss first?"
                    )
                return self._save_response(
                    "I can currently help with five concerns: fever, cuts or wounds, "
                    "headaches, stomach discomfort, and common cold symptoms. "
                    "Which one would you like help with?"
                )

            self.category = category
            self.initial_concern = user_message
            self.answers["initial_concern"] = {
                "status": "answered",
                "value": user_message,
            }

            if category == "fever":
                self._extract_fever_answers(user_message)
            else:
                self._extract_category_answers(
                    user_message,
                    allow_fallback=False,
                )

            return self._ask_next_question()

        if self.category == "fever":
            self._extract_fever_answers(user_message)

        else:
            self._extract_category_answers(user_message)

        current_field = self._current_field()

        if current_field:
            answer = self.answers.get(current_field)

            if answer and answer["status"] in ("conflict", "invalid", "unknown"):
                return self._handle_unclear(current_field)

        return self._ask_next_question()

    @staticmethod
    def _canonical_numeric_answer(field, answer):
        """Convert supported numeric answers to comparable canonical units."""
        try:
            value = float(answer["value"])
            unit = str(answer["unit"]).lower()
        except (KeyError, TypeError, ValueError):
            return None

        if field == "age":
            if unit.startswith(("year", "yr")):
                return value * 12
            if unit.startswith("month"):
                return value
            if unit.startswith("week"):
                return value * 12 / 52.1775
            if unit.startswith("day"):
                return value * 12 / 365.25
        elif field == "temperature":
            if unit == "f":
                return (value - 32) * 5 / 9
            if unit == "c":
                return value
        elif field == "duration":
            if unit.startswith("week"):
                return value * 7
            if unit.startswith("day"):
                return value
            if unit.startswith(("hour", "hr")):
                return value / 24
        return None

    def _extract_fever_answers(self, message):
        expected_field = self._current_field()

        numeric_fields = {"age", "temperature", "duration"}

        extracted = extract_fever_details(
            message,
            expected_field=(
                expected_field
                if expected_field in numeric_fields
                else None
            ),
        )

        # Collect the two fever fields not handled by the numeric parser.
        if (
                expected_field in ("symptoms", "medicines")
                and expected_field not in extracted
        ):
            if self.UNKNOWN_PATTERN.search(message):
                extracted[expected_field] = {
                    "status": "unknown",
                    "value": None,
                }
            else:
                extracted[expected_field] = {
                    "status": "answered",
                    "value": message.strip(),
                }

        is_correction = bool(
            self.CORRECTION_PATTERN.search(message)
        )

        for field, result in extracted.items():
            existing = self.answers.get(field)

            can_replace_unresolved = (
                    existing is not None
                    and existing["status"] in (
                        "invalid", "conflict", "unclear", "unknown"
                    )
                    and result["status"] == "answered"
            )

            if (
                existing is not None
                and existing.get("status") == "answered"
                and result.get("status") == "answered"
                and field in numeric_fields
                and not is_correction
            ):
                old_value = self._canonical_numeric_answer(field, existing)
                new_value = self._canonical_numeric_answer(field, result)
                if old_value is not None and new_value is not None and abs(old_value - new_value) > 0.6:
                    self.answers[field] = {
                        "status": "conflict",
                        "value": existing.get("value"),
                        "candidates": [existing, result],
                    }
                    self.attempts[field] = 0
                    continue

            if (
                    existing is None
                    or is_correction
                    or can_replace_unresolved
            ):
                self.answers[field] = result
                if result.get("status") == "answered":
                    self.attempts[field] = 0

    def _extract_category_answers(self, message, allow_fallback=True):
        extracted = self._parse_category_message(message)

        is_correction = bool(
            self.CORRECTION_PATTERN.search(message)
        )

        if not extracted and allow_fallback:
            field = self._current_field()

            if field is not None:
                if self.UNKNOWN_PATTERN.search(message):
                    extracted[field] = {
                        "status": "unknown",
                        "value": None,
                    }
                elif field in {
                    "symptoms", "medicines", "cause", "cleaned",
                    "sensation", "pattern", "vomiting", "fluid_intake",
                    "injury_time", "onset",
                }:
                    extracted[field] = {
                        "status": "answered",
                        "value": message.strip(),
                    }
                else:
                    extracted[field] = {
                        "status": "invalid",
                        "value": None,
                    }

        if not extracted:
            return

        for field, result in extracted.items():
            existing = self.answers.get(field)

            can_replace_unresolved = (
                existing is not None
                and existing["status"] in (
                    "invalid", "conflict", "unclear", "unknown"
                )
                and result["status"] == "answered"
            )

            categorical_fields = {"severity", "bleeding", "depth", "fever"}
            if (
                existing is not None
                and existing.get("status") == "answered"
                and result.get("status") == "answered"
                and field in categorical_fields
                and str(existing.get("value", "")).lower() != str(result.get("value", "")).lower()
                and not is_correction
            ):
                self.answers[field] = {
                    "status": "conflict",
                    "value": existing.get("value"),
                    "candidates": [existing, result],
                }
                self.attempts[field] = 0
                continue

            if (
                existing is not None
                and existing.get("status") == "answered"
                and result.get("status") == "answered"
                and field in {"symptoms", "medicines", "cause", "pattern", "cleaned", "fluid_intake", "vomiting"}
            ):
                old_text = str(existing.get("value", "")).strip()
                new_text = str(result.get("value", "")).strip()
                if old_text.lower() in new_text.lower():
                    self.answers[field] = result
                elif new_text.lower() not in old_text.lower() and new_text:
                    self.answers[field] = {
                        "status": "answered",
                        "value": f"{old_text}; {new_text}",
                    }
                continue

            if (
                existing is None
                or is_correction
                or can_replace_unresolved
            ):
                self.answers[field] = result
                if result.get("status") == "answered":
                    self.attempts[field] = 0

    def _parse_category_message(self, message):
        category = self.category
        extracted = {}

        clauses = [
            clause.strip()
            for clause in re.split(r"(?<=[.!?])\s+", message)
            if clause.strip()
        ]

        def save(field, value):
            if value:
                extracted[field] = {
                    "status": "answered",
                    "value": value.strip(),
                }

        age_match = re.search(
            r"\b(\d+(?:\.\d+)?)\s*(years?|yrs?|months?)\s*old\b",
            message,
            re.IGNORECASE,
        )
        if age_match:
            save("age", f"{age_match.group(1)} {age_match.group(2)}")
        elif re.search(r"\b(i am|i'm|age is|aged)\s+\d+\b", message, re.IGNORECASE):
            simple_age = re.search(r"\b(?:i am|i'm|age is|aged)\s+(\d+)\b", message, re.IGNORECASE)
            if simple_age:
                save("age", f"{simple_age.group(1)} years")

        current_field = self._current_field()
        if current_field in {"breathing", "sensation"}:
            if re.fullmatch(r"\s*(no|nope|not at all)\s*[.!]?\s*", message, re.IGNORECASE):
                save(current_field, "no")
            elif message_is_affirmative(message):
                save(current_field, "yes")

        if category == "headache":

            for clause in clauses:
                onset = re.search(
                    r"\b(?:started|began|developed)\s+"
                    r"(?:on\s+)?(.+?)(?:[,.!?]|$)",
                    clause,
                    re.IGNORECASE,
                )

                if onset:
                    save("onset", onset.group(1))

                severity = re.search(
                    r"\b(mild|moderate|severe)\b",
                    clause,
                    re.IGNORECASE,
                )

                if severity:
                    save("severity", severity.group(1).lower())

                symptom_words = (
                    "nauseous", "nausea", "vomiting", "vomit",
                    "dizziness", "dizzy", "blurred vision",
                    "vision loss", "weakness", "sensitivity to light",
                )

                if any(word in clause.lower() for word in symptom_words):
                    save("symptoms", clause)

                if re.search(r"\b(similar|same as|different|first time|never had)\b", clause, re.IGNORECASE):
                    save("pattern", clause)

                if re.search(r"\b(took|taken|used)\b.*\b(medicine|tablet|paracetamol|ibuprofen)\b", clause, re.IGNORECASE):
                    save("medicines", clause)

        elif category == "cut":

            for clause in clauses:
                location = re.search(
                    r"\b(?:on|in)\s+"
                    r"((?:my|the|his|her|their)\s+"
                    r"[a-z][a-z -]*?)"
                    r"(?=[,.!?;]|$)",
                    clause,
                    re.IGNORECASE,
                )

                if location:
                    save("location", location.group(1))

                lower_clause = clause.lower()

                injury_time = re.search(
                    r"\b(?:happened|occurred|got it)\s+(?:about\s+)?(.+?)(?:[,.!?]|$)",
                    clause, re.IGNORECASE,
                )
                if injury_time:
                    save("injury_time", injury_time.group(1))

                if re.search(r"\b(numb|cannot move|can't move|difficulty moving)\b", lower_clause):
                    save("sensation", clause)

                if re.search(
                    r"\b(?:stopped|has stopped|no longer)\s+"
                    r"(?:bleeding)?\b",
                    lower_clause,
                ) or "not bleeding" in lower_clause:
                    save("bleeding", "stopped")

                elif re.search(
                    r"\bstill bleeding\b|\bbleeding now\b",
                    lower_clause,
                ):
                    save("bleeding", "still bleeding")

                elif re.search(r"\bbleeding\b", lower_clause):
                    save("bleeding", "bleeding")

                depth = re.search(
                    r"\b(shallow|superficial|deep)\b",
                    clause,
                    re.IGNORECASE,
                )

                if depth:
                    save("depth", depth.group(1).lower())

        elif category == "stomach":

            for clause in clauses:
                location = re.search(
                    r"\b(?:in|around)\s+"
                    r"((?:my|the)\s+"
                    r"[a-z][a-z -]*?)"
                    r"(?=[,.!?;]|$)",
                    clause,
                    re.IGNORECASE,
                )

                if location:
                    save("location", location.group(1))

                duration = self._extract_duration(clause)

                if duration:
                    save("duration", duration)

                severity = re.search(
                    r"\b(mild|moderate|severe)\b",
                    clause,
                    re.IGNORECASE,
                )

                if severity:
                    save("severity", severity.group(1).lower())

                symptom_words = (
                    "vomiting", "vomit", "diarrhoea", "diarrhea",
                    "nauseous", "nausea", "bloating",
                )

                if any(word in clause.lower() for word in symptom_words):
                    save("symptoms", clause)

                if re.search(r"\b(vomit|vomiting|diarrh?o?ea)\b", clause, re.IGNORECASE):
                    save("vomiting", clause)
                if re.search(r"\b(keep fluids down|keep water down|can't keep|cannot keep|able to drink)\b", clause, re.IGNORECASE):
                    save("fluid_intake", clause)

        elif category == "cold":

            for clause in clauses:
                lower_clause = clause.lower()

                cold_symptoms = (
                    "cough", "sore throat", "blocked nose",
                    "runny nose", "sneezing", "congestion",
                )

                if (
                    any(word in lower_clause for word in cold_symptoms)
                    and not re.search(r"\b(cough syrup|medicine for cough)\b", lower_clause)
                ):
                    save("symptoms", clause)

                duration = self._extract_duration(clause)

                if duration:
                    save("duration", duration)

                if re.search(
                    r"\b(no|don't have|do not have|without)\s+"
                    r"(?:a\s+)?fever\b",
                    lower_clause,
                ):
                    save("fever", "no")

                elif re.search(
                    r"\b(?:have|having|with)\s+(?:a\s+)?fever\b",
                    lower_clause,
                ):
                    save("fever", "yes")

                if re.search(r"\b(breathing comfortably|breathing normally|no breathing difficulty)\b", lower_clause):
                    save("breathing", "comfortable")
                if re.search(r"\b(took|taken|used)\b.*\b(medicine|tablet|paracetamol|cough syrup)\b", clause, re.IGNORECASE):
                    save("medicines", clause)

        return extracted

    @staticmethod
    def _extract_duration(clause):
        patterns = [
            (
                r"\b(?:started|began)\s+(?:on\s+)?"
                r"(yesterday|today|this morning|last night)\b",
                1,
                False,
            ),
            (
                r"\b(?:for|since)\s+"
                r"((?:\d+|one|two|three|four|five|six|seven)\s*"
                r"(?:hours?|hrs?|days?|weeks?))\b",
                1,
                False,
            ),
            (
                r"\b((?:\d+|one|two|three|four|five|six|seven)\s*"
                r"(?:hours?|hrs?|days?|weeks?))\s+ago\b",
                1,
                True,
            ),
        ]

        for pattern, group, add_ago in patterns:
            match = re.search(pattern, clause, re.IGNORECASE)

            if match:
                value = match.group(group).lower()

                if add_ago:
                    value += " ago"

                return value

        return None

    def _question_map(self):
        questions = dict(self.FLOWS[self.category])
        conditional = self.CONDITIONAL_QUESTIONS.get(self.category)
        if conditional and self._should_ask_conditional_location():
            questions[conditional[0]] = conditional[1]
        return questions

    def _should_ask_conditional_location(self):
        """Ask for location only when the initial description is too vague."""
        if self.category not in self.CONDITIONAL_QUESTIONS:
            return False
        if self.answers.get("location", {}).get("status") == "answered":
            return False

        description = (self.initial_concern or "").lower()
        if self.category == "stomach":
            location_cues = (
                "upper", "lower", "left", "right", "around my navel",
                "near my navel", "below my ribs", "under my ribs",
                "lower abdomen", "upper abdomen",
            )
            return not any(cue in description for cue in location_cues)

        # For wounds, location is asked only if the caller describes a general
        # injury without identifying a wound site; it is not a default field.
        return (
            "injury" in description
            and "cut" not in description
            and not self.answers.get("location")
        )

    def _current_field(self):
        questions = self._question_map()

        for index, field in enumerate(questions):
            answer = self.answers.get(field)
            if answer is None:
                self.question_index = index
                return field
            if answer.get("status") in ("invalid", "conflict", "unknown"):
                self.question_index = index
                return field

        return None

    def _ask_next_question(self):
        field = self._current_field()

        if field is None:
            return self._finish()

        return self._save_response(self._question_map()[field])

    def _handle_repeat(self):
        if self.category is None:
            return self._save_response(
                "Hello, you've reached CareCall. What made you call today? "
                "What health concern would you like help with?"
            )

        field = self._current_field()

        if field is None:
            return self._save_response(
                "I have finished collecting the initial information."
            )

        question = self._question_map()[field]
        return self._save_response(question)

    def _handle_clarification(self):
        """Explain the current question without treating the request as an answer."""
        if self.category is None:
            return self._save_response(
                "Tell me which health problem you need help with: fever, a cut, "
                "headache, stomach discomfort, or common cold symptoms."
            )

        field = self._current_field()
        if field is None:
            return self._save_response(
                "I have finished collecting the initial information. "
                "Please start a new conversation if you need to discuss another problem."
            )

        question = self._question_map()[field]
        explanation = self.FIELD_EXPLANATIONS.get(
            field,
            "Please answer the question with whatever information you know. "
            "You can also say that you are not sure.",
        )

        return self._save_response(f"{explanation} {question}")

    def _handle_unclear(self, field):
        self.attempts[field] = self.attempts.get(field, 0) + 1

        if self.attempts[field] < self.MAX_ATTEMPTS:
            question = self._question_map()[field]
            explanation = self.FIELD_EXPLANATIONS.get(
                field,
                "Please describe this in a little more detail. If you do not know, say so.",
            )
            return self._save_response(
                "I need to clarify that before moving on. "
                + explanation + " " + question
            )

        self.answers[field] = {
            "status": "unclear",
            "value": None,
        }

        return self._save_response(
            "I still cannot confirm that detail, so I will leave it unconfirmed. "
            + self._next_question_text()
        )

    def _next_question_text(self):
        field = self._current_field()

        if field is None:
            return self._finish()

        return self._question_map()[field]

    def _finish(self):
        self.finished = True
        self.decision_assessment = build_decision_assessment(
            self.category,
            self.answers,
        )
        self.guidance = build_guidance(self.category, self.answers)

        return self._save_response(
            "I have collected the initial information. "
            "I cannot diagnose the cause from these answers. "
            "CareCall's medical guidance is not yet available because the "
            "rules and response scripts are pending clinical review. "
            "Please contact a qualified health worker for assessment."
        )

    def _detect_category_matches(self, message):
        matches = []
        for category, keywords in self.CATEGORY_KEYWORDS.items():
            if any(keyword in message for keyword in keywords):
                matches.append(category)
        return matches

    def _detect_category(self, message):
        matches = self._detect_category_matches(message)
        return matches[0] if len(matches) == 1 else None

    def _save_response(self, response):
        self.messages.append({
            "role": "assistant",
            "content": response,
        })

        return response
