import os

DISCLAIMER = (
    "DocPath provides general information only. It is not a substitute for "
    "professional medical advice, diagnosis, or treatment, and does not suggest "
    "medicine doses. Please confirm policy terms with your insurer or official scheme portal."
)


def detect_scheme_name(policy_text: str, custom_name: str = "") -> str:
    if custom_name.strip():
        return custom_name.strip()

    text = policy_text.lower()
    if "ayushman" in text or "pm-jay" in text or "pmjay" in text:
        return "Ayushman Bharat (PM-JAY)"
    if "cghs" in text:
        return "CGHS"
    if "esis" in text or "esic" in text:
        return "ESIC"
    return "Health Insurance Policy"


def _explain_mock(policy_text: str, scheme_name: str, mode: str) -> dict:
    text = policy_text.lower()

    covered = [
        "In-patient hospitalization expenses (usually 24+ hours admission, as per plan terms).",
        "Doctor/surgeon fees, ICU charges, and diagnostic tests linked to hospitalization.",
    ]
    excluded = [
        "Non-medical charges like registration fees, toiletries, and admin costs.",
        "Cosmetic or experimental procedures not listed in the policy.",
    ]
    claim_steps = [
        "Check if the hospital is in the empanelled or network list before admission.",
        "Keep your ID proof, policy/scheme card, and doctor's advice ready.",
        "Ask the hospital insurance desk for cashless pre-authorization, or keep original bills for reimbursement.",
    ]

    if "ayushman" in text or "pm-jay" in text or "pmjay" in text:
        covered.insert(0, "Cashless secondary and tertiary hospitalization at empanelled Ayushman Bharat hospitals.")
        claim_steps[1] = "Take your Ayushman Card / Aadhaar ID to the Ayushman Mitra desk at an empanelled hospital."

    if "cghs" in text:
        covered.insert(0, "OPD visits, wellness centre medicines, and approved referrals for CGHS beneficiaries.")
        claim_steps[1] = "Carry your valid CGHS card and referral letter if visiting an empanelled private hospital."

    if "daycare" in text or "day care" in text:
        covered.append("Listed daycare procedures that do not require a full 24-hour stay.")

    if "ambulance" in text:
        covered.append("Emergency ambulance charges up to the limit stated in the policy.")

    if "maternity" in text or "delivery" in text:
        covered.append("Maternity/delivery coverage (subject to any waiting period or sub-limit mentioned).")

    if "waiting period" in text or "pre-existing" in text:
        excluded.insert(0, "Pre-existing conditions may have a waiting period before coverage starts—check the exact months/years.")

    if "co-pay" in text or "copay" in text or "room rent" in text:
        excluded.insert(0, "Check co-pay percentage or room rent caps—exceeding the room limit can reduce your total claim.")

    if "opd" not in text and "cghs" not in text:
        excluded.append("Regular OPD consultations and standalone pharmacy bills, unless your plan explicitly includes OPD.")

    return {
        "scheme_name": scheme_name,
        "mode": mode,
        "summary": f"Plain-language breakdown for {scheme_name} (running in mock mode).",
        "covered": covered,
        "excluded": excluded,
        "claim_steps": claim_steps,
        "disclaimer": DISCLAIMER,
    }


def explain_policy(policy_text: str, custom_name: str = "", mode: str | None = None) -> dict:
    active_mode = (mode or os.getenv("AI_MODE", "mock")).strip().lower()
    scheme_name = detect_scheme_name(policy_text, custom_name)

    if active_mode == "mock":
        return _explain_mock(policy_text, scheme_name, active_mode)

    # Placeholder for real Gemini / Bedrock calls when API keys are configured later.
    # Falling back to mock keeps the app working if keys are missing during setup.
    if active_mode in ("gemini", "bedrock"):
        result = _explain_mock(policy_text, scheme_name, "mock-fallback")
        result["summary"] = (
            f"Plain-language breakdown for {scheme_name} "
            f"({active_mode} adapter not connected yet, using mock fallback)."
        )
        return result

    return _explain_mock(policy_text, scheme_name, "mock")
