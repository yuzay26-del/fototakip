import ast
import importlib.util
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("i18n_denetim", ROOT / "tools" / "i18n-denetim.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)
PLACEHOLDER = re.compile(r"\{(\w+)\}")


class StaticKeys(HTMLParser):
    def __init__(self):
        super().__init__()
        self.keys = set()

    def handle_starttag(self, tag, attrs):
        self.keys.update(value for name, value in attrs if name in ("data-i18n", "data-i18n-aria"))


class TranslationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dictionaries = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((ROOT / "web/i18n").glob("*.json"))
        }

    def assert_translated(self, keys):
        for lang, dictionary in self.dictionaries.items():
            with self.subTest(lang=lang):
                missing = sorted(key for key in keys
                                 if not isinstance(dictionary.get(key), str) or not dictionary[key].strip())
                self.assertEqual(missing, [])

    def test_javascript_keys(self):
        keys = set()
        for file in (ROOT / "web").glob("*.js"):
            items = audit.tokens(file.read_text(encoding="utf-8"))
            keys.update(items[i].value for i in audit.translation_keys(items))
        self.assertIn("İş", keys)
        self.assert_translated(keys)

    def test_static_html_keys(self):
        parser = StaticKeys()
        for page in ("index", "takip", "teklif", "dogrula", "imza"):
            parser.feed((ROOT / "web" / f"{page}.html").read_text(encoding="utf-8"))
        self.assertIn("Ana gezinme", parser.keys)
        self.assert_translated(parser.keys)

    def test_api_error_keys(self):
        keys = set()
        for file in (ROOT / "fototakip").glob("*.py"):
            tree = ast.parse(file.read_text(encoding="utf-8"))
            for call in ast.walk(tree):
                if not isinstance(call, ast.Call) or len(call.args) < 3:
                    continue
                func = call.func
                direct = getattr(func, "id", None) == "ApiError" or getattr(func, "attr", None) == "ApiError"
                formatted = (getattr(func, "attr", None) == "formatted" and
                             (getattr(func.value, "id", None) == "ApiError" or
                              getattr(func.value, "attr", None) == "ApiError"))
                message = call.args[2]
                if (direct or formatted) and isinstance(message, ast.Constant) and isinstance(message.value, str):
                    keys.add(message.value)
        self.assertIn("Müşteri bulunamadı.", keys)
        self.assert_translated(keys)

    def test_dictionary_keys(self):
        source_keys = set(self.dictionaries["en"])
        for lang, dictionary in self.dictionaries.items():
            with self.subTest(lang=lang):
                self.assertEqual(set(dictionary), source_keys)

    def test_dutch_values_differ_from_english(self):
        english = self.dictionaries["en"]
        dutch = self.dictionaries["nl"]
        matches = sum(dutch.get(key, "").strip().casefold() == value.strip().casefold()
                      for key, value in english.items())
        self.assertLessEqual(matches * 10, len(english))

    def test_placeholders(self):
        for lang, dictionary in self.dictionaries.items():
            for key, value in dictionary.items():
                with self.subTest(lang=lang, key=key):
                    self.assertIsInstance(value, str)
                    self.assertTrue(value.strip())
                    self.assertEqual(set(PLACEHOLDER.findall(key)), set(PLACEHOLDER.findall(value)))

    def test_no_untranslated_turkish_strings(self):
        self.assertEqual(list(audit.findings()), [])
