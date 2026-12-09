import os
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# default to mock mode so the app runs without an API key
AI_MODE = os.getenv("AI_MODE", "mock")

DISCLAIMER = (
    "DocPath provides general information only. It is not a substitute for "
    "professional medical advice, diagnosis, or treatment, and does not suggest "
    "medicine doses. Please confirm policy terms with your insurer or official scheme portal."
)


def summarize_policy_mock(policy_text: str) -> dict:
    text = policy_text.lower()

    covered = [
        "In-patient hospitalization expenses (usually 24+ hours admission, as per plan terms).",
        "Doctor/surgeon fees, ICU charges, and tests linked to hospitalization.",
    ]
    excluded = [
        "Non-medical charges like registration fees, toiletries, and admin costs.",
        "Cosmetic or experimental treatments not included in the policy.",
    ]
    claim_steps = [
        "Check if the hospital is in the empanelled or network list before admission.",
        "Keep your ID proof, policy/scheme card, and doctor's advice ready.",
        "Ask the hospital insurance desk for cashless pre-authorization, or save original bills for reimbursement.",
    ]

    if "ayushman" in text or "pm-jay" in text:
        covered.insert(0, "Cashless secondary and tertiary hospitalization at empanelled Ayushman Bharat hospitals.")
        claim_steps[1] = "Take your Ayushman Card / Aadhaar ID to the Ayushman Mitra desk at an empanelled hospital."

    if "cghs" in text:
        covered.insert(0, "OPD visits, wellness centre medicines, and approved referrals for CGHS beneficiaries.")
        claim_steps[1] = "Carry your valid CGHS card and referral letter if visiting an empanelled private hospital."

    if "waiting period" in text or "pre-existing" in text:
        excluded.insert(0, "Pre-existing conditions may have a waiting period before coverage kicks in.")

    if "opd" not in text and "cghs" not in text:
        excluded.append("Regular OPD consultations and standalone pharmacy bills, unless your plan covers them.")

    return {
        "mode": AI_MODE,
        "summary": "Plain-language breakdown of your policy text (mock mode).",
        "covered": covered,
        "excluded": excluded,
        "claim_steps": claim_steps,
        "disclaimer": DISCLAIMER,
    }


@app.route("/", methods=["GET", "POST"])
def home():
    policy_text = ""
    result = None
    error = None

    if request.method == "POST":
        policy_text = request.form.get("policy_text", "").strip()
        if not policy_text:
            error = "Please paste some policy or scheme text first."
        else:
            result = summarize_policy_mock(policy_text)

    return render_template(
        "index.html",
        policy_text=policy_text,
        result=result,
        error=error,
        disclaimer=DISCLAIMER,
        ai_mode=AI_MODE,
    )


@app.route("/api/explain-policy", methods=["POST"])
def api_explain_policy():
    data = request.get_json(silent=True) or {}
    policy_text = str(data.get("policy_text", "")).strip()

    if not policy_text:
        return jsonify({"error": "policy_text is required", "disclaimer": DISCLAIMER}), 400

    return jsonify(summarize_policy_mock(policy_text)), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "docpath", "ai_mode": AI_MODE}), 200


if __name__ == "__main__":
    app.run(debug=True)
