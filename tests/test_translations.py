"""
Unit Tests for Multilingual Localization and Translations Parity.
Asserts that English, Hindi, Kannada, and Telugu translation files have 100% key parity
and that the translation helper gracefully handles missing keys and invalid languages.
"""

import os
import json
import pytest
from utils.translations import get_text, get_available_languages, get_language_code, get_language_name

TRANSLATIONS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "translations")
SUPPORTED_LANGS = ["en", "hi", "kn", "te"]

def test_translation_files_exist():
    for lang in SUPPORTED_LANGS:
        filepath = os.path.join(TRANSLATIONS_DIR, f"{lang}.json")
        assert os.path.exists(filepath), f"Translation file missing: {filepath}"

def test_translation_key_parity():
    """Assert that all 4 translation dictionaries contain exactly the same keys."""
    dicts = {}
    for lang in SUPPORTED_LANGS:
        filepath = os.path.join(TRANSLATIONS_DIR, f"{lang}.json")
        with open(filepath, "r", encoding="utf-8") as f:
            dicts[lang] = json.load(f)

    en_keys = set(dicts["en"].keys())
    assert len(en_keys) > 0, "English translation file is empty"

    for lang in ["hi", "kn", "te"]:
        lang_keys = set(dicts[lang].keys())
        missing_in_lang = en_keys - lang_keys
        extra_in_lang = lang_keys - en_keys

        assert not missing_in_lang, f"Keys in en.json missing from {lang}.json: {missing_in_lang}"
        assert not extra_in_lang, f"Extra keys in {lang}.json not in en.json: {extra_in_lang}"
        assert len(lang_keys) == len(en_keys), f"Key count mismatch between en ({len(en_keys)}) and {lang} ({len(lang_keys)})"

def test_get_text_fallback():
    # Valid key in Hindi
    hi_title = get_text("hero_title", "Hindi")
    assert hi_title != "hero_title"
    assert len(hi_title) > 0

    # Non-existent key should return fallback key string
    fallback = get_text("non_existent_key_xyz", "English")
    assert fallback == "non_existent_key_xyz"

    # Unsupported language should default to English
    eng_default = get_text("hero_title", "Spanish")
    assert eng_default == get_text("hero_title", "English")

def test_language_helpers():
    langs = get_available_languages()
    assert "English" in langs
    assert "Hindi" in langs
    assert "Kannada" in langs
    assert "Telugu" in langs

    assert get_language_code("Hindi") == "hi"
    assert get_language_code("Kannada") == "kn"
    assert get_language_code("Telugu") == "te"
    assert get_language_code("English") == "en"

    assert get_language_name("hi") == "Hindi"
    assert get_language_name("kn") == "Kannada"
    assert get_language_name("te") == "Telugu"
    assert get_language_name("en") == "English"
