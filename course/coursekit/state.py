"""Where the course keeps its files, and which notebook is open."""

import json
import os
from pathlib import Path

COURSE = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("COURSE_STATE", COURSE / ".state")).resolve()
PROJECT = Path(os.environ.get("OPTISTORE_PROJECT", COURSE / "my_project")).resolve()
DATA = Path(__file__).resolve().parent / "data"
CHECKPOINTS = Path(__file__).resolve().parent / "checkpoints"

current = {"notebook": "00"}


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def lesson_data(notebook: str) -> dict:
    return read_json(DATA / f"{notebook}.json", {})
