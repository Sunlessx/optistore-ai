"""Turn notebook cells into the files of a real project."""

import ast
import importlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from coursekit import state
from coursekit.display import box

PARTS = state.STATE / "parts"
OWNERS = state.STATE / "owners.json"


# --- Starting a notebook ----------------------------------------------------


def setup(notebook: str) -> None:
    """Prepare a notebook. Always the first cell you run."""
    state.current["notebook"] = notebook
    source = str(state.PROJECT / "src")
    if source not in sys.path:
        sys.path.insert(0, source)
    os.environ["PYTHONPATH"] = source
    # No __pycache__ folders: they would clutter the project and can hide a very recent change.
    sys.dont_write_bytecode = True
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ["PYTHONIOENCODING"] = "utf-8"
    _load_magic()
    if "matplotlib" in state.lesson_data(notebook).get("uses", []):
        from coursekit.plots import use_course_style

        use_course_style()

    print(f"Python {sys.version.split()[0]}")
    print(f"Your project: {state.PROJECT}")
    needed = [path.stem for path in sorted(state.DATA.glob("*.json")) if path.stem < notebook]
    missing = [
        file
        for previous in needed
        for file in state.lesson_data(previous)["files"]
        if not (state.PROJECT / file).exists()
    ]
    if missing:
        box(
            "todo",
            f"{len(missing)} files from earlier notebooks are missing",
            "Finish those notebooks first, or run catch_up() to get my version of them.",
        )
    else:
        box("good", f"Notebook {notebook} is ready")


def catch_up() -> None:
    """Install the solved files of the notebooks before this one. Yours are kept as a backup."""
    previous = f"{int(state.current['notebook']) - 1:02d}"
    archive = state.CHECKPOINTS / f"{previous}.zip"
    if not archive.exists():
        print("Nothing to catch up on: this is the first notebook.")
        return
    if state.PROJECT.exists() and any(state.PROJECT.iterdir()):
        backup = state.PROJECT.with_name(state.PROJECT.name + "_backup")
        number = 1
        while backup.exists():
            number += 1
            backup = state.PROJECT.with_name(f"{state.PROJECT.name}_backup{number}")
        shutil.copytree(state.PROJECT, backup, ignore=shutil.ignore_patterns(".venv"))
        print(f"Your files were copied to {backup}")
    with zipfile.ZipFile(archive) as content:
        for name in content.namelist():
            kind, _, path = name.partition("/")
            base = state.PROJECT if kind == "project" else state.STATE
            target = base / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content.read(name))
    _reload_project()
    box("good", f"Your project is now at the end of notebook {previous}")


def project_dir() -> Path:
    """The folder of your real project."""
    return state.PROJECT


def playground(name: str = "") -> Path:
    """A fresh, empty folder for experiments. Your project is not touched."""
    folder = state.STATE / "playground" / (state.current["notebook"] + name)
    shutil.rmtree(folder, ignore_errors=True)
    if folder.exists():  # Windows keeps open files locked: use a new folder instead
        folder = Path(tempfile.mkdtemp(prefix="optistore-"))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


# --- The %%project magic ----------------------------------------------------


def _load_magic() -> None:
    try:
        from IPython import get_ipython
    except ImportError:
        return
    shell = get_ipython()
    if shell is not None:
        shell.register_magic_function(_project_magic, "cell", "project")


def _project_magic(line: str, cell: str) -> None:
    """``%%project path/in/project.py [part=2] [replace]`` saves the cell as project code."""
    path, *options = line.split()
    part = 1
    replace = "replace" in options
    for option in options:
        if match := re.fullmatch(r"part=(\d+)", option):
            part = int(match[1])
    save_part(path, part, cell, replace)


def save_part(path: str, part: int, text: str, replace: bool = False) -> None:
    owners = state.read_json(OWNERS, {})
    owner = owners.get(f"{path}#{part}", owners.get(f"{path}#replaced", "00"))
    if owner > state.current["notebook"]:
        box("info", f"{path} was upgraded in notebook {owner}, so I left it alone")
        return

    folder = PARTS / path
    if replace:
        shutil.rmtree(folder, ignore_errors=True)
        owners = {key: value for key, value in owners.items() if not key.startswith(f"{path}#")}
        owners[f"{path}#replaced"] = state.current["notebook"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{part:02d}").write_text(text.strip("\n") + "\n", encoding="utf-8", newline="\n")
    owners[f"{path}#{part}"] = state.current["notebook"]
    state.write_json(OWNERS, owners)

    pieces = sorted(folder.iterdir())
    if [piece.name for piece in pieces] != [f"{n:02d}" for n in range(1, len(pieces) + 1)]:
        box("todo", f"Run the earlier parts of {path} first, then run this cell again")
        return
    # Python files leave two blank lines between functions, other files leave one.
    separator = "\n\n" if path.endswith(".py") else "\n"
    content = separator.join(piece.read_text(encoding="utf-8") for piece in pieces)
    target = state.PROJECT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="\n")

    lines = content.count("\n")
    saved = f"Saved {path} ({lines} lines" + (f", {len(pieces)} parts)" if len(pieces) > 1 else ")")
    if not path.endswith(".py"):
        box("info", saved)
        return
    problem = _syntax_problem(content)
    if problem is None and path.startswith("src/"):
        problem = _import_and_share(path, text)
    if problem is None:
        box("info", saved)
    elif "____" in problem or "NotImplementedError" in problem:
        box("todo", f"{path}: replace the blanks, then run this cell again", problem)
    else:
        box("bad", f"Saved {path}, but Python cannot load it", problem)


