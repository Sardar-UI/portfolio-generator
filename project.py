import re
import json
import argparse
import shutil
import sys
import urllib.parse
import urllib.request
import os

from jinja2 import Environment, FileSystemLoader


# ---------- Constants ----------

CEFR_LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}
LANGUAGES = ("en", "fa", "fr", "es")
LANGUAGE_NAMES = {"en": "English", "fa": "فارسی", "fr": "Français", "es": "Español"}
MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "fa": ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر",
           "آبان", "آذر", "دی", "بهمن", "اسفند"],
}
PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
CV_STYLES = ("classic", "sidebar")


# ---------- Validation ----------

def validate_hex(color):
    """Return True if color looks like #rrggbb, otherwise False."""
    if not isinstance(color, str):
        return False
    return re.fullmatch(r"#[0-9a-fA-F]{6}", color) is not None


def validate_cefr_level(level):
    """Return True if level is a valid CEFR level (A1 to C2), otherwise False."""
    if not isinstance(level, str):
        return False
    return level in CEFR_LEVELS


def validate_username(username):
    """Return True if username is 3-20 characters: a-z, 0-9 or underscore."""
    if not isinstance(username, str):
        return False
    return re.fullmatch(r"[a-z0-9_]{3,20}", username) is not None


# ---------- Content helpers ----------

def is_empty(value):
    """Return True if value has no real content."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, (list, tuple)):
        return len(value) == 0
    if isinstance(value, dict):
        return all(is_empty(v) for v in value.values())
    return False    # numbers, True,False, etc, count as content


def remove_empty_sections(data, sections):
    """Return the sections that have content, keeping the original order."""
    return [section for section in sections if not is_empty(data.get(section))]


def get_location(profile):
    location = profile.get("location") or {}
    country = location.get("country", "").strip()
    timezone = location.get("timezone", "").strip()
    if not country and not timezone:
        return None
    return {"country": country, "timezone": timezone}


def find_missing_translations(profile, texts):
    missing = []
    for section in ("education", "experience"):
        items = profile.get(section) or []
        existing = texts.get(section) or {}
        for item in items:
            if item["id"] not in existing:
                missing.append(item["id"])
    return missing


# ---------- Themes ----------

def get_theme(name, themes):
    """Return the theme called name, or raise ValueError if it doesn't exist."""
    if name in themes:
        return themes[name]
    raise ValueError(f"Unknown theme: {name}")


def build_css_variables(theme):
    """Turn a theme dict into a :root CSS block."""
    lines = []

    for key, value in theme.items():
        if not validate_hex(value):
            raise ValueError(f"Invalid color for {key}: {value}")

        lines.append(f"  --{key}: {value};")

    return ":root {\n" + "\n".join(lines) + "\n}"


# ---------- Sections ----------

def build_section_order(profile, preset):
    """Return the section list for preset ("career" or "academic").

    Reads profile["sections"]. Unknown preset -> ValueError.
    Must return a copy, not the original list.
    """
    presets = profile.get("sections") or {}
    if preset not in presets:
        raise ValueError(f"Unknown preset: {preset}")
    return list(presets[preset])


# ---------- Form input ----------

def split_list(text):
    """Split a comma or newline separated string into a clean list."""
    if not isinstance(text, str):
        return []
    parts = text.replace("\n", ",").replace("،", ",").split(",")
    return [part.strip() for part in parts if part.strip()]


def build_items(form, prefix, fields, count=3):
    """Collect numbered form rows (edu_title_1, edu_title_2, ...) into a list of dicts.

    Rows where every field is empty are skipped.
    """
    items = []
    for number in range(1, count + 1):
        row = {
            field: (form.get(f"{prefix}_{field}_{number}") or "").strip()
            for field in fields
        }
        if not is_empty(row):
            items.append(row)
    return items


