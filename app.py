import os
from functools import wraps
from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from ai_service import DISCLAIMER, explain_policy
from db import (
    create_user,
    delete_query,
    get_query_by_id,
    get_recent_queries,
    get_user_by_email,
    get_user_by_id,
    init_db,
    save_policy_query,
)
from doctor_guide_data import SPECIALIST_GUIDES, match_doctor_guide
from schemes_data import get_all_schemes, get_grouped_schemes, get_scheme_by_slug, search_schemes

load_dotenv()


def _is_safe_next_url(target: str | None) -> bool:
    return bool(target and target.startswith("/") and not target.startswith("//"))


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config["DATABASE_PATH"] = os.getenv("DATABASE_PATH", "docpath.db")
    app.config["AI_MODE"] = os.getenv("AI_MODE", "mock")
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key-change-later")

    if test_config:
        app.config.update(test_config)

    init_db(app.config["DATABASE_PATH"])

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
        else:
            g.user = get_user_by_id(app.config["DATABASE_PATH"], user_id)
            if g.user is None:
                session.pop("user_id", None)

    @app.context_processor
    def inject_globals():
        return {
            "current_user": g.get("user"),
            "disclaimer": DISCLAIMER,
            "ai_mode": app.config["AI_MODE"],
        }

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                next_url = request.full_path if request.query_string else request.path
                return redirect(url_for("login", next=next_url))
            return view(*args, **kwargs)

        return wrapped

    @app.route("/", methods=["GET"])
    def home():
        schemes = get_all_schemes()
        grouped_schemes = get_grouped_schemes()
        recent_queries = []
        if g.user:
            recent_queries = get_recent_queries(
                app.config["DATABASE_PATH"],
                user_id=g.user["id"],
                limit=6,
            )
        return render_template(
            "index.html",
            schemes=schemes,
            grouped_schemes=grouped_schemes,
            recent_queries=recent_queries,
        )

    @app.route("/login", methods=["GET", "POST"])
    def login():
        next_url = request.args.get("next") or request.form.get("next") or ""
        error = None
        email = ""

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            user = get_user_by_email(app.config["DATABASE_PATH"], email)
            if not user or not check_password_hash(user["password_hash"], password):
                error = "Invalid email or password."
            else:
                session.clear()
                session["user_id"] = user["id"]
                if _is_safe_next_url(next_url):
                    return redirect(next_url)
                return redirect(url_for("home"))

        return render_template("login.html", error=error, email=email, next_url=next_url)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        next_url = request.args.get("next") or request.form.get("next") or ""
        error = None
        name = ""
        email = ""

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if not name or not email or not password:
                error = "Name, email, and password are required."
            elif len(password) < 6:
                error = "Password must be at least 6 characters."
            elif get_user_by_email(app.config["DATABASE_PATH"], email):
                error = "An account with this email already exists."
            else:
                user_id = create_user(
                    app.config["DATABASE_PATH"],
                    name=name,
                    email=email,
                    password_hash=generate_password_hash(password),
                )
                session.clear()
                session["user_id"] = user_id
                if _is_safe_next_url(next_url):
                    return redirect(next_url)
                return redirect(url_for("home"))

        return render_template(
            "register.html",
            error=error,
            name=name,
            email=email,
            next_url=next_url,
        )

    @app.route("/logout", methods=["POST", "GET"])
    def logout():
        session.clear()
        return redirect(url_for("home"))

    @app.route("/search", methods=["GET"])
    @login_required
    def search():
        selected_slug = request.args.get("scheme", "").strip()
        if selected_slug:
            return redirect(url_for("scheme_detail", slug=selected_slug))

        query = request.args.get("q", "").strip()
        if not query:
            return redirect(url_for("home"))

        matches = search_schemes(query)
        if len(matches) == 1:
            return redirect(url_for("scheme_detail", slug=matches[0]["slug"]))

        return render_template(
            "search_results.html",
            query=query,
            matches=matches,
            schemes=get_all_schemes(),
            grouped_schemes=get_grouped_schemes(),
            show_disclaimer_popup=True,
        )

    @app.route("/scheme/<slug>", methods=["GET"])
    @login_required
    def scheme_detail(slug: str):
        scheme = get_scheme_by_slug(slug)
        if not scheme:
            abort(404)

        return render_template(
            "scheme_detail.html",
            scheme=scheme,
            schemes=get_all_schemes(),
            grouped_schemes=get_grouped_schemes(),
            show_disclaimer_popup=True,
        )

    @app.route("/analyze", methods=["GET", "POST"])
    @login_required
    def analyze():
        db_path = app.config["DATABASE_PATH"]
        ai_mode = app.config["AI_MODE"]
        scheme_name = ""
        policy_text = ""
        error = None

        if request.method == "POST":
            scheme_name = request.form.get("scheme_name", "").strip()
            policy_text = request.form.get("policy_text", "").strip()

            if not policy_text:
                error = "Please paste some policy or scheme text first."
            else:
                result = explain_policy(policy_text, custom_name=scheme_name, mode=ai_mode)
                query_id = save_policy_query(
                    db_path=db_path,
                    scheme_name=result["scheme_name"],
                    policy_text=policy_text,
                    result=result,
                    ai_mode=result["mode"],
                    user_id=g.user["id"],
                )
                return redirect(url_for("view_result", query_id=query_id))

        recent_queries = get_recent_queries(db_path, user_id=g.user["id"], limit=8)
        return render_template(
            "analyze.html",
            scheme_name=scheme_name,
            policy_text=policy_text,
            error=error,
            recent_queries=recent_queries,
        )

    @app.route("/result/<int:query_id>", methods=["GET"])
    @login_required
    def view_result(query_id: int):
        saved = get_query_by_id(
            app.config["DATABASE_PATH"],
            query_id,
            user_id=g.user["id"],
        )
        if not saved:
            abort(404)

        return render_template(
            "result_detail.html",
            item=saved,
            show_disclaimer_popup=True,
        )

    @app.route("/history/<int:query_id>/delete", methods=["POST"])
    @login_required
    def remove_history(query_id: int):
        delete_query(app.config["DATABASE_PATH"], query_id, user_id=g.user["id"])
        next_page = request.form.get("next")
        if _is_safe_next_url(next_page):
            return redirect(next_page)
        return redirect(url_for("home"))

    @app.route("/doctor-guide", methods=["GET", "POST"])
    @login_required
    def doctor_guide():
        symptom_text = request.args.get("q", "").strip()
        suggestion = None

        if request.method == "POST":
            symptom_text = request.form.get("symptoms", "").strip()

        if symptom_text:
            suggestion = match_doctor_guide(symptom_text)

        return render_template(
            "doctor_guide.html",
            symptom_text=symptom_text,
            suggestion=suggestion,
            specialists=SPECIALIST_GUIDES,
            show_disclaimer_popup=bool(suggestion),
        )

    @app.route("/hospitals", methods=["GET"])
    @login_required
    def hospitals():
        city = request.args.get("city", "").strip()
        specialist = request.args.get("specialist", "").strip()
        sample_hospitals = []
        if city:
            dept_label = f"{specialist} & General Care" if specialist else "Emergency & OPD"
            sample_hospitals = [
                {
                    "name": f"{city.title()} Civil / District Government Hospital",
                    "type": f"Government Hospital · {dept_label}",
                    "note": "Placeholder preview — live hospital listings will connect via Google Places API.",
                },
                {
                    "name": f"{city.title()} Multi-Specialty Empanelled Centre",
                    "type": f"Empanelled Private Hospital · {dept_label}",
                    "note": "Placeholder preview — verify scheme empanelment directly with the hospital desk.",
                },
            ]

        return render_template(
            "hospitals.html",
            city=city,
            specialist=specialist,
            hospitals=sample_hospitals,
            show_disclaimer_popup=bool(city),
        )

    @app.route("/api/schemes", methods=["GET"])
    def api_schemes():
        q = request.args.get("q", "").strip()
        items = search_schemes(q) if q else get_all_schemes()
        return jsonify({"items": items}), 200

    @app.route("/api/explain-policy", methods=["POST"])
    def api_explain_policy():
        data = request.get_json(silent=True) or {}
        policy_text = str(data.get("policy_text", "")).strip()
        scheme_name = str(data.get("scheme_name", "")).strip()

        if not policy_text:
            return jsonify({"error": "policy_text is required", "disclaimer": DISCLAIMER}), 400

        result = explain_policy(policy_text, custom_name=scheme_name, mode=app.config["AI_MODE"])
        user_id = g.user["id"] if g.user else None
        query_id = save_policy_query(
            db_path=app.config["DATABASE_PATH"],
            scheme_name=result["scheme_name"],
            policy_text=policy_text,
            result=result,
            ai_mode=result["mode"],
            user_id=user_id,
        )
        result["id"] = query_id
        return jsonify(result), 200

    @app.route("/api/history", methods=["GET"])
    def api_history():
        user_id = g.user["id"] if g.user else None
        queries = get_recent_queries(app.config["DATABASE_PATH"], user_id=user_id, limit=10)
        return jsonify({"items": queries}), 200

    @app.route("/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "service": "docpath",
            "ai_mode": app.config["AI_MODE"],
        }), 200

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
