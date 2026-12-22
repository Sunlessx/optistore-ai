"""Prove that the course works, from an empty folder.

1. Run every solved notebook in order. Every exercise must pass.
2. The files they wrote must be identical to ``reference/``, and pass its tests.
3. Run every student notebook untouched. No exercise may pass by accident.

Usage: ``python authoring/verify.py [--quick] [01 02 ...]``
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import nbformat
from nbclient import NotebookClient

COURSE = Path(__file__).resolve().parent.parent
REFERENCE = COURSE / "reference"
CHECKPOINTS = COURSE / "coursekit" / "checkpoints"
GENERATED = {"__pycache__", ".ruff_cache", ".pytest_cache", ".git", ".venv"}


def run(folder: str, name: str, work: Path) -> nbformat.NotebookNode:
    """Run one notebook in its own process, so that several can run at the same time."""
    environment = os.environ | {
        "COURSE_STATE": str(work / "state"),
        "OPTISTORE_PROJECT": str(work / "my_project"),
        "PYTHONPATH": str(COURSE),
        "PYDEVD_DISABLE_FILE_VALIDATION": "1",
        "HF_HUB_DISABLE_PROGRESS_BARS": "1",
        "TQDM_DISABLE": "1",
    }
    output = work / "output.ipynb"
    command = [sys.executable, __file__, "--worker", folder, name, str(output)]
    result = subprocess.run(command, env=environment, capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return nbformat.read(output, as_version=4)


def worker(folder: str, name: str, output: str) -> None:
    notebook = nbformat.read(COURSE / folder / name, as_version=4)
    client = NotebookClient(
        notebook,
        timeout=1200,
        allow_errors=folder == "notebooks",
        resources={"metadata": {"path": str(COURSE / folder)}},
    )
    client.execute()
    nbformat.write(notebook, output)


def project_files(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and not GENERATED & set(path.relative_to(root).parts)
        and path.suffix not in {".db", ".pyc"}
        and path.name != "uv.lock"
    }


def save_checkpoint(number: str, work: Path) -> None:
    CHECKPOINTS.mkdir(exist_ok=True)
    with zipfile.ZipFile(CHECKPOINTS / f"{number}.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        entries = {f"project/{name}": text for name, text in project_files(work / "my_project").items()}
        for path in sorted((work / "state" / "parts").rglob("*")):
            if path.is_file():
                entries[f"state/{path.relative_to(work / 'state').as_posix()}"] = path.read_text("utf-8")
        entries["state/owners.json"] = (work / "state" / "owners.json").read_text("utf-8")
        for name, text in sorted(entries.items()):
            archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text.encode())


def restore_checkpoint(number: str, work: Path) -> None:
    (work / "my_project").mkdir(parents=True)
    (work / "state").mkdir()
    archive = CHECKPOINTS / f"{number}.zip"
    if archive.exists():
        with zipfile.ZipFile(archive) as content:
            for name in content.namelist():
                kind, _, path = name.partition("/")
                target = work / ("my_project" if kind == "project" else "state") / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content.read(name))


def hide_paths(notebook: nbformat.NotebookNode, work: Path) -> None:
    """Outputs show ``my_project`` instead of my temporary folder, and no warnings from my machine."""
    text = json.dumps(notebook)
    for path, shown in ((str(work), "course"), (str(COURSE), "course"), (sys.prefix, ".venv")):
        text = text.replace(path, shown)
    notebook.update(nbformat.from_dict(json.loads(text)))


def exercises_of(number: str) -> list[str]:
    return json.loads((COURSE / "coursekit" / "data" / f"{number}.json").read_text("utf-8"))["exercises"]


def progress_of(work: Path, number: str) -> dict[str, bool]:
    path = work / "state" / "progress.json"
    return json.loads(path.read_text("utf-8")).get(number, {}) if path.exists() else {}


def solve(name: str, work: Path) -> list[str]:
    """Run a solved notebook, then the tools of the project it built."""
    number, problems, started = name[:2], [], time.time()
    try:
        notebook = run("solutions", name, work)
    except Exception as error:
        return [f"{name}: the solution stopped: {str(error)[-2500:]}"]
    failed = [exercise for exercise in exercises_of(number) if not progress_of(work, number).get(exercise)]
    if failed:
        problems.append(f"{name}: solved but not accepted: {failed}")
    print(
        f"{name}: solution ran in {time.time() - started:.0f}s, not accepted: {failed or 'none'}", flush=True
    )
    save_checkpoint(number, work)
    hide_paths(notebook, work)
    nbformat.write(notebook, COURSE / "solutions" / name)

    for tool in (["pytest", "-q"], ["ruff", "check", "."], ["ruff", "format", "--check", "."]):
        result = subprocess.run(
            [sys.executable, "-m", *tool],
            cwd=work / "my_project",
            capture_output=True,
            text=True,
            check=False,
        )
        print(f"    {name[:2]} {' '.join(tool)}: {(result.stdout.strip().splitlines() or ['(silent)'])[-1]}")
        if result.returncode:
            problems.append(f"{name}: {tool} fails\n{(result.stdout + result.stderr)[-1500:]}")
    return problems


def leave_untouched(name: str, work: Path) -> list[str]:
    """Run a student notebook as delivered: no exercise may pass by accident."""
    number, problems = name[:2], []
    run("notebooks", name, work)
    done = progress_of(work, number)
    free = [exercise for exercise, passed in done.items() if passed]
    silent = [exercise for exercise in exercises_of(number) if exercise not in done]
    if free:
        problems.append(f"{name}: these pass without any work: {free}")
    if silent:
        problems.append(f"{name}: these checks never ran in the untouched notebook: {silent}")
    print(f"    {number} untouched: {len(free)} exercises pass without work")
    return problems


def main() -> int:
    quick = "--quick" in sys.argv
    wanted = [argument for argument in sys.argv[1:] if not argument.startswith("-")]
    names = sorted(path.name for path in (COURSE / "notebooks").glob("*.ipynb"))
    chosen = [name for name in names if not wanted or name[:2] in wanted]
    problems: list[str] = []
    base = Path(tempfile.mkdtemp(prefix="course-"))

    copies = {}
    for name in chosen:  # one after the other: each builds on the previous one
        work, copies[name] = base / f"solved-{name[:2]}", base / f"untouched-{name[:2]}"
        restore_checkpoint(f"{int(name[:2]) - 1:02d}", work)
        shutil.copytree(work, copies[name])
        earlier = base / f"solved-{int(name[:2]) - 1:02d}" / "state" / "progress.json"
        if earlier.exists():
            shutil.copy(earlier, work / "state")
        problems += solve(name, work)

    if not quick:  # afterwards, so that they do not disturb the time measurements above
        with ThreadPoolExecutor(max_workers=3) as pool:
            for result in pool.map(leave_untouched, copies.keys(), copies.values()):
                problems += result

    if len(chosen) == len(names):
        built = project_files(base / f"solved-{names[-1][:2]}" / "my_project")
        expected = project_files(REFERENCE)
        for path in sorted(built.keys() | expected.keys()):
            if built.get(path) != expected.get(path):
                state = "missing" if path not in built else "extra" if path not in expected else "different"
                problems.append(f"rebuilt project: {path} is {state}")
        lines = sum(text.count("\n") for text in built.values())
        print(f"rebuilt project: {len(built)} files, {lines} lines, compared with reference/")

    shutil.rmtree(base, ignore_errors=True)
    print("\n" + ("\n\n".join(["PROBLEMS", *problems]) if problems else "Everything is fine."))
    return bool(problems)


if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker(*sys.argv[2:])
    else:
        sys.exit(main())
