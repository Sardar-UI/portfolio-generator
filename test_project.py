import pytest
import io
import sys
import types
from project import validate_hex, validate_cefr_level, remove_empty_sections, is_empty, get_location, find_missing_translations
from project import get_theme, build_css_variables, load_json, validate_username, split_list, build_items, build_profile_from_form, build_context
from project import build_section_order, translate_form, translate_text, translate_with_google, translate_with_mymemory


def test_validate_hex_valid():
    assert validate_hex("#8b7bff") is True
    assert validate_hex("#FFFFFF") is True

def test_validate_hex_wrong_format():
    assert validate_hex("8b7bff") is False      # بدون #
    assert validate_hex("#8b7bf") is False      # کوتاه
    assert validate_hex("#8b7bffa") is False    # بلند
    assert validate_hex("gggggg") is False      # نویسه نامعتبر
    assert validate_hex("") is False


def test_validate_hex_not_a_string():
    assert validate_hex(None) is False
    assert validate_hex(123456) is False


def test_validate_cefr_level_valid():
    assert validate_cefr_level("B1") is True
    assert validate_cefr_level("B2") is True
    assert validate_cefr_level("C1") is True
    assert validate_cefr_level("C2") is True
    assert validate_cefr_level("A1") is True
    assert validate_cefr_level("A2") is True


def test_validate_cefr_level_invalid():
    assert validate_cefr_level("") is False
    assert validate_cefr_level("D1") is False
    assert validate_cefr_level(None) is False
    assert validate_cefr_level("B3") is False
    assert validate_cefr_level("b2") is False


def test_remove_empty_sections_keep_filled():
    data = {"about": "Hello", "education": [{"id": "edu-1"}]}
    assert remove_empty_sections(data, ["about", "education"]) == ["about", "education"]


def test_remove_empty_sections_removes_missing_and_empty():
    data = {"about": "", "experience": [], "skills": None, "research":{}}
    assert remove_empty_sections(data, ["about", "experience", "skills", "research", "contact"]) == []


def test_remove_empty_sections_nested_empty_dict():
    data = {"contact": {"E-mail": "", "Github": ""}}
    assert remove_empty_sections(data, ["contact"]) == []


def test_remove_empty_sections_keeps_order():
    data = {"contact": {"E-mail": "example@.com"}, "about": "Hi"}
    assert remove_empty_sections(data, ["about", "experience", "contact"]) == ["about", "contact"]


def test_is_empty():
    assert is_empty(None) is True
    assert is_empty("   ") is True
    assert is_empty("Hello") is False
    assert is_empty({"E-mail": "", "Github": ""}) is True
    assert is_empty(0) is False


def test_get_location_missing():
    assert get_location({}) is None


def test_get_location_empty_strings():
    assert get_location({"location": {"country": "   ", "timezone": ""}}) is None


def test_get_location_whitespace_only():
    assert get_location({"location": {"country": "  ", "timezone": ""}}) is None


@pytest.mark.parametrize("country, timezone", [
    ("Iran", "UTC+03:30"),
    ("United Kingdom", "UTC+00:00"),
    ("United States", "UTC-05:00"),
    ("United Arab Emirates", "UTC+04:00"),
    ("India", "UTC+5:30"),
    ("Japan", "UTC+09:00"),
    ("Australia", "UTC+10:00"),
])
def test_get_location_parametrize(country, timezone):
    profile = {"location": {"country": country, "timezone": timezone}}
    assert get_location(profile) == {"country": country, "timezone": timezone}


def test_find_missing_translations_none_missing():
    profile = {"education": [{"id": "edu-1"}], "experience": [{"id": "exp-1"}]}
    texts = {"education": {"edu-1": {}}, "experience": {"exp-1": {}}}
    assert find_missing_translations(profile, texts) == []


def test_find_missing_translations_one_missing():
    profile = {"education": [{"id": "edu-1"}, {"id": "edu-2"}], "experience": []}
    texts = {"education": {"edu-1": {}}, "experience": {}}
    assert find_missing_translations(profile, texts) == ["edu-2"]


def test_find_missing_translations_whole_section_missing():
    profile = {"education": [{"id": "edu-1"}], "experience": [{"id": "exp-1"}]}
    texts = {"education": {"edu-1": {}}}
    assert find_missing_translations(profile, texts) == ["exp-1"]


def test_find_missing_translations_empty_profile():
    assert find_missing_translations({}, {}) == []


def test_find_missing_translations_keeps_order():
    profile = {"education": [{"id": "edu-2"}, {"id": "edu-1"}], "experience": [{"id": "exp-1"}]}
    assert find_missing_translations(profile, {}) == ["edu-2", "edu-1", "exp-1"]