def build_profile_from_form(form):
    """Turn submitted form data into (profile, content) dicts.

    Raises ValueError if the name is missing or a CEFR level is invalid.
    """
    name = (form.get("name") or "").strip()
    if not name:
        raise ValueError("Name is required")

    education = build_items(form, "edu", ("title", "institution", "start", "end"))
    experience = build_items(
        form, "exp", ("role", "organization", "start", "end", "summary")
    )
    languages = build_items(form, "lang", ("code", "cefr"))

    for row in languages:
        if not validate_cefr_level(row["cefr"]):
            raise ValueError(f"Invalid language level for {row['code'] or 'a language'}")

    def field(key):
        return (form.get(key) or "").strip()

    profile = {
        "contact": {
            "email": field("email"),
            "github": field("github"),
            "linkedin": field("linkedin"),
            "website": field("website"),
        },
        "location": {"country": field("country"), "timezone": field("timezone")},
        "languages": languages,
        "education": [
            {"id": f"edu-{number}", "start": row["start"], "end": row["end"] or None}
            for number, row in enumerate(education, start=1)
        ],
        "experience": [
            {"id": f"exp-{number}", "start": row["start"], "end": row["end"] or None}
            for number, row in enumerate(experience, start=1)
        ],
    }
    content = {
        "name": name,
        "headline": field("headline"),
        "about": field("about"),
        "education": {
            f"edu-{number}": {"title": row["title"], "institution": row["institution"]}
            for number, row in enumerate(education, start=1)
        },
        "experience": {
            f"exp-{number}": {
                "role": row["role"],
                "organization": row["organization"],
                "summary": row["summary"],
            }
            for number, row in enumerate(experience, start=1)
        },
        "skills": {
            "technical": split_list(form.get("technical")),
            "interpersonal": split_list(form.get("interpersonal")),
        },
    }
    return profile, content

# ---------- File input ----------

def load_json(path):
    """Read a JSON file and return its content as a dict.

    Missing file or invalid JSON -> ValueError that includes the file name.
    """
    try:
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        raise ValueError(f"File not found: {path}")
    except json.JSONDecodeError:
        raise ValueError(f"Invalid JSON in file: {path}")


# ---------- Command line ----------

def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Generate a portfolio website")
    parser.add_argument("--preset", choices=["career", "academic"], default="career")
    parser.add_argument("--theme", default=None)
    parser.add_argument("--lang", default="en")
    parser.add_argument("--out", default="site")
    return parser.parse_args(argv)


#---------- Rendering ----------

