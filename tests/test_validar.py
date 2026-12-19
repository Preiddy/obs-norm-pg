from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import validar  # noqa: E402

HASH = "a" * 64


def uid(number: int) -> str:
    return f"0190a000-0000-7000-8000-{number:012d}"


def stamp(number: int, **extra: object) -> dict[str, object]:
    return {
        "decided_by": HASH,
        "decided_at": f"2099-12-{number:02d}T09:00:00Z",
        "reason": "su web",
        "evidence": "https://ror.org",
        "assisted_by": None,
        "uid": uid(number),
        **extra,
    }


def same(number: int, child: str, main: str) -> dict[str, object]:
    return {"institution_id": child, "ror": None, "same_as_id": main, "same_as_ror": None, **stamp(number)}


class Validar(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        shutil.copytree(Path(__file__).resolve().parents[1] / "decisiones", self.root / "decisiones")

    def tearDown(self) -> None:
        shutil.rmtree(self.root)

    def write(self, table: str, *events: dict[str, object]) -> None:
        text = "".join(json.dumps(event, sort_keys=True) + "\n" for event in events)
        (self.root / "decisiones" / f"{table}.jsonl").write_text(text)

    def test_the_published_folder_is_valid(self) -> None:
        self.assertEqual(validar.validate(Path(__file__).resolve().parents[1]), [])

    def test_a_valid_register_passes(self) -> None:
        self.write("institution_same", same(1, "I1", "I2"), same(2, "I3", "I2"))
        self.write("revocations", {**stamp(3), "revokes": {"type": "institution_same", "uid": uid(2)}})
        self.write("author_person", {"author_id": "A7", "is_person": 0, **stamp(4)})
        self.assertEqual(validar.validate(self.root), [])

    def test_lines_out_of_order_are_refused(self) -> None:
        self.write("institution_same", same(2, "I1", "I2"), same(1, "I3", "I2"))
        self.assertIn("fuera de orden", " ".join(validar.validate(self.root)))

    def test_names_emails_and_bad_ids_are_refused(self) -> None:
        self.write(
            "author_person",
            {"author_id": "B7", "is_person": 2, **stamp(1, decided_by="ana", reason="ana@uni.ve")},
        )
        problems = " ".join(validar.validate(self.root))
        for word in ("author_id", "is_person", "decided_by", "reason: correo"):
            self.assertIn(word, problems)

    def test_a_cycle_in_force_is_refused_and_a_revoked_one_is_not(self) -> None:
        self.write("institution_same", same(1, "I1", "I2"), same(2, "I2", "I1"))
        self.assertIn("ciclo de misma", " ".join(validar.validate(self.root)))
        self.write("revocations", {**stamp(3), "revokes": {"type": "institution_same", "uid": uid(2)}})
        self.assertEqual(validar.validate(self.root), [])

    def test_distinct_institutions_cannot_be_the_same(self) -> None:
        self.write("institution_same", same(1, "I1", "I2"))
        self.write(
            "institution_distinct",
            {"institution_id": "I2", "ror": None, "distinct_from_id": "I1", "distinct_from_ror": None, **stamp(2)},
        )
        self.assertIn("distintas y la misma", " ".join(validar.validate(self.root)))

    def test_a_revocation_must_point_to_one_decision_once(self) -> None:
        self.write("institution_same", same(1, "I1", "I2"))
        self.write(
            "revocations",
            {**stamp(2), "revokes": {"type": "institution_same", "uid": uid(1)}},
            {**stamp(3), "revokes": {"type": "institution_same", "uid": uid(1)}},
            {**stamp(4), "revokes": {"type": "institution_same", "uid": uid(9)}},
        )
        problems = " ".join(validar.validate(self.root))
        self.assertIn("dos anulaciones", problems)
        self.assertIn("no está", problems)

    def test_a_missing_file_or_another_version_is_refused(self) -> None:
        (self.root / "decisiones" / "revocations.jsonl").unlink()
        self.assertEqual(validar.validate(self.root), ["falta revocations.jsonl"])
        (self.root / "decisiones" / "esquema.json").write_text('{"version": 3}')
        self.assertIn("versión 1 ni la 2", validar.validate(self.root)[0])

    def to_version_2(self) -> None:
        schema = {"version": 2, "files": validar.files()}
        (self.root / "decisiones" / "esquema.json").write_text(json.dumps(schema))
        self.write("affiliation_verdict")

    def test_version_2_adds_the_sampling_verdicts(self) -> None:
        self.to_version_2()
        verdict = {"work_id": "W5", "author_order": 2, "institution_id": "I1", "verdict": "right"}
        self.write(
            "affiliation_verdict",
            {**verdict, **stamp(1, reason=None, evidence=None)},
            {**verdict, "verdict": "wrong", **stamp(2)},
        )
        self.write("revocations", {**stamp(3), "revokes": {"type": "affiliation_verdict", "uid": uid(2)}})
        self.assertEqual(validar.validate(self.root), [])

    def test_a_bad_verdict_is_refused(self) -> None:
        self.to_version_2()
        self.write(
            "affiliation_verdict",
            {"work_id": "A5", "author_order": True, "institution_id": "W1", "verdict": "bien", **stamp(1)},
        )
        problems = " ".join(validar.validate(self.root))
        for word in ("work_id", "author_order", "institution_id", "verdict"):
            self.assertIn(word, problems)

    def test_version_2_needs_the_verdict_file(self) -> None:
        self.to_version_2()
        (self.root / "decisiones" / "affiliation_verdict.jsonl").unlink()
        self.assertEqual(validar.validate(self.root), ["falta affiliation_verdict.jsonl"])


if __name__ == "__main__":
    unittest.main()
