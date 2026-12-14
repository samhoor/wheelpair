import io
import json
import tarfile
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from wheelpair.cli import main


class TestCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pkg = self.root / "acorn"
        self.pkg.mkdir()
        (self.pkg / "py.typed").touch()
        (self.pkg / "__init__.py").touch()
        self.dist = self.root / "dist"
        self.dist.mkdir()

    def wheel(self, *extra, name="a.whl", base=True):
        target = self.dist / name
        with zipfile.ZipFile(target, "w") as archive:
            archive.writestr("acorn-1.dist-info/WHEEL", "Wheel-Version: 1.0\n")
            if base:
                archive.writestr("acorn/__init__.py", "")
            for filename in extra:
                archive.writestr(filename, "")
        return target

    def sdist(self, *names):
        path = self.root / "acorn-1.tar.gz"
        with tarfile.open(path, "w:gz") as archive:
            for name in names:
                archive.addfile(tarfile.TarInfo("acorn-1/" + name))
        return path

    def check(self, code, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main([str(a) for a in args])
        self.assertEqual(status, code, (out.getvalue(), err.getvalue()))
        if code == 2:
            self.assertEqual(out.getvalue(), "")
            self.assertIn("wheelpair:", err.getvalue())
            return err.getvalue()
        self.assertEqual(err.getvalue(), "")
        return out.getvalue()

    def test_missing_marker(self):
        output = self.check(1, self.pkg, self.wheel())
        self.assertIn("missing  acorn/py.typed", output)

    def test_all_wheels_sorted_and_checked(self):
        self.wheel(name="z.whl")
        self.wheel("acorn/py.typed", name="a.whl")
        data = json.loads(self.check(1, self.pkg, self.dist, "--json"))
        self.assertEqual(data["expected"], 2)
        self.assertEqual([r["ok"] for r in data["results"]], [True, False])
        self.assertEqual(data["results"][1]["missing"], ["acorn/py.typed"])

    def test_missing_whole_package(self):
        other = self.wheel("other/x", base=False)
        self.assertEqual(self.check(1, self.pkg, other).count("missing"), 2)

    def test_flat_and_src_sdist(self):
        for prefix in ("", "src/"):
            source = self.sdist(prefix + "acorn/py.typed", "docs/readme")
            self.check(0, source, self.wheel("acorn/py.typed"), "--package", "acorn")

    def test_sdist_missing_resource(self):
        source = self.sdist("src/acorn/data/labels.json")
        self.assertIn("acorn/data/labels.json",
                      self.check(1, source, self.wheel(), "--package", "acorn"))

    def test_sdist_requires_package(self):
        self.check(2, self.sdist("acorn/py.typed"), self.wheel())

    def test_ambiguous_sdist(self):
        source = self.sdist("acorn/a", "src/acorn/a")
        self.check(2, source, self.wheel(), "--package", "acorn")

    def test_wheel_to_wheel(self):
        old = self.wheel("acorn/api.pyi", name="old.whl")
        new = self.wheel("acorn/new.pyi")
        row = json.loads(self.check(1, old, new, "--json"))["results"][0]
        self.assertEqual(row["missing"], ["acorn/api.pyi"])
        self.assertEqual(row["added"], ["acorn/new.pyi"])

    def test_install_schemes(self):
        ref = self.wheel("acorn/py.typed", name="old.whl")
        for scheme in ("purelib", "platlib"):
            alt = self.wheel(f"acorn-1.data/{scheme}/acorn/py.typed",
                             "acorn-1.data/scripts/tool", "acorn-1.dist-info/RECORD")
            self.check(0, ref, alt, "--strict")

    def test_added_files(self):
        new = self.wheel("acorn/py.typed", "acorn/extra")
        self.assertIn("added", self.check(0, self.pkg, new))
        self.check(1, self.pkg, new, "--strict")

    def test_filters(self):
        (self.pkg / "x.txt").touch()
        (self.pkg / "byte.pyc").touch()
        alt = self.wheel("acorn/linux.so", "acorn/win.pyd", "acorn/__pycache__/a",
                         "acorn/py.typed", "acorn/tmp.log", "acorn_extra/file")
        self.check(0, self.pkg, alt, "--strict", "--ignore", "*.txt", "--ignore", "*.log")

    def test_case_sensitive(self):
        self.check(1, self.pkg, self.wheel("acorn/PY.TYPED"))

    def test_no_files_selected(self):
        self.check(2, self.pkg, self.wheel(), "--ignore", "*")

    def test_no_wheels(self):
        self.check(2, self.pkg, self.dist)

    def test_no_marker(self):
        path = self.dist / "bad.whl"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("acorn/a", "")
        self.check(2, self.pkg, path)

    def test_duplicate_target(self):
        self.check(2, self.pkg, self.wheel("acorn-1.data/purelib/acorn/__init__.py"))

    def test_invalid_names(self):
        for name in ("../item", "acorn//item", "/acorn/item"):
            self.check(2, self.pkg, self.wheel(name))

    def test_raw_archive_names_are_checked_before_host_normalization(self):
        # Force identical members on every host, even where zipfile rewrites separators.
        for separator in (b"\\", b"\x00"):
            with self.subTest(separator=separator):
                wheel = self.wheel("acorn@item")
                raw = wheel.read_bytes()
                self.assertEqual(raw.count(b"acorn@item"), 2)
                wheel.write_bytes(raw.replace(b"acorn@item", b"acorn" + separator + b"item"))
                self.assertIn("ambiguous archive name", self.check(2, self.pkg, wheel))

    def test_broken_input_no_partial_json(self):
        bad = self.dist / "bad.whl"
        bad.write_bytes(b"broken")
        self.check(2, self.pkg, self.wheel(), bad, "--json")

    def test_invalid_sdist(self):
        bad = self.root / "bad.tar.gz"
        bad.write_bytes(b"broken")
        self.check(2, bad, self.wheel(), "--package", "acorn")

    def test_missing_file(self):
        self.check(2, self.pkg, self.dist / "not-found.whl")
