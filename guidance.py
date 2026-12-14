
# Release gate: this remains False until a named clinician has approved the
# relevant rules and response scripts. Do not change this for a demo.
CLINICAL_RELEASE_APPROVED = False

GUIDANCE = {
    "fever": {
        "overview": (
            "Fever is a sign that the body may be responding to an illness. "
            "It does not identify the cause by itself."
        ),
        "general_steps": [
            "Encourage rest.",
            "Offer fluids regularly, if the person can drink safely.",
            "Monitor symptoms and changes in the person's condition.",
        ],
        "seek_care": [
            "Seek urgent medical help for difficulty breathing, confusion, "
            "a seizure, a stiff neck, difficulty waking, or a rash that does not fade.",
            "Arrange medical assessment if the fever persists, worsens, "
            "or the person is becoming more unwell.",
        ],
        "sources": [
            {
                "name": "MedlinePlus – Fever",
                "url": "https://medlineplus.gov/fever.html",
            },
            {
                "name": "NHS – Fever in children",
                "url": "https://www.nhs.uk/symptoms/fever-in-children/",
            },
        ],
    },

    "cut": {
        "overview": (
            "Cuts and wounds vary in depth and severity. "
            "Their location, bleeding, and appearance matter."
        ),
        "general_steps": [
            "For a minor wound, rinse it with clean running water.",
            "Cover it with a clean dressing.",
            "If bleeding, apply firm pressure with a clean cloth "
            "unless an object is embedded in the wound.",
            "Do not attempt to remove an embedded object yourself.",
        ],
        "seek_care": [
            "Seek urgent medical help if bleeding will not stop, "
            "the wound is deep, or an object is embedded.",
            "Get medical assessment for a bite, a contaminated wound, "
            "or signs of infection.",
        ],
        "sources": [
            {
                "name": "NHS – Cuts and grazes",
                "url": "https://www.nhs.uk/conditions/cuts-and-grazes/",
            },
            {
                "name": "MedlinePlus – Wounds and injuries",
                "url": "https://medlineplus.gov/woundsandinjuries.html",
            },
        ],
    },

    "headache": {
        "overview": (
            "Headaches can have many causes. "
            "The pattern, severity, onset, and associated symptoms are important."
        ),
        "general_steps": [
            "Rest and drink fluids.",
            "Monitor whether the headache changes or new symptoms appear.",
        ],
        "seek_care": [
            "Seek emergency medical help for a sudden, extremely severe headache.",
            "Seek urgent help for headache with weakness, numbness, "
            "speech or vision problems, confusion, seizure, "
            "fever with a stiff neck, or a recent serious head injury.",
        ],
        "sources": [
            {
                "name": "NHS – Headaches",
                "url": "https://www.nhs.uk/symptoms/headaches/",
            },
            {
                "name": "MedlinePlus – Headache",
                "url": "https://medlineplus.gov/headache.html",
            },
        ],
    },

    "stomach": {
        "overview": (
            "Abdominal pain can have many causes. "
            "Its location, severity, duration, and associated symptoms matter."
        ),
        "general_steps": [
            "Monitor the pain and any accompanying symptoms.",
            "Keep track of whether the pain is worsening or changing.",
        ],
        "seek_care": [
            "Seek emergency medical help for sudden or severe abdominal pain.",
            "Seek urgent help for vomiting blood, blood in the stool, "
            "a rigid or very tender abdomen, or inability to pass stool "
            "especially when accompanied by vomiting.",
        ],
        "sources": [
            {
                "name": "MedlinePlus – Abdominal pain",
                "url": "https://medlineplus.gov/abdominalpain.html",
            },
            {
                "name": "NHS – Stomach ache",
                "url": "https://www.nhs.uk/conditions/stomach-ache/",
            },
        ],
    },

    "cold": {
        "overview": (
            "Common colds are usually caused by viruses. "
            "Symptoms can include a runny or blocked nose, cough, "
            "sneezing, and sore throat."
        ),
        "general_steps": [
            "Get adequate rest.",
            "Drink fluids regularly.",
            "Monitor symptoms and whether they improve or worsen.",
            "Antibiotics do not treat viral common colds.",
        ],
        "seek_care": [
            "Seek urgent medical help for difficulty breathing.",
            "Arrange medical assessment if symptoms worsen, "
            "do not improve, or are accompanied by persistent fever.",
        ],
        "sources": [
            {
                "name": "MedlinePlus – Common cold",
                "url": "https://medlineplus.gov/commoncold.html",
            },
            {
                "name": "NHS – Common cold",
                "url": "https://www.nhs.uk/conditions/common-cold/",
            },
        ],
    },
}


def build_guidance(category: str, answers: dict) -> dict:
    """Return guidance only after the clinical release gate is approved.

    The current reference explicitly says it has not been clinically reviewed.
    Therefore this function intentionally blocks all medical guidance.
    """
    if not CLINICAL_RELEASE_APPROVED:
        return {
            "status": "blocked_pending_clinical_review",
            "category": category,
            "clinical_review": "pending",
            "message": (
                "CareCall's medical guidance is still being reviewed and is not "
                "available for real-world medical decisions. Please contact a "
                "qualified health worker for assessment."
            ),
        }

    guidance = GUIDANCE.get(category)

    if guidance is None:
        return {
            "status": "unsupported",
            "message": "Guidance is not available for this category.",
        }

    collected = {
        field: {
            "status": answer.get("status"),
            "value": answer.get("value"),
        }
        for field, answer in answers.items()
        if answer.get("status") == "answered"
    }

    return {
        "status": "educational_guidance",
        "category": category,
        "intake_summary": collected,
        "overview": guidance["overview"],
        "general_steps": guidance["general_steps"],
        "seek_care": guidance["seek_care"],
        "sources": guidance["sources"],
        "clinical_review": "pending",
        "disclaimer": (
            "This information is educational and is not a diagnosis "
            "or a substitute for assessment by a healthcare professional."
        ),
    }
