# 🌐 Portfolio Generator

A multilingual portfolio and CV builder. Enter your data once and export a personal website or a print-ready CV in **English, Persian, French or Spanish**.

> Final project for **CS50P**.

## 💡 Why I Built It

Most résumé builders do not produce a CV in several languages. I needed one for English, Persian, French and Spanish, so I built a site where you enter your data once and export it in any of them.

## ✨ Features

- 🌍 **Four languages**: English, Persian, French, Spanish, with full right-to-left support for Persian
- 🎨 **Themes**: customizable colors through CSS variables
- 📄 **Two CV templates** (classic and sidebar) with an A4 print stylesheet for PDF output
- 🗂️ **Career and academic presets** that control which sections appear and in what order
- 🔐 **User accounts**: register, log in, edit your profile, one profile per language
- 🈯 **Draft translation** of free-text fields (never names, dates or contacts)
- 📅 **Jalali (Persian) calendar** and Persian digits for Persian output
- ⌨️ **Command-line mode** for generating a static site without the web app
- ✅ **72 automated tests** with pytest

## 🛠️ Tech Stack

![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=flat&logo=flask&logoColor=white)
![Jinja](https://img.shields.io/badge/Jinja2-B41717?style=flat&logo=jinja&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat&logo=sqlite&logoColor=white)
![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=flat&logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?style=flat&logo=css3&logoColor=white)
![Pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat&logo=pytest&logoColor=white)

- **Backend:** Python 3, Flask (accounts, editing, public pages, CV routes), Werkzeug (password hashing)
- **Templates:** Jinja2 with automatic HTML escaping
- **Database:** SQLite (users and one profile per language)
- **Styling:** CSS variables and logical properties, so right-to-left Persian works without separate styles
- **Translation:** deep-translator and the MyMemory free API
- **Testing:** pytest

## ▶️ Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Sardar-UI/portfolio-generator.git
cd portfolio-generator
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the web app

```bash
flask run
```

Then open the address shown in the terminal.

### Or generate a static site from the command line

```bash
python project.py --lang en --preset career --out site
```

| Option | Description |
|---|---|
| `--lang` | Output language (`en`, `fa`, `fr`, `es`) |
| `--preset` | Section preset (`career` or `academic`) |
| `--out` | Output folder (default: `site`) |

Run `python project.py --help` for the full list.

To use your own data, edit `data/profile.json` and the `content` block in `data/<lang>.json`.

### Run the tests

```bash
python -m pytest
```

## 📁 Project Structure

```
portfolio-generator/
├── app.py              # Flask app: accounts, editing, public pages, CV routes
├── project.py          # Core logic and command-line generator
├── test_project.py     # pytest test suite
├── requirements.txt    # Python dependencies
├── data/               # Translations (en, es, fa, fr), themes and profile template
├── templates/          # Jinja2 templates (pages, CV layouts, auth)
└── assets/             # CSS (app, page, CV)
```

## 🧩 What the Functions in `project.py` Do

**Validation**
- `validate_hex` checks theme colors, `validate_cefr_level` checks language levels (A1-C2), `validate_username` checks usernames.

**Data cleaning**
- `is_empty` and `remove_empty_sections` hide sections with no content.
- `split_list` turns "Excel, SQL" into a list, including the Persian comma.
- `build_items` and `build_profile_from_form` convert web-form fields into a structured profile.

**Profile and theme**
- `get_location`, `get_theme`, `build_css_variables` and `build_section_order` handle location, themes and the section list for each preset.

**Languages**
- `find_missing_translations` reports keys a language file lacks; English fills the gaps.

**Dates**
- `gregorian_to_jalali`, `parse_year_month`, `to_local_digits`, `format_date` and `format_period` produce text like "January 2023 - Present". Persian output uses Jalali months and Persian digits.

**CV content**
- `build_entries` joins dates with texts for education and experience, skipping rows with no text.

**Translation**
- `translate_text` tries each provider in order and raises an error if all fail, using `translate_with_google` (deep-translator) and `translate_with_mymemory`.
- `translate_form` translates only free-text fields, never names, dates or contacts.

**Files and rendering**
- `load_json`, `read_text`, `build_context` and `render_page` load data and render Jinja2 templates to HTML.

**Entry point**
- `parse_args` handles `--lang`, `--preset` and `--out`; `main` builds the page and copies assets to the output folder.

## 🧪 Testing

72 pytest tests cover every helper function, including edge cases:

- `pytest.mark.parametrize` runs one test across many inputs, such as invalid hex colors, dates in all four languages and Jalali conversions.
- `pytest.raises` checks errors for unknown presets, bad JSON and unsupported languages.
- `tmp_path` provides temporary files and `monkeypatch` replaces network calls.

The translation tests use fake providers, so they pass without internet.

## 👤 Author

**Sardar** · [LinkedIn](https://www.linkedin.com/in/sardar-satlikh-mohammadi) · [GitHub](https://github.com/Sardar-UI)
