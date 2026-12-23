"""Tests for scripts/gedcom_validator.py."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from gedcom_validator import main, validate_file  # noqa: E402

HEAD = """0 HEAD
1 SOUR test
1 GEDC
2 VERS 5.5.1
2 FORM LINEAGE-LINKED
1 CHAR UTF-8
"""

VALID = HEAD + """0 @I1@ INDI
1 NAME Test /Person/
1 SEX M
1 FAMS @F1@
0 @F1@ FAM
1 HUSB @I1@
0 TRLR
"""


class ValidatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def write(self, text: str, name: str = "test.ged", encoding: str = "utf-8") -> Path:
        path = self.dir / name
        path.write_bytes(text.encode(encoding))
        return path

    def codes(self, path: Path, severity: str | None = None) -> list[str]:
        return [i.code for i in validate_file(path) if severity in (None, i.severity)]

    def test_valid_file_has_no_issues(self) -> None:
        self.assertEqual(validate_file(self.write(VALID)), [])

    def test_empty_file(self) -> None:
        self.assertIn("EMPTY", self.codes(self.write("")))

    def test_missing_trlr(self) -> None:
        self.assertIn("TRLR-MISSING", self.codes(self.write(VALID.replace("0 TRLR\n", ""))))

    def test_missing_head(self) -> None:
        self.assertIn("HEAD-MISSING", self.codes(self.write(VALID.replace(HEAD, ""))))

    def test_invalid_line_syntax(self) -> None:
        self.assertIn("SYNTAX", self.codes(self.write(VALID.replace("1 SEX M", "sex M"))))

    def test_level_jump(self) -> None:
        bad = VALID.replace("1 SEX M", "3 SEX M")
        self.assertIn("LEVEL", self.codes(self.write(bad)))

    def test_duplicate_xref(self) -> None:
        bad = VALID.replace("0 @F1@ FAM", "0 @I1@ FAM")
        self.assertIn("DUPLICATE-XREF", self.codes(self.write(bad)))

    def test_dangling_pointer(self) -> None:
        bad = VALID.replace("1 FAMS @F1@", "1 FAMS @F404@")
        self.assertIn("DANGLING", self.codes(self.write(bad)))

    def test_pointer_to_wrong_record_type(self) -> None:
        bad = VALID.replace("1 FAMS @F1@", "1 FAMC @I1@")
        self.assertIn("POINTER-TYPE", self.codes(self.write(bad)))

    def test_content_after_trlr(self) -> None:
        self.assertIn("AFTER-TRLR", self.codes(self.write(VALID + "0 @X@ INDI\n")))

    def test_family_backlink_warning(self) -> None:
        path = self.write(VALID.replace("1 FAMS @F1@\n", ""))
        self.assertIn("FAM-BACKLINK", self.codes(path, "warning"))
        self.assertNotIn("FAM-BACKLINK", self.codes(path, "error"))

    def test_invalid_sex(self) -> None:
        self.assertIn("SEX", self.codes(self.write(VALID.replace("1 SEX M", "1 SEX X"))))

    def test_missing_name_is_warning(self) -> None:
        path = self.write(VALID.replace("1 NAME Test /Person/\n", ""))
        self.assertIn("NAME", self.codes(path, "warning"))

    def test_invalid_utf8(self) -> None:
        path = self.dir / "bad.ged"
        path.write_bytes(VALID.encode() + b"\xff\xfe")
        self.assertIn("UTF8", self.codes(path))

    def test_custom_tag_is_warning(self) -> None:
        path = self.write(VALID.replace("1 SEX M", "1 SEX M\n1 XYZQ custom"))
        self.assertIn("CUSTOM-TAG", self.codes(path, "warning"))

    def test_suspicious_date_is_warning(self) -> None:
        path = self.write(VALID.replace("1 SEX M", "1 SEX M\n1 BIRT\n2 DATE sometime in the Third Age"))
        self.assertIn("DATE", self.codes(path, "warning"))

    def test_blank_line(self) -> None:
        self.assertIn("BLANK", self.codes(self.write(VALID.replace("0 TRLR", "\n0 TRLR"))))

    def test_cli_exit_codes(self) -> None:
        good = self.write(VALID, "good.ged")
        bad = self.write(VALID.replace("0 TRLR\n", ""), "bad.ged")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(good), "--quiet"]), 0)
            self.assertEqual(main([str(bad), "--quiet"]), 1)


class ProjectDataTest(unittest.TestCase):
    """The GEDCOM files shipped in the repository must stay valid."""

    def test_project_files_have_no_errors(self) -> None:
        files = sorted(ROOT.glob("*.ged"))
        self.assertTrue(files, "no .ged files found")
        for path in files:
            with self.subTest(path=path.name):
                errors = [i for i in validate_file(path) if i.severity == "error"]
                self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
