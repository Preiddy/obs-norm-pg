"""Valida la carpeta decisiones/ de obs-norm-pg: formato, orden, anulaciones y estado vigente.

Solo usa la biblioteca estándar. Uso: python3 scripts/validar.py [carpeta del repositorio]
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import deque
from pathlib import Path

VERSION = 5
FOLDER = "decisiones"
COMMON = ("decided_by", "decided_at", "reason", "evidence", "assisted_by", "uid")
COLUMNS = {
    "institution_country": ("institution_id", "ror", "country_code", *COMMON),
    "institution_same": ("institution_id", "ror", "same_as_id", "same_as_ror", *COMMON),
    "institution_distinct": ("institution_id", "ror", "distinct_from_id", "distinct_from_ror", *COMMON),
    "institution_discard": ("institution_id", "ror", *COMMON),
    "institution_parent": ("institution_id", "ror", "parent_id", "parent_ror", *COMMON),
    "author_person": ("author_id", "is_person", *COMMON),
    "affiliation_verdict": ("work_id", "author_order", "institution_id", "verdict", *COMMON),
    "author_same": ("author_id", "same_as_id", *COMMON),
    "author_different": ("author_id", "different_from_id", *COMMON),
    "affiliation_text": ("text", "context", "institution_id", "ror", "not_institution_id", "not_ror", *COMMON),
    "author_not_work": ("author_id", "work_id", "signature", *COMMON),
    "revocations": (*COMMON, "revokes"),
}
VERSION_4 = tuple(table for table in COLUMNS if table != "author_not_work")
VERSION_3 = tuple(table for table in VERSION_4 if table != "affiliation_text")
VERSION_2 = tuple(table for table in VERSION_3 if table not in ("author_same", "author_different"))
VERSION_1 = tuple(table for table in VERSION_2 if table != "affiliation_verdict")
TABLES = {1: VERSION_1, 2: VERSION_2, 3: VERSION_3, 4: VERSION_4, VERSION: tuple(COLUMNS)}
WITHOUT_GROUNDS = frozenset({"institution_distinct", "affiliation_verdict", "author_different"})
AUTHOR_LINKS = {"author_same": "same_as_id", "author_different": "different_from_id"}
VERDICTS = frozenset({"right", "wrong", "unknown"})
TARGETS = {
    "institution_same": "same_as_id",
    "institution_distinct": "distinct_from_id",
    "institution_parent": "parent_id",
}
UID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
HASH = re.compile(r"[0-9a-f]{64}")
WHEN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
INSTITUTION = re.compile(r"I[1-9][0-9]*")
AUTHOR = re.compile(r"A[1-9][0-9]*")
WORK = re.compile(r"W[1-9][0-9]*")
ROR = re.compile(r"0[0-9a-hj-km-np-tv-z]{6}[0-9]{2}")
COUNTRY = re.compile(r"[A-Z]{2}")
SPACES = re.compile(r"[\t\n\f\r ]+")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def files(tables: tuple[str, ...] = tuple(COLUMNS)) -> list[str]:
    return [f"{table}.jsonl" for table in tables]


def _text(value: object, *, required: bool) -> bool:
    if value is None:
        return not required
    return isinstance(value, str) and value.strip() != ""


def _id(value: object, pattern: re.Pattern[str], *, required: bool = True) -> bool:
    if value is None:
        return not required
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def fragment(text: str) -> str:
    marks = ("Mn", "Mc", "Me")
    bare = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) not in marks)
    lowered = "".join(
        c.lower() if len(c.lower()) == 1 else c for c in unicodedata.normalize("NFC", bare)
    )
    lowered = SPACES.sub(" ", lowered)
    start, end = 0, len(lowered)
    while start < end and unicodedata.category(lowered[start]) == "Zs":
        start += 1
    while end > start and unicodedata.category(lowered[end - 1]) == "Zs":
        end -= 1
    return lowered[start:end]


def _fragment(value: object, *, required: bool) -> bool:
    if value is None:
        return not required
    if not isinstance(value, str) or value == "" or "," in value or "@" in value:
        return False
    return fragment(value) == value


def _affiliation_text_errors(event: dict[str, object]) -> list[str]:
    errors = []
    if not _fragment(event["text"], required=True):
        errors.append("text")
    if not _fragment(event["context"], required=False) or event["context"] == event["text"]:
        errors.append("context")
    for column, ror in (("institution_id", "ror"), ("not_institution_id", "not_ror")):
        if not _id(event[column], INSTITUTION, required=False):
            errors.append(column)
        if not _id(event[ror], ROR, required=False) or (event[column] is None and event[ror] is not None):
            errors.append(ror)
    if event["institution_id"] is None and event["not_institution_id"] is None:
        errors.append("institution_id: no dice ninguna institución")
    elif event["institution_id"] == event["not_institution_id"]:
        errors.append("not_institution_id: la misma institución")
    return errors


def event_errors(table: str, event: dict[str, object]) -> list[str]:
    errors = []
    if not _id(event["uid"], UID):
        errors.append("uid")
    if not _id(event["decided_by"], HASH):
        errors.append("decided_by")
    if not _id(event["decided_at"], WHEN):
        errors.append("decided_at")
    grounds_required = table not in WITHOUT_GROUNDS
    for column in ("reason", "evidence"):
        if not _text(event[column], required=grounds_required):
            errors.append(column)
    if not _text(event["assisted_by"], required=False):
        errors.append("assisted_by")
    for column in ("reason", "evidence", "assisted_by"):
        value = event[column]
        if isinstance(value, str) and EMAIL.search(value):
            errors.append(f"{column}: correo")
    if table.startswith("institution_"):
        if not _id(event["institution_id"], INSTITUTION):
            errors.append("institution_id")
        for column in [name for name in COLUMNS[table] if name.endswith("ror")]:
            if not _id(event[column], ROR, required=False):
                errors.append(column)
    if table == "institution_country" and not _id(event["country_code"], COUNTRY):
        errors.append("country_code")
    target = TARGETS.get(table)
    if target is not None:
        if not _id(event[target], INSTITUTION, required=table != "institution_parent"):
            errors.append(target)
        elif event[target] == event["institution_id"]:
            errors.append(f"{target}: la misma institución")
        if table == "institution_parent" and event["parent_id"] is None and event["parent_ror"] is not None:
            errors.append("parent_ror")
    if table == "author_person":
        if not _id(event["author_id"], AUTHOR):
            errors.append("author_id")
        if event["is_person"] not in (0, 1) or isinstance(event["is_person"], bool):
            errors.append("is_person")
    if table == "affiliation_verdict":
        if not _id(event["work_id"], WORK):
            errors.append("work_id")
        order = event["author_order"]
        if not isinstance(order, int) or isinstance(order, bool) or order < 1:
            errors.append("author_order")
        if not _id(event["institution_id"], INSTITUTION):
            errors.append("institution_id")
        if event["verdict"] not in VERDICTS:
            errors.append("verdict")
    if table == "author_not_work":
        if not _id(event["author_id"], AUTHOR):
            errors.append("author_id")
        if not _id(event["work_id"], WORK):
            errors.append("work_id")
        signature = event["signature"]
        if signature is not None and (not isinstance(signature, str) or signature == ""):
            errors.append("signature")
        elif signature is not None and EMAIL.search(signature):
            errors.append("signature: correo")
    if table == "affiliation_text":
        errors.extend(_affiliation_text_errors(event))
    other = AUTHOR_LINKS.get(table)
    if other is not None:
        valid = True
        for column in ("author_id", other):
            if not _id(event[column], AUTHOR):
                errors.append(column)
                valid = False
        if valid and not str(event["author_id"]) < str(event[other]):
            errors.append(f"{event['author_id']} y {event[other]}: fuera de orden o el mismo perfil")
    if table == "revocations":
        target_ref = event["revokes"]
        if not (
            isinstance(target_ref, dict)
            and set(target_ref) == {"type", "uid"}
            and target_ref["type"] in COLUMNS.keys() - {"revocations"}
            and _id(target_ref["uid"], UID)
        ):
            errors.append("revokes")
    return errors


def read(folder: Path) -> tuple[dict[str, list[dict[str, object]]], list[str]]:
    problems: list[str] = []
    schema_path = folder / "esquema.json"
    if not schema_path.is_file():
        return {}, [f"falta {FOLDER}/esquema.json"]
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}, ["esquema.json no es JSON"]
    version = schema.get("version") if isinstance(schema, dict) else None
    tables = TABLES.get(version) if isinstance(version, int) and not isinstance(version, bool) else None
    if tables is None or schema.get("files") != files(tables):
        return {}, [f"esquema.json no es de las versiones 1, 2, 3, 4 o {VERSION} con sus ficheros ({files()})"]
    events: dict[str, list[dict[str, object]]] = {}
    for table in tables:
        columns = COLUMNS[table]
        path = folder / f"{table}.jsonl"
        if not path.is_file():
            problems.append(f"falta {path.name}")
            continue
        events[table] = []
        previous: tuple[str, str] | None = None
        for number, text in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            where = f"{path.name}:{number}"
            try:
                event = json.loads(text)
            except json.JSONDecodeError:
                problems.append(f"{where}: no es JSON")
                continue
            if not isinstance(event, dict) or set(event) != set(columns):
                problems.append(f"{where}: las claves no son {sorted(columns)}")
                continue
            problems.extend(f"{where}: {error}" for error in event_errors(table, event))
            key = (str(event["decided_at"]), str(event["uid"]))
            if previous is not None and key <= previous:
                problems.append(f"{where}: fuera de orden (decided_at y uid) o repetida")
            previous = key
            events[table].append(event)
    return events, problems


def _latest(events: list[dict[str, object]], key: str | None = None) -> dict[object, dict[str, object]]:
    latest: dict[object, dict[str, object]] = {}
    for event in sorted(events, key=lambda item: (str(item["decided_at"]), str(item["uid"]))):
        if key is None:
            subject: object = tuple(sorted((str(event["institution_id"]), str(event["distinct_from_id"]))))
        else:
            subject = event[key]
        latest[subject] = event
    return latest


def _cycle(start: str, targets: dict[str, str | None]) -> list[str] | None:
    chain = [start]
    seen = {start}
    current = targets.get(start)
    while current is not None:
        chain.append(current)
        if current == start:
            return chain
        if current in seen:
            return None
        seen.add(current)
        current = targets.get(current)
    return None


def _group(start: str, same: dict[str, str | None] | list[tuple[str, str]]) -> set[str]:
    graph: dict[str, set[str]] = {}
    pairs = same.items() if isinstance(same, dict) else same
    for child, main in pairs:
        if main is not None:
            graph.setdefault(child, set()).add(main)
            graph.setdefault(main, set()).add(child)
    group = {start}
    queue = deque([start])
    while queue:
        for neighbour in graph.get(queue.popleft(), set()):
            if neighbour not in group:
                group.add(neighbour)
                queue.append(neighbour)
    return group


def state_problems(events: dict[str, list[dict[str, object]]]) -> list[str]:
    problems = []
    revoked: dict[tuple[str, str], str] = {}
    known = {(table, str(event["uid"])) for table, rows in events.items() for event in rows}
    for revocation in events.get("revocations", []):
        target = revocation["revokes"]
        if not isinstance(target, dict):
            continue
        ref = (str(target["type"]), str(target["uid"]))
        if ref not in known:
            problems.append(f"la anulación {revocation['uid']} apunta a una decisión que no está")
        elif ref in revoked:
            problems.append(f"la decisión {ref[1]} tiene dos anulaciones")
        revoked[ref] = str(revocation["uid"])

    def active(table: str) -> list[dict[str, object]]:
        return [event for event in events.get(table, []) if (table, str(event["uid"])) not in revoked]

    same = {str(k): v["same_as_id"] for k, v in _latest(active("institution_same"), "institution_id").items()}
    parents = {str(k): v["parent_id"] for k, v in _latest(active("institution_parent"), "institution_id").items()}
    for name, targets in (("misma", same), ("madre", parents)):
        for institution in sorted(targets):
            chain = _cycle(institution, targets)  # type: ignore[arg-type]
            if chain is not None:
                problems.append(f"ciclo de {name}: {' → '.join(chain)}")
                break
    for event in _latest(active("institution_distinct")).values():
        if event["distinct_from_id"] in _group(str(event["institution_id"]), same):  # type: ignore[arg-type]
            problems.append(f"{event['institution_id']} y {event['distinct_from_id']} son distintas y la misma a la vez")
    joined = [(str(event["author_id"]), str(event["same_as_id"])) for event in active("author_same")]
    for event in active("author_different"):
        if str(event["different_from_id"]) in _group(str(event["author_id"]), joined):
            problems.append(
                f"{event['author_id']} y {event['different_from_id']} son distintos y la misma persona a la vez"
            )
    return problems


def validate(root: Path) -> list[str]:
    folder = root / FOLDER
    events, problems = read(folder)
    if problems:
        return problems
    for table, rows in events.items():
        uids = [str(event["uid"]) for event in rows]
        if len(uids) != len(set(uids)):
            problems.append(f"{table}.jsonl: uid repetido")
    return problems + state_problems(events)


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    problems = validate(root)
    for problem in problems:
        print(f"✗ {problem}")
    if problems:
        return 1
    print(f"✓ {FOLDER}/ es válido")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