def _syntax_problem(content: str) -> str | None:
    try:
        ast.parse(content)
    except SyntaxError as error:
        return f"SyntaxError: {error.msg}, line {error.lineno}: {(error.text or '').strip()}"
    return None


def _import_and_share(path: str, cell: str) -> str | None:
    """Import the module again and give its names to the notebook."""
    name = path.removeprefix("src/").removesuffix(".py").removesuffix("/__init__").replace("/", ".")
    _reload_project()
    try:
        module = importlib.import_module(name)
    except Exception as error:  # whatever a half-written file can raise
        return f"{type(error).__name__}: {error}"

    from IPython import get_ipython

    shell = get_ipython()
    if shell is None:
        return None
    for node in ast.parse(cell).body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            names = [node.name]
        elif isinstance(node, ast.Assign):
            names = [target.id for target in node.targets if isinstance(target, ast.Name)]
        else:
            continue
        for defined in names:
            shell.user_ns[defined] = getattr(module, defined)
    _refresh_names(shell.user_ns)
    return None


def _reload_project() -> None:
    importlib.invalidate_caches()
    for name in [name for name in sys.modules if name.split(".")[0] == "optistore"]:
        del sys.modules[name]


def _refresh_names(names: dict) -> None:
    """Point the notebook at the new version of every class and function of the project."""
    for name, value in list(names.items()):
        origin = getattr(value, "__module__", None)
        if not isinstance(origin, str) or origin.split(".")[0] != "optistore":
            continue
        if not isinstance(value, type) and not callable(value):
            continue
        try:
            fresh = getattr(importlib.import_module(origin), value.__name__, None)
        except Exception:  # another file is half-written: keep the old name for now
            continue
        if fresh is not None:
            names[name] = fresh


# --- Small tools ------------------------------------------------------------


def terminal(command: str, cwd: Path | None = None, show: bool = True) -> str:
    """Run a command as you would in a terminal, and print what it says."""
    words = shlex.split(command)
    if words[0] in {"python", "pytest", "ruff", "alembic", "optistore"}:
        module = {"optistore": "optistore.cli"}.get(words[0], words[0])
        words = [sys.executable, *(words[1:] if words[0] == "python" else ["-m", module, *words[1:]])]
        if module == "optistore.cli":
            code = "import sys; from optistore.cli import main; sys.exit(main())"
            words = [sys.executable, "-c", code, *words[3:]]
    result = subprocess.run(
        words,
        check=False,
        cwd=cwd or state.PROJECT,
        env=_plain_environment(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (result.stdout + result.stderr).rstrip()
    if show:
        print(f"$ {command}")
        if output:
            print(output)
    return output


def _plain_environment() -> dict[str, str]:
    """No colours, and none of your personal Git settings: the demos give the same result for all."""
    git_settings = state.STATE / "empty.gitconfig"
    git_settings.parent.mkdir(parents=True, exist_ok=True)
    git_settings.touch()
    environment = {key: value for key, value in os.environ.items() if "FORCE_COLOR" not in key}
    return environment | {
        "NO_COLOR": "1",
        "GIT_CONFIG_GLOBAL": str(git_settings),
        "GIT_CONFIG_NOSYSTEM": "1",
    }


def add_dependencies(*requirements: str, group: str | None = None) -> None:
    """Do what ``uv add`` does to pyproject.toml: write the packages the project needs."""
    path = state.PROJECT / "pyproject.toml"
    content = path.read_text(encoding="utf-8")
    key = group or "dependencies"
    start, end = _list_span(content, key)
    packages = {_package_name(item): item for item in re.findall(r'"([^"]+)"', content[start:end])}
    packages |= {_package_name(item): item for item in requirements}
    lines = "".join(f'    "{packages[name]}",\n' for name in sorted(packages))
    path.write_text(content[:start] + f"{key} = [\n{lines}]" + content[end:], encoding="utf-8", newline="\n")
    print("$ uv add " + (f"--group {group} " if group else "") + " ".join(f'"{r}"' for r in requirements))
    box("info", "Updated pyproject.toml")


def _list_span(content: str, key: str) -> tuple[int, int]:
    start = re.search(rf"^{key} = \[", content, flags=re.MULTILINE).start()
    depth = 0
    in_text = False
    for position in range(content.index("[", start), len(content)):
        character = content[position]
        if character == '"':
            in_text = not in_text
        elif not in_text and character == "[":
            depth += 1
        elif not in_text and character == "]":
            depth -= 1
            if depth == 0:
                return start, position + 1
    raise ValueError(f"cannot find the end of the {key} list")


def _package_name(requirement: str) -> str:
    return re.split(r"[\[<>=!~ ]", requirement, maxsplit=1)[0]


def show_tree(folder: Path | None = None) -> None:
    """Print the files of a folder, without the generated ones."""
    folder = folder or state.PROJECT
    hidden = {"__pycache__", ".git", ".venv", ".ruff_cache", ".pytest_cache"}
    print(f"{folder.name}/")

    def walk(current: Path, indent: str) -> None:
        for path in sorted(current.iterdir(), key=lambda item: (item.is_file(), item.name)):
            if path.name in hidden:
                continue
            print(f"{indent}{path.name}{'/' if path.is_dir() else ''}")
            if path.is_dir():
                walk(path, indent + "    ")

    walk(folder, "    ")
