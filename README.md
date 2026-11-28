    # Portfolio Generator Website
    #### Video Demo:  <https://youtu.be/VNg4K0McOco>
    #### Description: # Portfolio Generator

## Why I built it
Most résumé builders do not produce a CV in several languages. I needed one for English, Persian, French and Spanish, so I built a site where you enter your data once and export it in any of them.

## What the functions in project.py do

### Validation
- "validate_hex": checks theme colours.
- "validate_cefr_level": checks language levels (A1-C2).
- "validate_username": checks usernames.


### Data cleaning
- "is_empty" and "remove_empty_sections": hide sections with no content.
- "split_list": turns "Excel, SQL" into a list, including the Persian comma.
- "build_items" and "build_profile_from_form": convert web-form fields into a structured profile and its texts.


### Profile and theme
- "get_location": reads the optional location.
- "get_theme" and "build_css_variables": turn a theme from themes.json into CSS variables.
- "build_section_order": returns the section list for the "career" or "academic" preset.


### Languages
- "find_missing_translations": reports keys a language file lacks; English fills the gaps.


### Dates
- "gregorian_to_jalali", "parse_year_month", "to_local_digits", "format_date" and "format_period": produce text like "January 2023 - Present". Persian output uses Jalali months and Persian digits.


### CV content
- "build_entries": joins dates with texts for education and experience, and skips rows with no text.


### Translation
- "translate_text": tries each provider in order and raises an error if all fail.
- "translate_with_google": uses the deep-translator package.
- "translate_with_mymemory": calls MyMemory's free API.
- "translate_form": translates only free-text fields, never names, dates or contacts.


### Files and rendering
- "load_json" and "read_text": read data files.
- "build_context": collects everything a template needs.
- "render_page": renders a Jinja2 template to HTML.


### Entry point
- "parse_args": handles "--lang", "--preset" and "--out".
- "main": loads data, builds the page and copies assets to the output folder.


## Tools
- Python 3, Jinja2 (templates with automatic HTML escaping), Flask (accounts, editing, public pages, CV routes), SQLite (users and one profile per language), Werkzeug (password hashing).
- CSS with variables and logical properties, so right-to-left Persian works without separate styles. The print stylesheet gives A4 PDF output.
- deep-translator and MyMemory for draft translation.
- pytest for testing, GitHub Codespaces for development.


## Testing
I wrote 72 pytest tests covering every helper function, including edge cases:

- "pytest.mark.parametrize" runs one test across many inputs, such as invalid hex colours, dates in all four languages and Jalali conversions.
- "pytest.raises" checks errors for unknown presets, bad JSON and unsupported languages.
- "tmp_path" provides temporary files and "monkeypatch" replaces network calls.

The translation tests use fake providers, so they pass without internet. I also checked the Flask routes manually in all four languages and tested the PDF output.
