"""Write one lesson once, and get two notebooks: exercises and solutions.

Project code is copied from ``reference/``, so a notebook can never drift away
from the tested project.
"""

import ast
import json
import textwrap
from pathlib import Path

import nbformat

COURSE = Path(__file__).resolve().parent.parent
REFERENCE = COURSE / "reference"


def clean(text: str) -> str:
    return textwrap.dedent(text).strip("\n")


class Lesson:
    def __init__(self, number: str, slug: str, title: str, uses: tuple[str, ...] = ()) -> None:
        self.number, self.slug, self.title, self.uses = number, slug, title, uses
        self.cells: list[tuple[str, str, str]] = []  # kind, student version, solution version
        self.exercises: list[str] = []
        self.files: list[str] = []
        self.questions: dict[str, dict] = {}

    # --- Ordinary cells ---

    def md(self, text: str) -> None:
        text = clean(text)
        self.cells.append(("markdown", text, text))

    def code(self, text: str) -> None:
        text = clean(text)
        ast_check(text)
        self.cells.append(("code", text, text))

    def exercise(self, student: str, solution: str) -> None:
        """A cell the student completes, outside the project."""
        ast_check(clean(solution))
        ast_check(clean(student))
        self.cells.append(("code", clean(student), clean(solution)))

    def hints(self, *hints: str) -> None:
        blocks = [
            f"<details><summary>Hint {n}</summary>\n\n{clean(hint)}\n\n</details>"
            for n, hint in enumerate(hints, start=1)
        ]
        self.md("\n\n".join(blocks))

    def fold(self, title: str, text: str) -> None:
        self.md(f"<details><summary>{title}</summary>\n\n{clean(text)}\n\n</details>")

    # --- Checks ---

    def _add_exercise(self, name: str) -> None:
        if name in self.exercises:
            raise ValueError(f"exercise {name} is declared twice")
        self.exercises.append(name)

    def check(self, name: str, title: str, asserts: str) -> None:
        self._add_exercise(name)
        body = textwrap.indent(clean(asserts), "    ")
        self.code(f'with check("{name}", "{title}"):\n{body}')

    def tests(self, name: str | None, *paths: str) -> None:
        arguments = [f'"{path}"' for path in paths]
        if name:
            self._add_exercise(name)
            arguments.append(f'exercise="{name}"')
        self.code(f"run_tests({', '.join(arguments)})")

    def mutants(self, name: str, test: str, target: str, bugs: dict[str, tuple[str, str]]) -> None:
        self._add_exercise(name)
        source = (REFERENCE / target).read_text(encoding="utf-8")
        for before, _ in bugs.values():
            assert source.count(before) == 1, f"{before!r} is not unique in {target}"
        lines = "".join(f"        {title!r}: ({a!r}, {b!r}),\n" for title, (a, b) in bugs.items())
        lines = lines.replace("'", '"') if '"' not in lines else lines
        self.code(
            f'check_mutants(\n    "{name}",\n    test="{test}",\n    target="{target}",\n'
            f"    mutants={{\n{lines}    }},\n)"
        )

    # --- Project files ---

    def project(
        self,
        path: str,
        start: str | None = None,
        end: str | None = None,
        part: int = 1,
        blanks: list[tuple[str, str]] = (),
        bodies: dict[str, str] | None = None,
        text: str | None = None,
        replace: bool = False,
    ) -> None:
        """A cell that writes a project file, or the part between two lines of it."""
        full = clean(text) + "\n" if text is not None else (REFERENCE / path).read_text(encoding="utf-8")
        solution = cut(full, start, end, path)
        student = solution
        for name, todo in (bodies or {}).items():
            student = empty_body(student, name, clean(todo))
        for before, after in blanks:
            assert student.count(before) == 1, f"{path}: {student.count(before)} x {before!r}"
            student = student.replace(before, after)
        header = f"%%project {path}" + (f" part={part}" if part > 1 else "") + (" replace" if replace else "")
        self.cells.append(("code", f"{header}\n{student}", f"{header}\n{solution}"))
        if path not in self.files:
            self.files.append(path)

    # --- Quiz ---

    def quiz(self, questions: list[dict]) -> None:
        self._add_exercise("quiz")
        text = ["Write one letter per question, then run the cell. Every answer comes with an explanation."]
        for number, question in enumerate(questions, start=1):
            options = "\n".join(f"- **{letter}.** {option}" for letter, option in question["options"].items())
            text.append(f"**q{number}. {question['q']}**\n\n{options}")
            letters = set(question["options"])
            assert question["answer"] in letters, question["q"]
            assert set(question["wrong"]) == letters - {question["answer"]}, question["q"]
            self.questions[f"q{number}"] = {key: question[key] for key in ("answer", "why", "wrong")}
        self.md("\n\n".join(text))

        def cell(right: bool) -> str:
            lines = "".join(
                f'    "{name}": "{question["answer"] if right else ""}",\n'
                for name, question in self.questions.items()
            )
            return f"answers = {{\n{lines}}}\ncheck_quiz(answers)"

        self.exercise(cell(False), cell(True))

    # --- Output ---

    @property
    def filename(self) -> str:
        return f"{self.number}_{self.slug}.ipynb"

    def write(self) -> None:
        for folder, column in (("notebooks", 1), ("solutions", 2)):
            notebook = nbformat.v4.new_notebook()
            notebook.metadata = {
                "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                "language_info": {"name": "python"},
            }
            for position, cell in enumerate(self.cells):
                make = nbformat.v4.new_markdown_cell if cell[0] == "markdown" else nbformat.v4.new_code_cell
                notebook.cells.append(make(cell[column], id=f"c{self.number}-{position:03d}"))
            nbformat.validate(notebook)
            nbformat.write(notebook, COURSE / folder / self.filename)
        data = {
            "title": self.title,
            "uses": list(self.uses),
            "exercises": self.exercises,
            "files": self.files,
            "quiz": self.questions,
        }
        path = COURSE / "coursekit" / "data" / f"{self.number}.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        words = sum(len(cell[1].split()) for cell in self.cells if cell[0] == "markdown")
        code = sum(cell[0] == "code" for cell in self.cells)
        print(f"{self.filename}: {len(self.cells)} cells ({code} code), {words} words, "
              f"{len(self.exercises)} exercises")


