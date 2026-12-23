#!/usr/bin/env python3
"""Structural validator for GEDCOM 5.5.1 files.

Checks line syntax, record structure, cross-references and family links.
It does not check whether the genealogy matches Tolkien's legendarium.

Usage:
    python scripts/gedcom_validator.py *.ged
    python scripts/gedcom_validator.py --strict arda.ged

Exit code is 1 when errors are found (with --strict also when warnings are).
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from glob import glob
from pathlib import Path

# level [xref] tag [value]
LINE_RE = re.compile(
    r"^(?P<level>0|[1-9][0-9]?)"
    r"(?: (?P<xref>@[^@\s]+@))?"
    r" (?P<tag>[A-Z][A-Z0-9_]*)"
    r"(?: (?P<value>.*))?$"
)

# Tags whose value is a cross-reference to another record.
POINTER_TARGETS = {
    "FAMC": "FAM",
    "FAMS": "FAM",
    "HUSB": "INDI",
    "WIFE": "INDI",
    "CHIL": "INDI",
    "SUBM": "SUBM",
    "SUBN": "SUBN",
    "NOTE": None,
}

RECORD_TAGS = {"HEAD", "TRLR", "INDI", "FAM", "SUBM", "SUBN", "NOTE", "SOUR", "REPO", "OBJE"}

STANDARD_TAGS = {
    "HEAD", "TRLR", "INDI", "FAM", "SUBM", "SUBN", "NOTE", "SOUR", "REPO", "OBJE",
    "NAME", "SEX", "BIRT", "DEAT", "BURI", "CHR", "BAPM", "MARR", "DIV", "DIVF",
    "ANUL", "ENGA", "CHIL", "HUSB", "WIFE", "FAMC", "FAMS", "DATE", "PLAC", "TYPE",
    "TITL", "SUFF", "NICK", "GIVN", "SURN", "NPFX", "NSFX", "SPFX", "NATI", "NCHI",
    "STAT", "FILE", "GEDC", "VERS", "FORM", "CHAR", "LANG", "COPY", "AUTH", "PUBL",
    "ADDR", "CITY", "STAE", "POST", "CTRY", "PHON", "EMAIL", "NOTE", "CONC", "CONT",
    "ALIA", "ANCI", "DESI", "ORDN", "TEMP", "SLGC", "SLGS", "BAPL", "ENDL", "WAC",
    "TIME", "AGE", "CAUS", "SOUR", "QUAY", "TEXT", "PAGE", "EVEN", "ROLE", "AFN",
    "REFN", "RIN", "CHAN", "LATI", "LONG", "MAP", "MARC", "RFC", "CORP", "MEDI",
}

MONTHS = {
    "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
    "JANUARY", "FEBRUARY", "MARCH", "APRIL", "JUNE", "JULY",
    "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
}

MAX_LINE_LENGTH = 255


@dataclass(frozen=True)
class Issue:
    path: str
    line: int
    severity: str  # "error" or "warning"
    code: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.severity}: {self.message} [{self.code}]"


@dataclass
class Record:
    xref: str | None
    tag: str
    line: int
    children: list[tuple[str, str, int, str | None]]  # tag, value, level, line


def _date_is_suspicious(value: str) -> bool:
    v = value.strip()
    if not v or v != value:
        return True
    if v.isdigit():
        return False
    if re.fullmatch(r"est \d+", v, re.IGNORECASE):
        return False
    m = re.fullmatch(r"(\d+) ([A-Za-z]+) (\d+)", v)
    if m and m.group(2).upper() in MONTHS:
        return False
    return True


def validate_file(path: str | Path) -> list[Issue]:
    """Validate one GEDCOM file and return its issues."""
    path = Path(path)
    name = str(path)
    issues: list[Issue] = []

    def error(line: int, code: str, message: str) -> None:
        issues.append(Issue(name, line, "error", code, message))

    def warning(line: int, code: str, message: str) -> None:
        issues.append(Issue(name, line, "warning", code, message))

    try:
        raw = path.read_bytes()
    except OSError as exc:
        error(0, "IO", f"cannot read file: {exc}")
        return issues

    if raw.startswith(b"\xef\xbb\xbf"):
        warning(1, "BOM", "file starts with a UTF-8 byte-order mark")

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        error(0, "UTF8", f"file is not valid UTF-8: {exc}")
        return issues

    if not text.strip():
        error(0, "EMPTY", "file is empty")
        return issues

    if not text.endswith(("\n", "\r")):
        warning(text.count("\n") + 1, "EOF", "file does not end with a newline")

    lines = text.splitlines()
    records: list[Record] = []
    xrefs: dict[str, tuple[str, int]] = {}
    current: Record | None = None
    prev_level = None
    trlr_seen = False
    char_declared = None

    for number, line in enumerate(lines, start=1):
        if not line.strip():
            error(number, "BLANK", "blank line is not allowed in GEDCOM")
            continue
        if len(line) > MAX_LINE_LENGTH:
            warning(number, "LENGTH", f"line is {len(line)} characters (GEDCOM 5.5.1 limit is {MAX_LINE_LENGTH})")
        if trlr_seen:
            error(number, "AFTER-TRLR", "content after the TRLR record")
            continue
        if line != line.rstrip():
            warning(number, "TRAILING", "line has trailing whitespace")

        match = LINE_RE.match(line)
        if not match:
            error(number, "SYNTAX", f"not a valid GEDCOM line: {line!r}")
            prev_level = None
            continue

        level = int(match.group("level"))
        xref = match.group("xref")
        tag = match.group("tag")
        value = match.group("value")

        if prev_level is not None and level > prev_level + 1:
            error(number, "LEVEL", f"level jumps from {prev_level} to {level}")
        prev_level = level

        if level == 0:
            if tag == "TRLR":
                trlr_seen = True
            if xref:
                if xref in xrefs:
                    error(number, "DUPLICATE-XREF", f"duplicate record id {xref} (first at line {xrefs[xref][1]})")
                else:
                    xrefs[xref] = (tag, number)
            elif tag not in ("HEAD", "TRLR"):
                error(number, "XREF", f"level 0 {tag} record has no id")
            if tag not in RECORD_TAGS:
                warning(number, "RECORD-TAG", f"unexpected top-level record {tag}")
            current = Record(xref, tag, number, [])
            records.append(current)
            if tag == "HEAD":
                if number != 1:
                    error(number, "HEAD-POS", "HEAD must be the first record")
            elif records and records[0].tag != "HEAD":
                error(number, "HEAD-MISSING", "the file must start with a HEAD record")
        else:
            if xref:
                error(number, "XREF-LEVEL", f"record id {xref} is only allowed on level 0 lines")
            if current is None:
                error(number, "ORPHAN", "level > 0 line before any level 0 record")
                continue
            if tag not in STANDARD_TAGS:
                warning(number, "CUSTOM-TAG", f"non-standard GEDCOM tag {tag}")
            current.children.append((tag, value or "", level, xref))

            if tag == "CHAR" and level == 1:
                char_declared = (value or "").strip()
            if tag in POINTER_TARGETS and value:
                target = value.strip()
                if not re.fullmatch(r"@[^@\s]+@", target):
                    error(number, "POINTER", f"{tag} value {target!r} is not a record id")
            if tag == "SEX" and value and value.strip() not in ("M", "F", "U"):
                error(number, "SEX", f"SEX must be M, F or U, got {value!r}")
            if tag == "DATE":
                if not value or not value.strip():
                    error(number, "DATE", "DATE has no value")
                elif _date_is_suspicious(value):
                    warning(number, "DATE", f"unrecognised date format {value!r}")

    if not records or records[0].tag != "HEAD":
        error(1, "HEAD-MISSING", "the file must start with a HEAD record")
    if not trlr_seen:
        error(len(lines), "TRLR-MISSING", "the file has no TRLR record")
    if char_declared is None:
        error(1, "CHAR-MISSING", "HEAD does not declare a CHAR encoding")
    elif char_declared.upper() not in ("UTF-8", "UTF8", "UNICODE", "ANSEL", "ASCII", "ANSI"):
        warning(1, "CHAR", f"unusual character encoding {char_declared!r}")

    # Resolve pointers.
    families = {r.xref: r for r in records if r.tag == "FAM" and r.xref}
    individuals = {r.xref: r for r in records if r.tag == "INDI" and r.xref}
    for record in records:
        for tag, value, _level, _xref in record.children:
            if tag not in POINTER_TARGETS or not value:
                continue
            expected = POINTER_TARGETS[tag]
            for pointer in re.findall(r"@[^@\s]+@", value):
                if pointer not in xrefs:
                    error(record.line, "DANGLING", f"{tag} points to undefined record {pointer}")
                    continue
                actual = xrefs[pointer][0]
                if expected and actual != expected:
                    error(record.line, "POINTER-TYPE", f"{tag} points to {pointer}, which is {actual}, expected {expected}")

    # Family links must agree in both directions.
    for fam_id, fam in families.items():
        spouses = set()
        children = set()
        for tag, value, _level, _xref in fam.children:
            pointer = (value or "").strip()
            if tag in ("HUSB", "WIFE"):
                spouses.add(pointer)
            elif tag == "CHIL":
                children.add(pointer)
        if spouses & children:
            warning(fam.line, "FAM-LINK", f"{fam_id} lists a person as both spouse and child")

        for spouse in spouses:
            indi = individuals.get(spouse)
            if indi is None:
                continue
            if not any(t == "FAMS" and v.strip() == fam_id for t, v, _l, _x in indi.children):
                warning(fam.line, "FAM-BACKLINK", f"{fam_id} has spouse {spouse} without a matching FAMS")
        for child in children:
            indi = individuals.get(child)
            if indi is None:
                continue
            if not any(t == "FAMC" and v.strip() == fam_id for t, v, _l, _x in indi.children):
                warning(fam.line, "FAM-BACKLINK", f"{fam_id} has child {child} without a matching FAMC")

    for indi_id, indi in individuals.items():
        names = [v for t, v, _l, _x in indi.children if t == "NAME"]
        if not names:
            warning(indi.line, "NAME", f"{indi_id} has no NAME")
        sex = [v for t, v, _l, _x in indi.children if t == "SEX"]
        if not sex:
            warning(indi.line, "SEX", f"{indi_id} has no SEX")
        for tag, value, _level, _xref in indi.children:
            pointer = (value or "").strip()
            if tag == "FAMS":
                fam = families.get(pointer)
                if fam is not None and not any(
                    t in ("HUSB", "WIFE") and v.strip() == indi_id for t, v, _l, _x in fam.children
                ):
                    warning(indi.line, "FAM-BACKLINK", f"{indi_id} has FAMS {pointer} but is not a spouse there")
            elif tag == "FAMC":
                fam = families.get(pointer)
                if fam is not None and not any(
                    t == "CHIL" and v.strip() == indi_id for t, v, _l, _x in fam.children
                ):
                    warning(indi.line, "FAM-BACKLINK", f"{indi_id} has FAMC {pointer} but is not a child there")

    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate GEDCOM 5.5.1 files.")
    parser.add_argument("files", nargs="+", type=Path, help="GEDCOM files to check")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--quiet", action="store_true", help="only print problems")
    args = parser.parse_args(argv)

    all_issues: list[Issue] = []
    paths: list[Path] = []
    for pattern in args.files:
        matches = sorted(glob(str(pattern)))
        if matches:
            paths.extend(Path(m) for m in matches)
        else:
            paths.append(pattern)
    for file in paths:
        issues = validate_file(file)
        all_issues.extend(issues)
        errors = sum(i.severity == "error" for i in issues)
        warnings = len(issues) - errors
        if not args.quiet:
            print(f"{file}: {errors} error(s), {warnings} warning(s)")

    for issue in all_issues:
        print(issue)

    failed = any(i.severity == "error" for i in all_issues)
    if args.strict:
        failed = failed or bool(all_issues)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
