"""Rebuild every notebook: ``python authoring/build.py [01 02 ...]``."""

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    wanted = sys.argv[1:]
    for path in sorted(Path(__file__).resolve().parent.glob("lesson_*.py")):
        if not wanted or path.stem.removeprefix("lesson_") in wanted:
            importlib.import_module(path.stem).lesson.write()
