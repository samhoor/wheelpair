"""Compare installed package paths across Python release artifacts."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
import tarfile
import zipfile
from pathlib import Path

__version__ = "0.1.0"


def member_path(name: str) -> str:
    """Keep archive names case-sensitive on every host."""
    if "\x00" in name or "\\" in name or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError(f"ambiguous archive name {name!r}")
    return name


def wheel_paths(path: Path) -> set[str]:
    if path.suffix.lower() != ".whl":
        raise ValueError(f"expected a .whl file: {path}")
    with zipfile.ZipFile(path) as archive:
        # ZipInfo.filename normalizes backslashes on Windows. Inspect the stored name.
        names = [member_path(i.orig_filename) for i in archive.infolist() if not i.is_dir()]
    markers = [n for n in names if n.count("/") == 1 and n.endswith(".dist-info/WHEEL")]
    if len(markers) != 1:
        raise ValueError(f"{path}: expected one .dist-info/WHEEL entry")
    stem = markers[0].removesuffix(".dist-info/WHEEL")
    result = set()
    for name in names:
        if name.startswith(stem + ".dist-info/"):
            continue
        if name.startswith(stem + ".data/"):
            parts = name.split("/", 2)
            if len(parts) != 3 or parts[1] not in {"purelib", "platlib"}:
                continue
            name = parts[2]
        if name in result:
            raise ValueError(f"{path}: duplicate installed path {name!r}")
        result.add(name)
    return result


def source_paths(path: Path, package: str) -> set[str]:
    """Accept a conventional sdist with one root and a flat or src layout."""
    files = set()
    with tarfile.open(path, "r|gz") as archive:
        for item in archive:
            if item.isfile():
                files.add(member_path(item.name))
    roots = {n.split("/")[0] for n in files}
    if len(roots) != 1:
        raise ValueError(f"{path}: expected a single source distribution root")
    root = roots.pop() + "/"
    layouts = []
    for prefix in (root, root + "src/"):
        paths = {n[len(prefix):] for n in files if n.startswith(prefix + package + "/")}
        if paths:
            layouts.append(paths)
    if len(layouts) != 1:
        raise ValueError(f"{path}: expected exactly one of {package}/ or src/{package}/")
    return layouts[0]


def directory_paths(path: Path) -> set[str]:
    def on_error(error):
        raise error

    paths = set()
    for folder, _, files in os.walk(path, onerror=on_error):
        for name in files:
            paths.add((Path(folder) / name).relative_to(path.parent).as_posix())
    return paths


def baseline(path: Path, package: str | None) -> tuple[set[str], str | None]:
    if path.is_dir():
        path = path.resolve()
        if package and package != path.name:
            raise ValueError("--package must match the source package directory name")
        return directory_paths(path), path.name
    if path.name.endswith(".tar.gz"):
        if not package:
            raise ValueError("--package is required for a .tar.gz baseline")
        return source_paths(path, package), package
    return wheel_paths(path), package


def select(paths: set[str], package: str | None, ignore: list[str]) -> set[str]:
    return {
        name for name in paths
        if (package is None or name.startswith(package + "/"))
        and "__pycache__" not in name.split("/")
        and not name.endswith((".pyc", ".pyo", ".pyd", ".so"))
        and not any(fnmatch.fnmatchcase(name, pattern) for pattern in ignore)
    }


def candidates(inputs: list[Path]) -> list[Path]:
    result = []
    for path in inputs:
        if path.is_dir():
            wheels = sorted(p for p in path.iterdir() if p.suffix.lower() == ".whl" and p.is_file())
            if not wheels:
                raise ValueError(f"{path}: no wheels found")
            result.extend(wheels)
        else:
            result.append(path)
    return result


def compare(args: argparse.Namespace) -> dict:
    if args.package is not None and not args.package.isidentifier():
        raise ValueError("--package expects one top-level Python package name")
    raw, package = baseline(args.reference, args.package)
    expected = select(raw, package, args.ignore)
    if not expected:
        raise ValueError("reference contains no matching files; check the package and filters")
    results = []
    for wheel in candidates(args.wheels):
        actual = select(wheel_paths(wheel), package, args.ignore)
        missing = sorted(expected - actual)
        added = sorted(actual - expected)
        results.append({
            "wheel": str(wheel),
            "missing": missing,
            "added": added,
            "ok": not missing and not (args.strict and added),
        })
    return {"reference": str(args.reference), "expected": len(expected), "results": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"wheelpair {__version__}")
    parser.add_argument("reference", type=Path, help="package directory, .tar.gz sdist or wheel")
    parser.add_argument("wheels", nargs="+", type=Path, help="wheel files or directories of wheels")
    parser.add_argument("--package", help="restrict to one import package (required for sdist)")
    parser.add_argument("--ignore", action="append", default=[], metavar="GLOB",
                        help="ignore matching paths on both sides, repeatable")
    parser.add_argument("--strict", action="store_true", help="fail on added files too")
    parser.add_argument("--json", action="store_true", help="write a machine-readable report")
    args = parser.parse_args(argv)
    try:
        report = compare(args)
    except (OSError, ValueError, EOFError, tarfile.TarError, zipfile.BadZipFile) as exc:
        print(f"wheelpair: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Reference: {report['reference']} ({report['expected']} files)")
        for row in report["results"]:
            status = "OK" if row["ok"] else "FAIL"
            print(f"{status}  {row['wheel']}")
            for label in ("missing", "added"):
                for name in row[label]:
                    print(f"  {label:7}  {name}")
    return int(any(not row["ok"] for row in report["results"]))


if __name__ == "__main__":
    sys.exit(main())
