"""Rebuild the citation network from the frozen inputs (./data), then the explorer page.

    python rebuild.py [--recompute-layout] [--skip-explorer]

Steps (each one is a script of this folder, run in this order):

1. build_network.py     one-hop network of the review papers -> data_full.json, data.json (backbone)
2. relayout.py          readable layout and labels          -> data_original.json, data.json
3. exclude_papers.py    removes the items listed in EXCLUDE -> data_full.json, data_original.json
4. relayout.py          again, on the network without them  -> data.json   (explore.html)
5. core_view.py         review papers only, with notices    -> data_core.json (index.html)
6. global_structure.py  figures of Section 4.1.1            -> global_structure.json
7. ../08_explorer/build_explorer.py                          -> ../08_explorer/explorer.html

The layout is cached in layout.json; --recompute-layout redoes it (~7 min).
Needs networkx and scipy.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(script: Path, *args: str) -> None:
    print(f"\n== {script.name} {' '.join(args)}", flush=True)
    subprocess.run([sys.executable, str(script), *args], cwd=script.parent, check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recompute-layout", action="store_true")
    ap.add_argument("--skip-explorer", action="store_true")
    a = ap.parse_args()
    # copies kept by a previous run would be read again by exclude_papers.py and relayout.py
    for stale in [*HERE.glob("*_as_built.json"), HERE / "data_original.json"]:
        stale.unlink(missing_ok=True)
    layout = ["--recompute-layout"] if a.recompute_layout else []
    run(HERE / "build_network.py")
    run(HERE / "relayout.py", *layout)
    run(HERE / "exclude_papers.py")
    run(HERE / "relayout.py")
    run(HERE / "core_view.py")
    run(HERE / "global_structure.py")
    if not a.skip_explorer:
        run(HERE.parent / "08_explorer" / "build_explorer.py")


if __name__ == "__main__":
    main()
