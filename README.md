# WheelPair

**Catch missing files before publishing Python wheels.** Compare a package directory, a source distribution, or a previous wheel against a whole directory of builds.

[中文说明](README.zh-CN.md) · Python 3.10+ · Standard library only at runtime · MIT

A build can succeed while leaving out a type marker, a translation catalog or a JSON schema. For example, [pdfplumber issue #698](https://github.com/jsvine/pdfplumber/issues/698) documents a missing `py.typed` marker in a published wheel. Comparing wheels with each other would miss an omission shared by every build. Start with the source tree when you can.

## Try it locally

From this checkout, run the demo with no installation or network access.

```console
$ python demo.py
Reference: acorn (3 files)
OK  dist/acorn-1-py3-none-any.whl
FAIL  dist/acorn-1-py3-none-win_amd64.whl
  missing  acorn/py.typed
```

The demo creates two **synthetic** archives in a temporary directory. It returns success only if the checker flags the incomplete one. No packages are installed or imported from those archives.

## Check a release

Run `python -m wheelpair` from the checkout, or install this checkout with `python -m pip install .` and use the `wheelpair` command in your own project.

```sh
# Point at the import package itself, not its parent.
wheelpair src/acorn dist

# Check all wheels from a source distribution, including on Windows.
wheelpair dist/acorn-1.tar.gz dist --package acorn --json

# Check for regressions relative to a known-good build.
wheelpair old/acorn-1-py3-none-any.whl dist --strict --ignore 'acorn/tests/*'
```

Pass one or more wheel paths or directories. Each directory is scanned one level deep for `.whl` files. Use a clean output directory for a single project. All candidates are compared to the same reference. JSON reports contain `reference`, `expected` (file count), and `results` with `wheel`, `missing`, `added` and `ok` for each build.

| Exit | Meaning |
| --- | --- |
| 0 | Every expected path exists. Added paths are reported. |
| 1 | At least one missing path, or an addition with `--strict`. |
| 2 | Input or usage error. Diagnostics go to stderr. |

## Add a release check to CI

After building wheels, run a check before the upload step. If WheelPair is checked out into `tools/wheelpair`, this works without installing it.

```yaml
- name: Check files in every wheel
  run: python tools/wheelpair/wheelpair/cli.py src/acorn dist
```

[Our workflow](.github/workflows/test.yml) checks WheelPair's own wheel against its source package. To reproduce locally from the repository root, run the following commands.

```sh
python -m unittest discover -s tests -v
python -m pip wheel . --no-deps -w dist
python -m wheelpair wheelpair dist --strict
```

## What counts as a file?

- A directory reference checks just that package, including nested data. For a `.tar.gz` source distribution, specify one top-level import name with `--package`. Exactly one of `root/pkg/` or `root/src/pkg/` must contain regular files.
- Wheel references include all packages unless restricted by `--package`. Following the [wheel layout](https://packaging.python.org/en/latest/specifications/binary-distribution-format/), WheelPair maps `.data/purelib` and `.data/platlib` to the import root. It ignores distribution metadata and other installation schemes.
- Comparisons are case-sensitive, even on Windows. Bytecode, `__pycache__`, `.so` and `.pyd` are excluded. Repeat `--ignore` for intentional differences. Patterns use Python's `fnmatchcase` on the entire slash-separated path, so `*` also matches slashes. An empty reference after filtering is an error.
- This checks **names only**. It cannot verify file contents, imports, metadata, compatibility tags or native extensions. Use trusted build inputs and run installation tests separately. Archive members are never extracted to disk.

## Contributing

To report an unexpected result, include your Python version, command, package layout and expected paths. A tiny synthetic archive or a failing test in [tests/test_cli.py](tests/test_cli.py) is ideal. Keep confidential packages and logs private. Run the local checks above before submitting changes.

[MIT license](LICENSE)