def test_get_theme_found():
    themes = {"matte-black": {"bg": "#111111"}}
    assert get_theme("matte-black", themes) == {"bg": "#111111"}


def test_get_theme_unknown():
    with pytest.raises(ValueError):
        get_theme("nope", {"matte-black": {"bg": "#111111"}})


def test_build_css_variables():
    theme = {"bg": "#111111", "text": "#eeeeee"}
    assert build_css_variables(theme) == ":root {\n  --bg: #111111;\n  --text: #eeeeee;\n}"


def test_build_css_variables_invalid_color():
    with pytest.raises(ValueError):
        build_css_variables({"bg": "red"})


def test_build_css_variables_rejects_short_hex():
    with pytest.raises(ValueError):
        build_css_variables({"bg": "#fff"})


def test_validate_username():
    assert validate_username("jane_doe") is True
    assert validate_username("ab") is False
    assert validate_username("Jane") is False
    assert validate_username("a b c") is False
    assert validate_username(None) is False


def test_split_list():
    assert split_list("Python, SQL\nExcel, ") == ["Python", "SQL", "Excel"]
    assert split_list("") == []
    assert split_list(None) == []


def test_build_items():
    form = {"edu_title_1": " BSc ", "edu_institution_1": "Uni", "edu_title_3": "MSc"}
    items = build_items(form, "edu", ("title", "institution"))
    assert items == [
        {"title": "BSc", "institution": "Uni"},
        {"title": "MSc", "institution": ""},
    ]


def test_build_profile_from_form():
    form = {
        "name": " Jane Doe ", "email": "jane@example.com",
        "edu_title_1": "BSc", "edu_institution_1": "Uni", "edu_start_1": "2018-09",
        "lang_code_1": "English", "lang_cefr_1": "C1",
        "technical": "Python, SQL",
    }
    profile, content = build_profile_from_form(form)
    assert content["name"] == "Jane Doe"
    assert profile["contact"]["email"] == "jane@example.com"
    assert profile["education"] == [{"id": "edu-1", "start": "2018-09", "end": None}]
    assert content["education"]["edu-1"]["title"] == "BSc"
    assert profile["languages"] == [{"code": "English", "cefr": "C1"}]
    assert content["skills"]["technical"] == ["Python", "SQL"]
    assert profile["experience"] == []


def test_build_profile_from_form_needs_name():
    with pytest.raises(ValueError):
        build_profile_from_form({"name": "  "})


def test_build_profile_from_form_bad_level():
    with pytest.raises(ValueError):
        build_profile_from_form({"name": "Jane", "lang_code_1": "English"})


def test_build_context():
    profile = {"default_theme": "light", "sections": {"career": ["about", "contact"]}}
    texts = {"ui": {"about": "About"}, "content": {"about": "Hi"}}
    themes = {"light": {"bg": "#ffffff"}}
    context = build_context(profile, texts, themes, "career", None, "fa")
    assert context["sections"] == ["about"]
    assert context["rtl"] is True
    assert "--bg: #ffffff;" in context["css"]


PROFILE = {"sections": {"career": ["about", "experience", "contact"],
                        "academic": ["about", "research", "contact"]}}

def test_build_section_order():
    assert build_section_order(PROFILE, "career") == ["about", "experience", "contact"]

def test_build_section_order_unknown_preset():
    with pytest.raises(ValueError):
        build_section_order(PROFILE, "gaming")

def test_build_section_order_returns_copy():
    order = build_section_order(PROFILE, "career")
    order.append("extra")
    assert "extra" not in PROFILE["sections"]["career"]

