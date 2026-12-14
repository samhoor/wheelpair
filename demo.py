"""Build tiny, deliberately incomplete fixtures and check the CLI's verdict."""

import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


def demo(root: Path) -> None:
    package = root / "acorn"
    package.mkdir()
    (root / "dist").mkdir()
    for name in ("__init__.py", "py.typed", "schema.json"):
        (package / name).touch()
    for tag in ("any", "win_amd64"):
        wheel = root / "dist" / f"acorn-1-py3-none-{tag}.whl"
        with zipfile.ZipFile(wheel, "w") as z:
            z.writestr("acorn-1.dist-info/WHEEL", "Wheel-Version: 1.0\n")
            for path in package.iterdir():
                if tag == "any" or path.name != "py.typed":
                    z.write(path, "acorn/" + path.name)
    cli = Path(__file__).resolve().parent / "wheelpair" / "cli.py"
    run = subprocess.run([sys.executable, str(cli), "acorn", "dist"],
                         cwd=root, text=True, stdout=subprocess.PIPE)
    print(run.stdout, end="")
    lines = run.stdout.replace("\\", "/").splitlines()
    if run.returncode != 1 or lines[1:] != [
        "OK  dist/acorn-1-py3-none-any.whl",
        "FAIL  dist/acorn-1-py3-none-win_amd64.whl",
        "  missing  acorn/py.typed",
    ]:
        raise SystemExit("Unexpected demo result")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        demo(Path(tmp))
