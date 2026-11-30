"""Exercise the translator and its command-line interface."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from translator import ConfigError, evaluate, translate


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "run.sh"


class LanguageTests(unittest.TestCase):
    """Cover literals, declarations, postfix expressions, and nesting."""

    def test_positive_numbers_and_whitespace(self):
        self.assertEqual(evaluate(" \t1\n26 250\r\n"), [1, 26, 250])

    def test_large_numbers(self):
        digits = "9" * 4500
        root = translate(f".[ {digits} 1 + ].").getroot()
        self.assertEqual(root.findtext("number"), "1" + "0" * len(digits))

    def test_arrays(self):
        self.assertEqual(evaluate("{1. {2. {}.}. 3.}"), [[1, [2, []], 3]])

    def test_constants_with_mixed_case_names(self):
        source = "var Base := 21 var base := 7 .[Base base +]."
        self.assertEqual(evaluate(source), [28])

    def test_keyword_names_in_references(self):
        source = "var var := 2 var len := 3 var variable := .[var len +]."
        self.assertEqual(evaluate(source + " .[variable]."), [5])

    def test_postfix_addition(self):
        self.assertEqual(evaluate(".[ 1 2 3 + + ]."), [6])

    def test_postfix_length_of_array_and_constant(self):
        source = "var Rows := {{1. 2.}. 3.} .[Rows len()]. .[{} len()]."
        self.assertEqual(evaluate(source), [2, 0])

    def test_nested_expressions_and_array_results(self):
        source = "var Values := {.[1 2 +].. {.[{} len()]..}.}\n"
        source += "{.[Values].. .[.[Values len()]. 4 +]..}"
        self.assertEqual(evaluate(source), [[[3, [0]], 6]])

    def test_symbol_table_is_local_to_each_document(self):
        self.assertEqual(evaluate("var Count := 4"), [])
        with self.assertRaisesRegex(ConfigError, "не объявлена"):
            evaluate(".[Count].")

    def test_empty_document(self):
        self.assertEqual(evaluate(""), [])

    def test_xml_structure(self):
        root = translate("var A := 1 {.[A].. {2.}.}").getroot()
        self.assertEqual(root.tag, "config")
        self.assertEqual([item.tag for item in root], ["array"])
        self.assertEqual(root.findtext("array/number"), "1")
        self.assertEqual(root.findtext("array/array/number"), "2")

    def test_invalid_syntax(self):
        sources = [
            "0", "01", "-1", "1.2", "{1}", "{1..}", "{.}", "1text",
            "var a1 := 7", "var7 := 9", "var x = 5", "var x :=", "Name",
            ".[].", ".[1 2 *].", ".[1 +]", "{.[1 2 +].}", ".[1 len(2)].",
        ]
        for source in sources:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "синтаксическая"):
                    evaluate(source)

    def test_invalid_postfix_evaluation(self):
        cases = {
            ".[missing].": "не объявлена",
            "var A := .[B]. var B := 1": "не объявлена",
            "var A := 1 var A := 2": "уже объявлена",
            ".[1 +].": "два операнда",
            ".[{} 1 +].": "два числа",
            ".[len()].": "требует операнд",
            ".[1 len()].": "требует массив",
            ".[1 2].": "одно значение",
        }
        for source, message in cases.items():
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, message):
                    evaluate(source)

    def test_error_position(self):
        with self.assertRaisesRegex(ConfigError, "Строка 2, столбец 3"):
            evaluate("1\n  @")


class CommandTests(unittest.TestCase):
    """Check the public entry point with real stdin and output paths."""

    def invoke(self, source, *arguments):
        return subprocess.run(
            [str(CLI), *map(str, arguments)],
            input=source,
            text=True,
            encoding="utf-8",
            capture_output=True,
            env={**os.environ, "PYTHON": sys.executable},
            check=False,
        )

    def test_short_and_long_output_keys(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "configuration output.xml"
            for flag in ("-o", "--output"):
                with self.subTest(flag=flag):
                    result = self.invoke("{1.}", flag, output)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr, "")
                    tree = ET.parse(output)
                    self.assertEqual(tree.findtext("array/number"), "1")

    def test_invalid_input_preserves_existing_output(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "existing.xml"
            output.write_text("<existing/>", encoding="utf-8")
            result = self.invoke("1\n{2}", "-o", output)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("Строка 2", result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8"), "<existing/>")

    def test_missing_output_key(self):
        result = self.invoke("1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--output", result.stderr)

    def test_invalid_output_path(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "missing" / "output.xml"
            result = self.invoke("1", "-o", output)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Ошибка", result.stderr)


if __name__ == "__main__":
    unittest.main()