def test_load_json_invalid(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(ValueError):
        load_json(str(bad))


# ---------- dates and CV helpers ----------

from project import (build_entries, build_section_order, format_date, format_period,
                     gregorian_to_jalali, parse_year_month)


@pytest.mark.parametrize("gregorian, jalali", [
    ((2024, 1, 15), (1402, 10, 25)),
    ((2025, 3, 21), (1404, 1, 1)),
    ((2023, 10, 1), (1402, 7, 9)),
])
def test_gregorian_to_jalali(gregorian, jalali):
    assert gregorian_to_jalali(*gregorian) == jalali


@pytest.mark.parametrize("text, expected", [
    ("2023-05", (2023, 5)),
    ("2023", (2023, None)),
    (" 2023-5 ", (2023, 5)),
    ("2023-13", None),
    ("May 2023", None),
    ("", None),
    (None, None),
])
def test_parse_year_month(text, expected):
    assert parse_year_month(text) == expected


@pytest.mark.parametrize("text, lang, expected", [
    ("2023-01", "en", "January 2023"),
    ("2023-01", "fr", "janvier 2023"),
    ("2023-01", "es", "enero 2023"),
    ("2024-01", "fa", "دی ۱۴۰۲"),
    ("1402-10", "fa", "دی ۱۴۰۲"),
    ("2025", "en", "2025"),
    ("soon", "en", "soon"),
])
def test_format_date(text, lang, expected):
    assert format_date(text, lang) == expected


def test_format_period_ongoing_uses_present_label():
    assert format_period("2023-01", None, "en", "Present") == "January 2023 – Present"


def test_format_period_persian_joiner():
    assert format_period("2022-10", "2023-10", "fa", "تاکنون") == "مهر ۱۴۰۱ تا مهر ۱۴۰۲"


def test_format_period_without_start_is_empty():
    assert format_period("", "2023-01", "en") == ""


def test_build_entries_joins_dates_and_texts():
    profile = {"education": [], "experience": [{"id": "exp-1", "start": "2023-01", "end": None}]}
    content = {"experience": {"exp-1": {"role": "Analyst", "organization": "Acme",
                                         "summary": "One\n- Two\n\nThree"}}}
    entry = build_entries(profile, content, "en", "Present")["experience"][0]
    assert entry["role"] == "Analyst"
    assert entry["period"] == "January 2023 – Present"
    assert entry["bullets"] == ["One", "Two", "Three"]


PROFILE = {"sections": {"career": ["about", "experience", "contact"],
                        "academic": ["about", "research", "contact"]}}


def test_build_section_order():
    assert build_section_order(PROFILE, "career") == ["about", "experience", "contact"]


def test_build_section_order_unknown_preset():
    with pytest.raises(ValueError):
        build_section_order(PROFILE, "gaming")


def test_build_section_order_returns_copy():
    order = build_section_order(PROFILE, "career")
    order.append("extra")
    assert "extra" not in PROFILE["sections"]["career"]


def test_load_json_invalid(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(ValueError):
        load_json(str(bad))


def test_split_list_persian_comma():
    assert split_list("اکسل، پایتون,SQL") == ["اکسل", "پایتون", "SQL"]


def test_translate_text_uses_first_working_provider():
    def broken(text, source, target):
        raise ValueError("down")

    def works(text, source, target):
        return f"{target}:{text}"

    assert translate_text("Hello", "en", "fr", providers=[broken, works]) == "fr:Hello"


def test_translate_text_all_providers_fail():
    def broken(text, source, target):
        raise ValueError("down")

    with pytest.raises(ValueError):
        translate_text("Hello", "en", "fr", providers=[broken])


def test_translate_text_empty_empty_result_and_same_language():
    def never(text, source, target):
        raise AssertionError("should not be called")

    assert translate_text("  ", "en", "fr", providers=[never]) == "  "
    assert translate_text("Hello", "en", "en", providers=[never]) == "Hello"
    with pytest.raises(ValueError):
        translate_text("Hello", "en", "fr", providers=[lambda t, s, g: ""])


def test_translate_text_unsupported_language():
    with pytest.raises(ValueError):
        translate_text("Hello", "en", "de")


def test_translate_form_only_translates_text_fields():
    form = {"name": "Jane Doe", "headline": "Analyst", "email": "jane@example.com",
            "exp_start_1": "2023-01", "exp_summary_1": "Did things", "about": ""}
    result = translate_form(form, "en", "fr", translate=lambda t, s, g: f"[{g}] {t}")
    assert result == {"headline": "[fr] Analyst", "exp_summary_1": "[fr] Did things"}


def test_translate_with_google_uses_deep_translator(monkeypatch):
    class FakeTranslator:
        def __init__(self, source, target):
            self.target = target

        def translate(self, text):
            return f"{self.target}-{text}"

    module = types.SimpleNamespace(GoogleTranslator=FakeTranslator)
    monkeypatch.setitem(sys.modules, "deep_translator", module)
    assert translate_with_google("Hi", "en", "es") == "es-Hi"


def test_translate_with_google_missing_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "deep_translator", None)
    with pytest.raises(ValueError):
        translate_with_google("Hi", "en", "es")


def test_translate_with_mymemory_translates_line_by_line(monkeypatch):
    def fake_urlopen(url, timeout=10):
        body = b'{"responseData": {"translatedText": "X"}}'
        return io.BytesIO(body)

    monkeypatch.setattr("project.urllib.request.urlopen", fake_urlopen)
    assert translate_with_mymemory("one\n\ntwo", "en", "fr") == "X\n\nX"


def test_translate_with_mymemory_network_error(monkeypatch):
    def broken(url, timeout=10):
        raise OSError("no internet")

    monkeypatch.setattr("project.urllib.request.urlopen", broken)
    with pytest.raises(ValueError):
        translate_with_mymemory("one", "en", "fr")
