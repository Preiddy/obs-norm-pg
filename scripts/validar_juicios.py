"""Valida la carpeta juicios/ de obs-norm-pg: respuestas de modelos de lenguaje, que no son decisiones de una persona.

Solo usa la biblioteca estándar. Uso: python3 scripts/validar_juicios.py [carpeta del repositorio]
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

VERSION = 1
FOLDER = "juicios"
SCHEMA_FILE = "esquema.json"
PROMPT_FILE = "instrucciones.txt"
ANSWERS_FILE = "affiliation_double_yes.csv"
HEADER = "address_sha256,institution_id"
KEYS = {"version", "files", "release", "models", "prompt_sha256", "complete", "sample"}
SAMPLE_KEYS = {"reviewed_at", "right", "wrong"}
LINE = re.compile(r"[0-9a-f]{64},I[1-9][0-9]*")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _day(value: object) -> bool:
    return isinstance(value, str) and DAY.fullmatch(value) is not None


def schema_errors(schema: object, prompt: bytes) -> list[str]:
    if not isinstance(schema, dict) or set(schema) != KEYS:
        return [f"{SCHEMA_FILE}: las claves no son {sorted(KEYS)}"]
    errors = []
    if schema["version"] != VERSION or isinstance(schema["version"], bool):
        errors.append("version")
    if schema["files"] != [ANSWERS_FILE]:
        errors.append("files")
    if not _day(schema["release"]):
        errors.append("release")
    models = schema["models"]
    if not (
        isinstance(models, list)
        and len(models) == 2
        and all(isinstance(model, str) and model.strip() for model in models)
        and models[0] != models[1]
    ):
        errors.append("models")
    if schema["prompt_sha256"] != hashlib.sha256(prompt).hexdigest():
        errors.append(f"prompt_sha256: no es la huella de {PROMPT_FILE}")
    if not isinstance(schema["complete"], bool):
        errors.append("complete")
    sample = schema["sample"]
    if not (
        isinstance(sample, dict)
        and set(sample) == SAMPLE_KEYS
        and _day(sample["reviewed_at"])
        and _count(sample["right"])
        and _count(sample["wrong"])
    ):
        errors.append("sample")
    return [f"{SCHEMA_FILE}: {error}" for error in errors]


def answers_errors(text: str) -> list[str]:
    lines = text.split("\n")
    if lines[0] != HEADER or lines[-1] != "":
        return [f"{ANSWERS_FILE}: la cabecera no es {HEADER} o falta el salto de línea final"]
    errors = []
    previous = ""
    for number, line in enumerate(lines[1:-1], start=2):
        if LINE.fullmatch(line) is None:
            errors.append(f"{ANSWERS_FILE}:{number}: no es huella,institución")
        elif line <= previous:
            errors.append(f"{ANSWERS_FILE}:{number}: fuera de orden o repetida")
        previous = line
    return errors


def validate(root: Path) -> list[str]:
    folder = root / FOLDER
    missing = [name for name in (SCHEMA_FILE, PROMPT_FILE, ANSWERS_FILE) if not (folder / name).is_file()]
    if missing:
        return [f"falta {FOLDER}/{name}" for name in missing]
    try:
        schema = json.loads((folder / SCHEMA_FILE).read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return [f"{SCHEMA_FILE} no es JSON"]
    answers = (folder / ANSWERS_FILE).read_bytes().decode("utf-8")
    return schema_errors(schema, (folder / PROMPT_FILE).read_bytes()) + answers_errors(answers)


def main(argv: list[str]) -> int:
    problems = validate(Path(argv[1]) if len(argv) > 1 else Path.cwd())
    for problem in problems:
        print(f"✗ {problem}")
    if problems:
        return 1
    print(f"✓ {FOLDER}/ es válido")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