def ast_check(text: str) -> None:
    body = "\n".join(line for line in text.splitlines() if not line.startswith(("%", "!")))
    try:
        ast.parse(body)
    except SyntaxError as error:
        if "outside" not in str(error):
            raise SyntaxError(f"{error}\n--- in this cell ---\n{text}") from error


def cut(full: str, start: str | None, end: str | None, path: str) -> str:
    """Keep the lines from the one that starts with ``start`` to the one before ``end``."""
    lines = full.splitlines()

    def find(prefix: str) -> int:
        found = [number for number, line in enumerate(lines) if line.startswith(prefix)]
        assert len(found) == 1, f"{path}: {len(found)} lines start with {prefix!r}"
        number = found[0]
        while number > 0 and lines[number - 1].startswith("@"):
            number -= 1
        return number

    first = find(start) if start else 0
    last = find(end) if end else len(lines)
    return "\n".join(lines[first:last]).strip("\n")


def empty_body(source: str, name: str, todo: str) -> str:
    """Replace the body of a function with instructions. The docstring stays."""
    owner, _, function = name.rpartition(".")
    tree = ast.parse(source)
    if owner:
        (tree,) = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == owner]
    matches = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == function
    ]
    assert len(matches) == 1, f"{len(matches)} functions named {name}"
    node = matches[0]
    body = node.body[1:] if ast.get_docstring(node) else node.body
    lines = source.splitlines()
    indent = " " * body[0].col_offset
    first = body[0].lineno - 1
    while lines[first - 1].strip().startswith("#"):
        first -= 1
    steps = [f"{indent}# {line}" if line else f"{indent}#" for line in todo.splitlines()]
    replacement = [*steps, f'{indent}raise NotImplementedError("Write {function}")']
    return "\n".join([*lines[:first], *replacement, *lines[node.end_lineno :]])
