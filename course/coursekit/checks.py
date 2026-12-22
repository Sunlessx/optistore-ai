"""Check exercises without scary tracebacks."""

import linecache
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from coursekit import state
from coursekit.display import box
from coursekit.progress import record


class check:  # noqa: N801 - reads like a keyword: `with check("1.1", "..."):`
    """Run the asserts of an exercise and say clearly what happened."""

    def __init__(self, exercise: str, title: str) -> None:
        self.exercise = exercise
        self.title = title

    def __enter__(self) -> "check":
        return self

    def __exit__(self, kind, error, trace) -> bool:
        label = f"Exercise {self.exercise}: {self.title}"
        if error is None:
            record(self.exercise, True)
            box("good", label)
            return True
        if not isinstance(error, Exception):
            return False  # let Ctrl+C and friends work normally

        record(self.exercise, False)
        root = _root_cause(error)
        if isinstance(root, NotImplementedError) or "____" in str(root):
            box("todo", f"{label} is not filled in yet", str(root) or "Complete the cell above.")
        elif isinstance(error, AssertionError):
            box("bad", f"{label}: not yet", _explain_assert(error, trace))
        else:
            place = traceback.extract_tb(error.__traceback__)[-1]
            where = f"{Path(place.filename).name}, line {place.lineno}: {place.line}"
            box("bad", f"{label}: your code raised an error", f"{type(error).__name__}: {error}\n{where}")
        return True


def _root_cause(error: BaseException) -> BaseException:
    while error.__cause__ is not None:
        error = error.__cause__
    return error


def _explain_assert(error: AssertionError, trace) -> str:
    if str(error):
        return str(error)
    place = traceback.extract_tb(trace)[-1]
    line = place.line or linecache.getline(place.filename, place.lineno).strip()
    return f"This is not true yet:\n  {line}"


def _pytest(project: Path, paths: tuple[str, ...]) -> subprocess.CompletedProcess:
    environment = os.environ | {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    command = [sys.executable, "-m", "pytest", "-q", "--color=no", "-p", "no:cacheprovider", *paths]
    return subprocess.run(
        command, cwd=project, env=environment, capture_output=True, text=True, encoding="utf-8"
    )


def run_tests(*paths: str, exercise: str | None = None) -> None:
    """Run pytest on your project, exactly like ``uv run pytest`` in a terminal."""
    result = _pytest(state.PROJECT, paths)
    output = (result.stdout + result.stderr).strip()
    print("$ pytest " + " ".join(paths))
    print(output[-6000:])
    passed = result.returncode == 0
    if exercise:
        record(exercise, passed)
    name = f"Exercise {exercise}: " if exercise else ""
    if passed:
        box("good", f"{name}all these tests pass")
    elif "____" in output or "NotImplementedError" in output:
        box("todo", f"{name}something is not filled in yet")
    else:
        box("bad", f"{name}some tests fail", "Read the lines that start with E: they say what differs.")


def check_mutants(exercise: str, test: str, target: str, mutants: dict[str, tuple[str, str]]) -> None:
    """Put bugs in a copy of your project and see whether your tests notice them."""
    label = f"Exercise {exercise}"
    result = _pytest(state.PROJECT, (test,))
    if result.returncode != 0:
        record(exercise, False)
        output = result.stdout + result.stderr
        if "____" in output or "NotImplementedError" in output or "no tests ran" in output:
            box("todo", f"{label}: your tests are not written yet")
        else:
            box("bad", f"{label}: your tests fail on the correct code", output.strip()[-2500:])
        return

    survivors = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        copy = Path(folder) / "project"
        shutil.copytree(state.PROJECT, copy, ignore=shutil.ignore_patterns(".git", ".venv", "*.db*"))
        source = (copy / target).read_text(encoding="utf-8")
        for description, (before, after) in mutants.items():
            if source.count(before) != 1:
                box("bad", f"{label}: I expected to find this once in {target}", before)
                record(exercise, False)
                return
            (copy / target).write_text(source.replace(before, after), encoding="utf-8", newline="\n")
            caught = _pytest(copy, (test,)).returncode != 0
            print(f"  {'caught ' if caught else 'MISSED '} bug: {description}")
            if not caught:
                survivors.append(description)

    record(exercise, not survivors)
    if survivors:
        box("bad", f"{label}: some bugs got past your tests", "Add a test for each: " + "; ".join(survivors))
    else:
        box("good", f"{label}: your tests catch every planted bug")
