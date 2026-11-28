import json
import os
import sqlite3
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from project import (CV_STYLES, LANGUAGE_NAMES, LANGUAGES, build_context,
                     build_profile_from_form, load_json, read_text,
                     render_page, translate_form, validate_username)

app = Flask(__name__, static_folder="assets", static_url_path="/assets")
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")
DATABASE = os.environ.get("PORTFOLIO_DB", "portfolio.db")

# Form fields that do not need translating: a new language starts with these.
FACT_FIELDS = ["email", "github", "linkedin", "website", "country", "timezone",
               "theme", "preset", "is_public"]
for _n in range(1, 4):
    FACT_FIELDS += [f"edu_start_{_n}", f"edu_end_{_n}", f"exp_start_{_n}",
                    f"exp_end_{_n}", f"lang_cefr_{_n}"]


# ---------- Database ----------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DATABASE) as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cv_profiles (
                user_id INTEGER NOT NULL REFERENCES users(id),
                lang TEXT NOT NULL,
                form TEXT NOT NULL,
                PRIMARY KEY (user_id, lang)
            );
            """
        )


# ---------- Helpers ----------

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def load_section(lang, name):
    """Return one section ('ui', 'site', 'cv') of a language file, gaps filled from English."""
    english = load_json("data/en.json").get(name, {})
    try:
        chosen = load_json(f"data/{lang}.json").get(name, {})
    except ValueError:
        chosen = {}
    return {**english, **chosen}


def get_forms(user_id):
    """Return {lang: saved form} for one user."""
    rows = get_db().execute(
        "SELECT lang, form FROM cv_profiles WHERE user_id = ?", (user_id,)
    ).fetchall()
    return {row["lang"]: json.loads(row["form"]) for row in rows}


def pick_form(forms, lang):
    """Return (form, language of that form): the asked language, else English, else any."""
    if lang in forms:
        return forms[lang], lang
    if "en" in forms:
        return forms["en"], "en"
    first = next(iter(forms))
    return forms[first], first


def default_style(lang):
    """Persian CVs use the sidebar layout, the other languages the formal one."""
    return "sidebar" if lang == "fa" else "classic"


def fill_gaps(form, forms, lang):
    """Use another saved version's value for any field left empty in this form.

    Returns (merged form, True if something was filled in).
    """
    others = [forms[code] for code in ("en", *forms) if code in forms and code != lang]
    merged = dict(form)
    keys = {key for other in others for key in other}
    for key in keys - {"lang"}:
        if not (merged.get(key) or "").strip():
            for other in others:
                if (other.get(key) or "").strip():
                    merged[key] = other[key]
                    break
    return merged, merged != form


def requested_lang(forms):
    asked = request.args.get("lang")
    if asked in LANGUAGES:
        return asked
    return "en" if "en" in forms else next(iter(forms))


def render_user_page(form, lang, template="page.html", extra=None):
    """Build and render a page or CV for one saved form, with labels in lang."""
    user_profile, content = build_profile_from_form(form)
    base = load_json("data/profile.json")
    profile = {**base, **user_profile}
    texts = {"ui": load_section(lang, "ui"), "content": content}
    themes = load_json("data/themes.json")

    context = build_context(
        profile, texts, themes,
        form.get("preset") or "career",
        form.get("theme") or None,
        lang,
    )
    context["cv_css"] = read_text("assets/cv.css")
    context.update(extra or {})
    return render_page(context, template=template)


def build_toolbar(username, forms, lang, style, is_owner, cv_view):
    """Links and texts for the bar above a page or CV."""
    cv = load_section(lang, "cv")
    page_args = {"username": username}
    return {
        "cv": cv,
        "lang": lang,
        "style": style,
        "cv_view": cv_view,
        "note": "" if lang in forms else cv.get("fallback_note", ""),
        "langs": [
            {
                "code": code,
                "name": LANGUAGE_NAMES[code],
                "active": code == lang,
                "has": code in forms,
                "url": (url_for("cv_page", lang=code, **page_args)
                        if cv_view else url_for("public_page", lang=code, **page_args)),
            }
            for code in LANGUAGES
        ],
        "styles": [
            {
                "code": code,
                "active": code == style,
                "label": cv.get(code, code),
                "hint": cv.get(f"{code}_hint", ""),
                "url": url_for("cv_page", lang=lang, style=code, **page_args),
            }
            for code in CV_STYLES
        ],
        "cv_action": url_for("cv_page", **page_args),
        "page_url": url_for("public_page", lang=lang, **page_args),
        "edit_url": (url_for("edit", lang=pick_form(forms, lang)[1])
                     if is_owner else None),
    }


def find_visible_forms(username):
    """Return (user row, forms, is_owner) or abort(404) if nothing may be shown."""
    owner = get_db().execute(
        "SELECT id FROM users WHERE username = ?", (username,)
    ).fetchone()
    if owner is None:
        abort(404)
    forms = get_forms(owner["id"])
    is_owner = session.get("user_id") == owner["id"]
    if not forms and is_owner:
        flash("Fill in and save your profile first")
        abort(redirect(url_for("edit")))
    is_public = any(form.get("is_public") for form in forms.values())
    if not forms or (not is_public and not is_owner):
        abort(404)
    return owner, forms, is_owner


# ---------- Site language ----------

@app.context_processor
def inject_site():
    lang = session.get("site_lang")
    if lang not in LANGUAGES:
        lang = "en"
    return {
        "t": load_section(lang, "site"),
        "site_lang": lang,
        "site_dir": "rtl" if lang == "fa" else "ltr",
        "site_languages": LANGUAGES,
    }


@app.route("/lang/<code>")
def set_language(code):
    if code in LANGUAGES:
        session["site_lang"] = code
    target = request.args.get("next", "/")
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        target = "/"
    return redirect(target)


# ---------- Routes ----------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""
        if not validate_username(username):
            flash("Username: 3-20 characters, only a-z, 0-9 and _")
        elif not password:
            flash("Password is required")
        else:
            db = get_db()
            try:
                cursor = db.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
                db.commit()
            except sqlite3.IntegrityError:
                flash("That username is taken")
            else:
                session["user_id"] = cursor.lastrowid
                session["username"] = username
                return redirect(url_for("edit"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""
        user = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("edit"))
        flash("Wrong username or password")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/edit", methods=["GET", "POST"])
@login_required
def edit():
    db = get_db()
    forms = get_forms(session["user_id"])
    lang = request.form.get("lang") if request.method == "POST" else request.args.get("lang")
    if lang not in LANGUAGES:
        lang = next(iter(forms), "en")

    # Another saved version of the profile, shown as a hint while translating.
    other_langs = [code for code in forms if code != lang]
    ref = forms[other_langs[0]] if other_langs else {}
    if "en" in forms and lang != "en":
        ref = forms["en"]

    if request.method == "POST":
        form = request.form.to_dict()
        form["lang"] = lang
        try:
            render_user_page(form, lang)
        except ValueError as error:
            flash(str(error))
            saved = form
        else:
            db.execute(
                "INSERT INTO cv_profiles (user_id, lang, form) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id, lang) DO UPDATE SET form = excluded.form",
                (session["user_id"], lang, json.dumps(form)),
            )
            db.commit()
            flash("Saved")
            return redirect(url_for("edit", lang=lang))
    elif lang in forms:
        saved = forms[lang]
    else:
        # First time in this language: start from the facts that do not need translating.
        saved = {key: ref[key] for key in FACT_FIELDS if key in ref}

    # "Translate from ..." button: fill the form with a machine-translated draft (not saved yet).
    source = request.args.get("translate_from")
    if request.method == "GET" and source in forms and source != lang:
        try:
            draft = translate_form(forms[source], source, lang)
        except ValueError as error:
            flash(str(error))
        else:
            saved = {**saved, **draft}
            flash(f"Draft translated from {LANGUAGE_NAMES[source]}. "
                  "Please review it, then press Save.")

    themes = load_json("data/themes.json")
    return render_template(
        "edit.html", form=saved, ref=ref, themes=themes, lang=lang,
        languages=LANGUAGES, names=LANGUAGE_NAMES, saved_langs=set(forms),
    )


@app.route("/u/<username>")
def public_page(username):
    owner, forms, is_owner = find_visible_forms(username)
    lang = requested_lang(forms)
    form, _ = pick_form(forms, lang)
    form, filled = fill_gaps(form, forms, lang)
    toolbar = build_toolbar(username, forms, lang, default_style(lang), is_owner, False)
    if filled:
        toolbar["note"] = toolbar["cv"].get("fallback_note", "")
    try:
        return render_user_page(form, lang, "page.html", {"toolbar": toolbar})
    except ValueError as error:
        return f"Could not build this page: {error}", 400


@app.route("/u/<username>/cv")
def cv_page(username):
    owner, forms, is_owner = find_visible_forms(username)
    lang = requested_lang(forms)
    style = request.args.get("style")
    if style not in CV_STYLES:
        style = default_style(lang)
    form, _ = pick_form(forms, lang)
    form, filled = fill_gaps(form, forms, lang)
    toolbar = build_toolbar(username, forms, lang, style, is_owner, True)
    if filled:
        toolbar["note"] = toolbar["cv"].get("fallback_note", "")
    try:
        return render_user_page(form, lang, f"cv_{style}.html", {"toolbar": toolbar})
    except ValueError as error:
        return f"Could not build this CV: {error}", 400


init_db()
