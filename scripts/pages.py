"""Complete a Pages build using only the public sample, never local run history."""

import shutil
from pathlib import Path

from factory.api import Run
from factory.engine import solve
from factory.samples import sample

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web/site"


def main():
    if not (OUT / "index.html").exists():
        raise SystemExit("Run npm --prefix web run build:pages first")
    package = ROOT / "web/node_modules/cp-sat-wasm"
    for folder in ("browser", "wasm"):
        shutil.copytree(
            package / "build/javascript" / folder,
            OUT / "solver" / folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("*.map"),
        )
    shutil.copyfile(package / "LICENSE", OUT / "solver/LICENSE.txt")
    shutil.copyfile(ROOT / "docs/study.csv", OUT / "study.csv")
    p = sample()
    r = Run(
        id="lo-12",
        problem=p,
        created="",
        parent=None,
        incident=None,
        result=solve(p, budget_ms=1500),
    )
    # First paint doesn't require a runtime download. Later edits solve in the browser.
    (OUT / "initial.json").write_text(r.model_dump_json(), encoding="utf8")
    (OUT / ".nojekyll").touch()


if __name__ == "__main__":
    main()
