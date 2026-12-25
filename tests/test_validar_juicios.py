from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validar_juicios  # noqa: E402

PROMPT = "Decide.\n"
FIRST = f"{'a' * 64},I1"
SECOND = f"{'b' * 64},I2"


def schema(**extra: object) -> dict[str, object]:
    return {
        "version": 1,
        "files": ["affiliation_double_yes.csv"],
        "release": "2026-10-14",
        "models": ["one", "two"],
        "prompt_sha256": hashlib.sha256(PROMPT.encode()).hexdigest(),
        "complete": True,
        "sample": {"reviewed_at": "2026-12-25", "right": 198, "wrong": 2},
        **extra,
    }


class ValidarJuicios(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.folder = self.root / "juicios"
        self.folder.mkdir()
        self.write()

    def tearDown(self) -> None:
        shutil.rmtree(self.root)

    def write(self, *lines: str, header: str = "address_sha256,institution_id", **extra: object) -> None:
        (self.folder / "esquema.json").write_text(json.dumps(schema(**extra)))
        (self.folder / "instrucciones.txt").write_text(PROMPT)
        (self.folder / "affiliation_double_yes.csv").write_text("\n".join([header, *lines, ""]))

    def problems(self) -> str:
        return " ".join(validar_juicios.validate(self.root))

    def test_the_published_folder_is_valid(self) -> None:
        self.assertEqual(validar_juicios.validate(ROOT), [])

    def test_sorted_answers_are_valid(self) -> None:
        self.write(FIRST, SECOND)
        self.assertEqual(self.problems(), "")

    def test_no_answers_are_valid(self) -> None:
        self.assertEqual(self.problems(), "")

    def test_bad_answers_are_refused(self) -> None:
        for lines in ((SECOND, FIRST), (FIRST, FIRST), ("Universidad de Sevilla,I1",), (f"{'a' * 64},A1",), ("",)):
            with self.subTest(lines=lines):
                self.write(*lines)
                self.assertIn("affiliation_double_yes.csv:", self.problems())

    def test_another_header_is_refused(self) -> None:
        self.write(FIRST, header="address,institution_id")
        self.assertIn("cabecera", self.problems())

    def test_a_bad_schema_is_refused(self) -> None:
        for field, value in (
            ("version", 2),
            ("files", []),
            ("release", "octubre"),
            ("models", ["one"]),
            ("models", ["one", "one"]),
            ("prompt_sha256", "a" * 64),
            ("complete", 1),
            ("sample", {"right": 198}),
        ):
            with self.subTest(field=field, value=value):
                self.write(**{field: value})
                self.assertIn(field, self.problems())

    def test_an_unknown_key_is_refused(self) -> None:
        self.write(address="Universidad de Sevilla")
        self.assertIn("claves", self.problems())

    def test_a_missing_file_is_told(self) -> None:
        (self.folder / "instrucciones.txt").unlink()
        self.assertEqual(self.problems(), "falta juicios/instrucciones.txt")


if __name__ == "__main__":
    unittest.main()