def gregorian_to_jalali(year, month, day):
    """Convert a Gregorian date to (jalali_year, jalali_month, jalali_day)."""
    offsets = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    shifted = year + 1 if month > 2 else year
    days = (355666 + 365 * year + (shifted + 3) // 4 - (shifted + 99) // 100
            + (shifted + 399) // 400 + day + offsets[month - 1])
    j_year = -1595 + 33 * (days // 12053)
    days %= 12053
    j_year += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        j_year += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return j_year, 1 + days // 31, 1 + days % 31
    return j_year, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def parse_year_month(text):
    """Return (year, month) from 'YYYY-MM' or (year, None) from 'YYYY'. None if invalid."""
    if not isinstance(text, str):
        return None
    match = re.fullmatch(r"\s*(\d{4})(?:-(\d{1,2}))?\s*", text)
    if match is None:
        return None
    year = int(match.group(1))
    month = int(match.group(2)) if match.group(2) else None
    if month is not None and not 1 <= month <= 12:
        return None
    return year, month


def to_local_digits(text, lang):
    """Use Persian digits for fa; leave other languages unchanged."""
    return text.translate(PERSIAN_DIGITS) if lang == "fa" else text


def format_date(text, lang="en"):
    """Turn '2023-05' into 'May 2023' (fa: Jalali month and Persian digits)."""
    parsed = parse_year_month(text)
    if parsed is None:
        return (text or "").strip()
    year, month = parsed
    if lang == "fa":
        if year < 1700:                       # already a Jalali year
            j_year, j_month = year, month
        else:
            j_year, j_month, _ = gregorian_to_jalali(year, month or 7, 15)
            if month is None:
                j_month = None
        label = f"{MONTHS['fa'][j_month - 1]} {j_year}" if j_month else f"{j_year}"
        return to_local_digits(label, "fa")
    if month is None:
        return str(year)
    return f"{MONTHS.get(lang, MONTHS['en'])[month - 1]} {year}"


def format_period(start, end, lang="en", present="Present"):
    """Return 'May 2023 – Present' style text. An empty end means ongoing."""
    first = format_date(start, lang)
    last = format_date(end, lang) if (end or "").strip() else present
    if not first:
        return ""
    joiner = " تا " if lang == "fa" else " – "
    return f"{first}{joiner}{last}"


def read_text(path):
    """Return a text file's content, or '' if it does not exist."""
    try:
        with open(path, encoding="utf-8") as file:
            return file.read()
    except FileNotFoundError:
        return ""


def build_entries(profile, content, lang="en", present="Present"):
    """Join dates (profile) with texts (content) for education and experience."""
    entries = {"education": [], "experience": []}
    for item in profile.get("education") or []:
        text = (content.get("education") or {}).get(item["id"], {})
        if is_empty(text):
            continue                      # dates without any text: nothing to show
        entries["education"].append({
            "title": text.get("title", ""),
            "institution": text.get("institution", ""),
            "period": format_period(item.get("start"), item.get("end"), lang, present),
        })
    for item in profile.get("experience") or []:
        text = (content.get("experience") or {}).get(item["id"], {})
        if is_empty(text):
            continue
        entries["experience"].append({
            "role": text.get("role", ""),
            "organization": text.get("organization", ""),
            "summary": text.get("summary", ""),
            "bullets": [line.strip(" -•") for line in text.get("summary", "").splitlines()
                        if line.strip(" -•")],
            "period": format_period(item.get("start"), item.get("end"), lang, present),
        })
    return entries


# ---------- Machine translation (draft only: the user reviews and saves) ----------

TEXT_FIELDS = ["headline", "about", "technical", "interpersonal"]
for _n in range(1, 4):
    TEXT_FIELDS += [f"edu_title_{_n}", f"edu_institution_{_n}", f"exp_role_{_n}",
                    f"exp_organization_{_n}", f"exp_summary_{_n}", f"lang_code_{_n}"]


def translate_with_google(text, source, target):
    """Google Translate through the deep-translator package (no API key)."""
    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        raise ValueError("deep-translator is not installed")
    try:
        return GoogleTranslator(source=source, target=target).translate(text)
    except Exception as error:               # the library raises many error types
        raise ValueError(f"Google translation failed: {error}")


def translate_with_mymemory(text, source, target):
    """MyMemory free API (no key). It accepts about 500 characters per request."""
    pieces = []
    for line in text.splitlines():
        if not line.strip():
            pieces.append("")
            continue
        query = urllib.parse.urlencode({"q": line[:500], "langpair": f"{source}|{target}"})
        url = f"https://api.mymemory.translated.net/get?{query}"
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.load(response)
            pieces.append(data["responseData"]["translatedText"])
        except (OSError, ValueError, KeyError) as error:
            raise ValueError(f"MyMemory translation failed: {error}")
    return "\n".join(pieces)


def translate_text(text, source, target, providers=None):
    """Translate text between two of our languages, trying each provider in order.

    Empty text, or source == target, is returned unchanged.
    Raises ValueError for an unknown language or when every provider fails.
    """
    if source not in LANGUAGES or target not in LANGUAGES:
        raise ValueError(f"Unsupported language: {source} -> {target}")
    if not isinstance(text, str) or not text.strip() or source == target:
        return text
    providers = providers or [translate_with_google, translate_with_mymemory]
    errors = []
    for provider in providers:
        try:
            result = provider(text, source, target)
        except ValueError as error:
            errors.append(str(error))
            continue
        if isinstance(result, str) and result.strip():
            return result.strip()
        errors.append("empty result")
    raise ValueError("Translation service unavailable (" + "; ".join(errors) + ")")


def translate_form(form, source, target, translate=translate_text):
    """Return the text fields of a saved form translated into target.

    Names, dates, contacts and levels are not translated (they are not text to translate).
    """
    translated = {}
    for key in TEXT_FIELDS:
        value = (form.get(key) or "").strip()
        if value:
            translated[key] = translate(value, source, target)
    return translated


def build_context(profile, texts, themes, preset="career", theme_name=None, lang="en"):
    """Build the dict that render_page needs. Raises ValueError for bad input."""
    theme_name = theme_name or profile.get("default_theme", "matte-black")
    css = build_css_variables(get_theme(theme_name, themes))
    content = texts.get("content", {})
    data = {**profile, **content}
    sections = remove_empty_sections(data, build_section_order(profile, preset))
    ui = texts.get("ui", {})
    return {
        "css": css,
        "page_css": read_text("assets/page.css"),
        "entries": build_entries(profile, content, lang, ui.get("present", "Present")),
        "ui": ui,
        "data": data,
        "profile": profile,
        "sections": sections,
        "lang": lang,
        "rtl": lang == "fa",
    }


def render_page(context, template_dir="templates", template="page.html"):
    """Render templates/<template> with context and return the HTML string."""
    env = Environment(loader=FileSystemLoader(template_dir), autoescape=True)
    return env.get_template(template).render(**context)


# ---------- Entry point ----------

def main():
    args = parse_args()
    try:
        profile = load_json("data/profile.json")
        texts = load_json(f"data/{args.lang}.json")
        themes = load_json("data/themes.json")

        context = build_context(
            profile, texts, themes, args.preset, args.theme, args.lang
        )
        for missing_id in find_missing_translations(profile, texts.get("content", {})):
            print(f"Warning: no {args.lang} text for {missing_id}", file=sys.stderr)
        html = render_page(context)
    except ValueError as error:
        sys.exit(f"Error: {error}")

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "index.html"), "w", encoding="utf-8") as file:
        file.write(html)
    shutil.copytree("assets", os.path.join(args.out, "assets"), dirs_exist_ok=True)
    print(f"Site written to {args.out}/index.html")


if __name__ == "__main__":
    main()
