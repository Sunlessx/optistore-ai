from builder import Lesson

lesson = L = Lesson("01", "foundations", "Foundations: from a script to a real project", uses=("matplotlib",))

L.md("""
# Notebook 1: From a script to a real project

**Time:** about 2h30. **Level:** you know Python variables, loops and functions. **You need:** nothing else.

By the end you will have a small, clean, tested Python project that measures any folder on your computer. More importantly, you will be able to start *any* Python project this way.

**You will be able to explain**
- what a package is, and why professionals don't work in one big script
- what type hints, dataclasses, exceptions, logging and generators are *for*
- how to write tests that really catch bugs
- the difference between `commit`, `push` and a pull request
- what CI (continuous integration) does

---

## How these notebooks work

You learn by doing, so reading alone won't be enough. You will meet five kinds of cells:

| You see | What to do |
|---|---|
| **Predict** | Stop. Say your answer out loud *before* running the cell. Being wrong here is how you learn fastest. |
| `____` | A blank. Replace it with code. |
| `raise NotImplementedError(...)` | Delete that line and write the function yourself, following the comments. |
| `%%project some/file.py` | This cell is a **real file** of your project. Running it saves the file. |
| `with check(...)` | Tests your answer. ✅ means go on. ❌ tells you what is wrong. |

**When you are stuck:** try for 10 minutes, then open Hint 1, then Hint 2. The full answers are in the `solutions/` folder. Look at them only after a real try, then close them and write the answer from memory.

Everything you write in `%%project` cells lands in the `my_project/` folder. After the last notebook, that folder *is* the OptiStore backend.
""")

L.code("""
from coursekit import (
    check, check_mutants, check_quiz, playground, progress,
    project_dir, run_tests, setup, show_tree, terminal,
)

setup("01")
""")

L.md("""
---
## 1. What we are building

Companies store millions of files. Many are duplicates, old versions, or files nobody opens. They pay for all of them, every month.

**OptiStore** looks at your files, finds the waste, and proposes a safe plan. You can also ask it questions about your documents.

![The OptiStore architecture, from storage to the assistant](../assets/01_architecture.svg)

These first five notebooks build the bottom half:

| Notebook | What you build | Main skills |
|---|---|---|
| **1** | A clean project that measures a folder | Python, tests, Git, CI |
| **2** | A storage interface, exact duplicates, a safe quarantine | OOP, hashing, algorithms, security |
| **3** | A database that remembers every scan | SQL, SQLAlchemy, Alembic |
| **4** | A web API | HTTP, FastAPI, Pydantic, concurrency |
| **5** | Search by meaning | Embeddings, vectors, FAISS |
""")

L.md("""
---
## 2. The problem with "a script that works"

Here is how most beginners would start. It measures the size of a folder. Run it.
""")

L.code("""
import os

folder = playground()                                  # a fresh empty folder for experiments
(folder / "report.txt").write_text("a" * 3000)
(folder / "photos").mkdir()
(folder / "photos" / "beach.jpg").write_bytes(b"0" * 2_000_000)

total = 0
for name in os.listdir(folder):
    total = total + os.path.getsize(os.path.join(folder, name))
print("total size:", total / 1000, "KB")
""")

L.md("""
**Predict:** the photo alone weighs 2 MB. Is the printed total right? Why? Think, then open the answer.
""")

L.fold("Answer", """
It is wrong. `os.listdir` only looks at the first level, so it sees a *folder* called `photos` and asks for the size of the folder entry itself, not of the photo inside it. The script gives a wrong number **without any error**. This is the most dangerous kind of bug.
""")

L.md("""
This script has more problems than one wrong number:

| Problem | What happens in real life | The tool that solves it | Section |
|---|---|---|---|
| The result is wrong and nobody notices | You report false savings | **Tests** | 9 |
| You can't reuse it elsewhere | Copy-paste, then five versions of the same bug | **Functions in a package** | 3 |
| Works on your laptop only | A colleague has other library versions | **`pyproject.toml` + a virtual environment** | 4 |
| One unreadable file crashes everything | A 2-hour scan dies at 99% | **Exceptions and logging** | 7 |
| `total` could be bytes, KB, anything | Wrong units, wrong bill | **Types and clear names** | 5 |

The rest of this notebook fixes them one at a time.
""")

# ---------------------------------------------------------------- 3 packages
L.md("""
---
## 3. Modules and packages

**Definitions**
- A **module** is one `.py` file.
- A **package** is a folder of modules. A file named `__init__.py` marks it as a package.
- A **library** is a package that someone published so that others can install it.

What does `import something` really do? Three steps:
1. Python looks in a dictionary called `sys.modules`. If the module was already imported, it reuses it.
2. If not, it searches the folders listed in `sys.path`, in order.
3. It runs the file **once**, from top to bottom, and keeps the result.

Let's prove it.
""")

L.code("""
import sys

lab = playground("-import")
(lab / "greeting.py").write_text('print("  (greeting.py is running)")\\nWORD = "bonjour"\\n')

sys.modules.pop("greeting", None)      # forget it, in case you run this cell twice
sys.path.insert(0, str(lab))           # tell Python where to look

print("first import:")
import greeting
print("second import:")
import greeting
print("the word is", greeting.WORD)

sys.path.remove(str(lab))
""")

L.md("""
The file ran only once. The second `import` found it in `sys.modules`.

This explains two things you will meet all the time:
- **`ModuleNotFoundError`** means "none of the folders in `sys.path` contains this name". The fix is about *where Python looks*, not about your code.
- **`if __name__ == "__main__":`** Importing a file runs it. Code under this line runs only when the file is started directly, not when it is imported.

### Why the `src/` folder?

There are two common ways to organise a project:
""")

L.md("""
```
flat layout                     src layout  (our choice)
-----------                     -----------
optistore/                      optistore/
    optistore/                      src/
        units.py                        optistore/
    tests/                                  units.py
    pyproject.toml                  tests/
                                    pyproject.toml
```

**Why `src`, and not flat?** Python adds the folder you start from to `sys.path`. With the flat layout, your tests import the code sitting next to them even if the package was never installed correctly. They pass on your laptop, then the installed package breaks for everyone else. With `src`, tests can only find the package if it is really set up. The bug shows up on day one, on your machine.

**When is flat fine?** For a small script you never install or publish.
""")

# ---------------------------------------------------------------- 4 pyproject
L.md("""
---
## 4. `pyproject.toml`: the identity card of a project

A Python project needs to say its name, which Python it needs, and which libraries it uses. All of this goes in one file: `pyproject.toml`. TOML is a simple text format made of `key = value` lines grouped in `[sections]`.

Run this cell. It saves the first real file of your project. Then read the explanation below, line by line.
""")

PYPROJECT_V1 = """
[project]
name = "optistore"
version = "0.1.0"
description = "Understands your files, finds waste, and proposes safe storage savings."
readme = "README.md"
requires-python = ">=3.12"
dependencies = []

[project.scripts]
optistore = "optistore.cli:main"

[dependency-groups]
dev = [
    "pre-commit>=4.0",
    "pytest>=8.3",
    "ruff>=0.9",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "SIM"]
"""
L.project("pyproject.toml", text=PYPROJECT_V1)

L.md("""
| Lines | Meaning |
|---|---|
| `requires-python = ">=3.12"` | Refuse to install on older versions. We use features that appeared in 3.12, such as `Path.walk()`. |
| `dependencies = []` | Libraries needed **to run** the project. Empty for now. We add each one only when we need it. |
| `[project.scripts]` | Creates a terminal command `optistore` that calls the function `main` in `optistore/cli.py`. |
| `[dependency-groups]` | Libraries needed only **to develop**: tests, linting. Users of the project never install them. |
| `[build-system]` | The tool that turns the folder into an installable package. You rarely touch it. |
| `[tool.*]` | Settings for other tools, so they don't each need their own file. |

### Virtual environments

**The problem.** Project A needs version 1 of a library, project B needs version 2. One Python can only hold one of them.

**The solution.** A **virtual environment** is a private folder (`.venv/`) with its own Python and its own libraries. One per project. You can delete it at any time and rebuild it from `pyproject.toml`.

**Lock file.** `"pytest>=8.3"` means "8.3 or newer", so two people can get different versions. A **lock file** (`uv.lock`) records the *exact* version of everything that was installed. With it, your laptop, your colleague's and the server all run the same thing.

### Why uv, and not pip, Poetry or conda?

| Tool | Good at | Why not here |
|---|---|---|
| **uv** (our choice) | One fast tool: environments, installs, lock file, even Python itself. Uses the standard `pyproject.toml` | Younger than the others |
| **pip + venv** | Comes with Python, works everywhere | No real lock file, and you manage the environment by hand |
| **Poetry** | Very complete, popular in companies | Slower. Fine if your team already uses it |
| **conda** | Installs non-Python software too (CUDA, GDAL) | Heavier, a separate world of packages. Useful for some GPU or science setups |

**In an interview, say this:** "The tool matters less than the habit: one environment per project, dependencies declared in `pyproject.toml`, exact versions in a lock file."

The next cell creates the file that makes `src/optistore` a package.
""")

L.project("src/optistore/__init__.py")

# ---------------------------------------------------------------- 5 types
L.md("""
---
## 5. Type hints: writing down what you expect

A **type hint** says what kind of value a function takes and returns:

```python
def human_size(size_bytes: int) -> str:
#                          ^^^      ^^^
#               takes a whole number, returns text
```

**Predict:** `double` says it takes an `int`. What happens if you give it text?
""")

L.code("""
def double(number: int) -> int:
    return number * 2

print(double(21))
print(double("ha"))
""")

L.md("""
No error! **Python ignores type hints when it runs.** So what are they for?

1. **For your editor.** VS Code underlines mistakes *before* you run, and completes names for you.
2. **For humans.** `def move(key: str, original_key: str) -> QuarantineEntry` is documentation that can't get lost.
3. **For libraries.** FastAPI and Pydantic (notebook 4) *do* read them, and use them to check web requests.

The forms you will see in this course:

| Hint | Meaning |
|---|---|
| `int`, `str`, `float`, `bool`, `bytes` | Basic values |
| `list[str]` | A list of texts |
| `dict[str, int]` | A dictionary: texts as keys, whole numbers as values |
| `str \\| None` | A text, or nothing |
| `tuple[str, ...]` | A tuple of texts, any length |
| `Path` | Any class can be used as a type |

`bytes` deserves a word: it is raw data, exactly as it sits on the disk. `str` is text for humans. You go from one to the other by *decoding* and *encoding* (notebook 2 shows how this goes wrong).
""")

L.md("""
### Your first function: sizes people can read

`1610612736` means nothing to a human. `1.5 GiB` does.

**Why 1024 and not 1000?** Two systems exist, and mixing them causes real billing mistakes:

| Name | Value | Who uses it |
|---|---|---|
| 1 **KB**, MB, GB (decimal) | 1000, 1000², 1000³ | Disk makers, network speeds |
| 1 **KiB**, MiB, GiB (binary) | 1024, 1024², 1024³ | Memory, Windows, and AWS S3 bills, even though they write "GB" |

At the GB level the gap is 7%. We use the binary system because that is what cloud storage bills are based on, and we write `KiB` so that nobody has to guess.
""")

L.project(
    "src/optistore/units.py",
    blanks=[
        ("while round(size, 1) >= 1024 and unit_index < len(UNITS) - 1:", "while ____ and unit_index < len(UNITS) - 1:"),
        ("        size /= 1024\n        unit_index += 1", "        ____  # make size smaller\n        ____  # go to the next unit"),
        ('return f"{size:.1f} {UNITS[unit_index]}"', "return ____  # one digit after the dot, a space, then the unit"),
    ],
)

L.hints(
    """
Follow 5,242,880 by hand: divide by 1024 and you get 5120 (KiB). Divide again and you get 5 (MiB). You stop because 5 is smaller than 1024. So the loop goes on *while the size is still at least 1024*.
""",
    """
An f-string can format numbers: `f"{3.14159:.1f}"` gives `"3.1"`. And `size /= 1024` is short for `size = size / 1024`.
""",
)

L.check("5.1", "human_size", """
assert human_size(0) == "0 B"
assert human_size(1023) == "1023 B"
assert human_size(1024) == "1.0 KiB"
assert human_size(1536) == "1.5 KiB"
assert human_size(5 * 1024**2) == "5.0 MiB"
assert human_size(5000 * 1024**5) == "5000.0 PiB", "the biggest unit must not overflow"
""")

L.md("""
### A bug that hides at the border

Try a file that is exactly one byte below 1 MiB. **Predict** what a person would expect to read, then run.
""")

L.code("""
print(human_size(1024**2 - 1))
""")

L.md("""
If you see `1024.0 KiB`, you have found a real bug: the number is below 1024 when Python *compares* it (1023.999), but it is *displayed* rounded up to 1024.0. The comparison and the display don't agree.

**Fix it:** go back to your cell, compare the value *as it will be displayed*, and run the cell again. (`round(x, 1)` rounds to one digit.)

**The lesson:** bugs live at the borders: 0, 1, the maximum, the limit between two cases. Test the borders first.
""")

L.check("5.2", "no more 1024.0 KiB", """
assert human_size(1024**2 - 1) == "1.0 MiB"
assert human_size(1024**3 - 1) == "1.0 GiB"
assert human_size(1023) == "1023 B"
""")

# ---------------------------------------------------------------- 6 dataclasses
L.md("""
---
## 6. Dataclasses: give a name to your data

Our folder summary has several values: a count, a total, sizes by type. How do we return them together?

**Option 1: a tuple.** `return 3, 108, {...}`. The caller writes `result[1]` and nobody knows what `[1]` is.

**Option 2: a dictionary.** `result["total_bytes"]`. Better, but a typo like `result["total_byte"]` is only discovered when it crashes.

**Option 3: a class.** The values get names, and your editor knows them.

### By hand first

A **class** is a model for creating objects. `__init__` runs when you create one, and `self` is the object being created.
""")

L.code("""
class StatsByHand:
    def __init__(self, file_count, total_bytes):
        self.file_count = file_count
        self.total_bytes = total_bytes

a = StatsByHand(3, 108)
b = StatsByHand(3, 108)
print(a.total_bytes)
print(a)                # can you read this?
print(a == b)           # same content... equal?
""")

L.md("""
Two problems. The printed form is useless, and two objects with the same content are "not equal": by default Python compares *identity* (is it the same object in memory?), not content.

You could write `__repr__` and `__eq__` yourself. Or you ask Python to write them, with a **dataclass**. The `@dataclass` line is a **decorator**: something that receives your class (or function) and returns an improved version of it.
""")

L.code("""
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class Stats:
    file_count: int
    total_bytes: int

a = Stats(3, 108)
print(a)
print(a == Stats(3, 108))

try:
    a.total_bytes = 999
except Exception as error:
    print("frozen:", type(error).__name__)

@dataclass
class Loose:
    total_bytes: int

@dataclass(slots=True)
class Strict:
    total_bytes: int

for example in (Loose(108), Strict(108)):
    try:
        example.total_byts = 0                  # typo!
        print(f"{example}  <- the typo was accepted, and nothing changed")
    except AttributeError as error:
        print("slots:", error)
""")

L.md("""
- **`frozen=True`**: nobody can change the object after it is created. A *result* should not change behind your back. It also becomes usable as a dictionary key.
- **`slots=True`**: the object only accepts the fields you declared, so a typo becomes an error instead of a silent mistake. It also takes less memory.

### A famous trap: the mutable default

**Predict:** we add one file to the first basket. What does the second basket contain?
""")

L.code("""
def add_to_basket(item, basket=[]):
    basket.append(item)
    return basket

print(add_to_basket("a.txt"))
print(add_to_basket("b.txt"))
""")

L.md("""
The default list is created **once**, when Python reads the `def` line, and then shared by every call. This is one of the most common Python interview questions.

- In a function, write `basket=None`, then `if basket is None: basket = []`.
- In a dataclass, write `field(default_factory=list)`: "call `list()` each time to make a new one".

### Which container, when?

| Use | When |
|---|---|
| **dataclass** | Data inside your program. Light, standard, no checking |
| **Pydantic model** (notebook 4) | Data coming from *outside* (a web request, a file). It checks types when the program runs |
| **dict** | The keys are not known in advance, such as sizes by extension |
| **tuple** | Two or three values used immediately |
""")

L.md("""
### Exercise 6: a cloud bill

Write a frozen dataclass `CloudBill` with three `float` fields, in this order: `storage`, `requests`, `transfer`. Add a **property** called `total` that returns their sum.

A property is a method you read like a field: `bill.total`, without parentheses.
""")

L.exercise(
    """
@dataclass(frozen=True)
class CloudBill:
    ____

    @property
    def total(self) -> float:
        return ____
""",
    """
@dataclass(frozen=True)
class CloudBill:
    storage: float
    requests: float
    transfer: float

    @property
    def total(self) -> float:
        return self.storage + self.requests + self.transfer
""",
)

L.check("6.1", "CloudBill", """
bill = CloudBill(storage=20.0, requests=1.5, transfer=3.0)
assert bill.total == 24.5
assert bill == CloudBill(20.0, 1.5, 3.0), "the fields must be in the order storage, requests, transfer"
assert CloudBill(1, 0, 0).total != bill.total, "total must use the fields"
""")

# ---------------------------------------------------------------- 7 exceptions
L.md("""
---
## 7. When things go wrong: exceptions and logging

### Exceptions

An **exception** is Python's way of saying "I can't continue". `raise` creates one, `try / except` catches one.

Beginners often write `except:` around everything, "to be safe". It is the opposite of safe.

**Predict:** this function has a typo. What will you see?
""")

L.code("""
def size_of(path):
    try:
        return path.stat().st_sise      # typo: st_sise instead of st_size
    except:                             # catches EVERYTHING, even our own typo
        return 0

print("size:", size_of(folder / "report.txt"))
""")

L.md("""
`size: 0`. A wrong answer, and no trace of the bug. If you catch everything, you also catch your own mistakes.

**Three rules**
1. **Catch only what you expect.** `except OSError` covers disk problems (permission refused, file gone). A typo still crashes loudly, as it should.
2. **Keep the `try` small.** One or two lines, so you know what failed.
3. **Catch where you can do something useful.** One unreadable file: skip it and report it. The whole folder doesn't exist: let the error go up to the user.

### Logging

**Why not `print`?** Because `print` has no volume button. With `logging`, each message has a level, and the person who *runs* the program decides what to see:

| Level | For |
|---|---|
| `DEBUG` | Details for the developer |
| `INFO` | Normal life: "scan started" |
| `WARNING` | Something odd, but we go on: "skipped one file" |
| `ERROR` | Something failed |

The pattern is always the same: one logger per module, named after the module.
""")

L.code("""
import logging

logging.basicConfig(level=logging.WARNING, format="%(levelname)-8s %(name)s: %(message)s", force=True)
logger = logging.getLogger("optistore.demo")

logger.info("scan started")                                  # hidden: below WARNING
logger.warning("skipping %s: %s", "secret.db", "permission refused")

logging.getLogger("optistore").setLevel(logging.INFO)        # turn the volume up for our code only
logger.info("scan started")
""")

L.md("""
Notice `"skipping %s", name` instead of an f-string. With logging, the text is only built if the message will be shown. That matters inside a loop over a million files.
""")

# ---------------------------------------------------------------- 8 generators
L.md("""
---
## 8. Generators: one item at a time

A normal function builds everything, then returns it. A **generator** gives one item, *pauses*, and continues when you ask for the next. The keyword is `yield` instead of `return`.

Read the output of this cell slowly. Look at the order of the lines.
""")

L.code("""
def find_files():
    for name in ["a.txt", "b.txt"]:
        print(f"   looking for {name}")
        yield name

files = find_files()
print("nothing has run yet")
for name in files:
    print(f"processing {name}")

print("second time:", list(files))
""")

L.md("""
Two things to remember:
- The work happens **while you loop**, not when you call the function.
- A generator can be read **only once**. The second time it is empty. (This is a classic bug.)

**Why does it matter for us?** Memory. Let's measure it with one million fake files.
""")

L.code("""
import tracemalloc

def as_list(count):
    return [f"folder/file-{number}.txt" for number in range(count)]

def as_generator(count):
    for number in range(count):
        yield f"folder/file-{number}.txt"

for function in (as_list, as_generator):
    tracemalloc.start()
    longest = max(len(name) for name in function(1_000_000))
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{function.__name__:<14} peak memory: {human_size(peak)}")
""")

L.md("""
Same result, and the memory of the generator does not depend on the number of files. **Rule:** when you go through many things one by one, `yield` them. When you need them several times, or need to sort them, build a list.

### pathlib in one minute

`pathlib.Path` represents a file path as an object. It replaces `os.path` and text gluing:
""")

L.code("""
from pathlib import Path

path = folder / "photos" / "beach.jpg"      # "/" joins, with the right separator on every system
print(path.name, "|", path.stem, "|", path.suffix, "|", path.parent.name)
print(path.is_file(), path.stat().st_size)
print(sorted(item.name for item in folder.rglob("*")))     # everything, in all subfolders
""")

L.md("""
### Exercise 8: measure a folder, properly this time

Here is the real module. The first part is given: read it, you now know every piece.
""")

L.project("src/optistore/stats.py", end="def iter_files", part=1)

L.md("""
Two details worth knowing:
- `field: tuple[str, ...] = ()` has a default value. A tuple can't be modified, so the trap from section 6 does not apply.
- `if self.file_count == 0` protects against dividing by zero on an empty folder. A border case, again.

Now write `iter_files`. A **symbolic link** (symlink) is a file that only points to another one. We skip them, otherwise we would count some files twice, or follow a link that goes in circles.
""")

L.project(
    "src/optistore/stats.py",
    start="def iter_files",
    end="def folder_stats",
    part=2,
    bodies={
        "iter_files": """
1. If folder is not a folder, raise NotADirectoryError with a clear message.
2. Go through everything inside, subfolders included.
3. Yield the path if it is a file and not a symlink.
"""
    },
)

L.hints(
    '`folder.is_dir()` answers the first question. `raise NotADirectoryError(f"not a folder: {folder}")` stops the function.',
    '`folder.rglob("*")` goes through everything, folders included. Use `path.is_file()` and `path.is_symlink()` to choose, then `yield path`.',
)

L.check("8.1", "iter_files", """
found = iter_files(folder)
assert not isinstance(found, list), "use yield, not a list"
assert sorted(path.name for path in found) == ["beach.jpg", "report.txt"]
try:
    list(iter_files(folder / "nowhere"))
except NotADirectoryError:
    pass
else:
    raise AssertionError("a missing folder must raise NotADirectoryError")
""")

L.md("""
Now the main function. Two new things are used in it:

**`defaultdict(int)`** is a dictionary where a missing key starts at 0. So `sizes[".txt"] += 5` works even the first time.

**A property** is a method you read like a field, as you saw with `bill.total`.

**Sorting with a key.** `sorted(items, key=f)` sorts by `f(item)`. Our key is `(-size, extension)`: biggest first (the minus sign reverses the order), and in case of a tie, alphabetical. Without the second part, ties would come out in a random-looking order that changes from one computer to another.
""")

L.project(
    "src/optistore/stats.py",
    start="def folder_stats",
    part=3,
    blanks=[
        ("        except OSError as error:", "        except ____ as error:  # disk problems only"),
        ("            unreadable.append(str(path))\n            continue", "            unreadable.append(str(path))\n            ____  # go to the next file"),
        ("        file_count += 1\n        total_bytes += size\n        bytes_by_extension[path.suffix.lower() or \"(none)\"] += size",
         "        ____  # one more file\n        ____  # more bytes\n        bytes_by_extension[____] += size  # \".txt\", in lower case, or \"(none)\""),
    ],
)

L.hints(
    "Section 7 says which exception covers disk problems. The keyword that skips to the next turn of a loop is `continue`.",
    "`path.suffix` is `\"\"` when there is no extension, and an empty text counts as false. So `path.suffix.lower() or \"(none)\"` gives the extension if there is one, and `\"(none)\"` if not.",
)

L.check("8.2", "folder_stats", """
(folder / "photos" / "NOTES.TXT").write_text("12345")
(folder / "Makefile").write_text("all:")
stats = folder_stats(folder)
assert stats.file_count == 4, f"expected 4 files, got {stats.file_count}"
assert stats.total_bytes == 2_003_009
assert stats.bytes_by_extension == {".jpg": 2_000_000, ".txt": 3_005, "(none)": 4}
assert list(stats.bytes_by_extension)[0] == ".jpg", "the biggest type comes first"
assert folder_stats(playground("-empty")).average_bytes == 0
""")

L.md("""
### Try it on your own files

Replace the path with a real folder of yours. Nothing is modified: we only read sizes.
""")

L.code("""
my_folder = project_dir()          # try Path.home() / "Documents"
stats = folder_stats(my_folder)

print(f"{stats.file_count} files, {human_size(stats.total_bytes)}, average {human_size(int(stats.average_bytes))}")
for extension, size in list(stats.bytes_by_extension.items())[:8]:
    print(f"  {extension:<10} {human_size(size):>12}")
""")

# ---------------------------------------------------------------- 9 tests
L.md("""
---
## 9. Tests: how you know that it works

You just ran the code and it looked right. Will it still be right in three months, after 40 changes? You won't check everything by hand each time. A **test** is code that checks your code.

### A test tool in 10 lines

There is no magic in pytest. Here is the idea:
""")

L.code("""
def test_small():
    assert human_size(10) == "10 B"

def test_wrong_on_purpose():
    assert human_size(2048) == "2 KB"

def run_all_tests(names):
    for name, function in list(names.items()):
        if name.startswith("test_"):
            try:
                function()
                print("PASS", name)
            except AssertionError:
                print("FAIL", name)

run_all_tests(globals())
""")

L.md("""
`assert condition` does nothing if the condition is true, and raises `AssertionError` if it is false. pytest finds the functions whose name starts with `test_`, runs them, and shows the values that differ.

### The shape of a good test: arrange, act, assert

```python
def test_counts_files_in_subfolders(tmp_path):
    (tmp_path / "sub").mkdir()                       # ARRANGE: build a small known situation
    (tmp_path / "sub" / "b.txt").write_bytes(b"123")

    stats = folder_stats(tmp_path)                   # ACT: call the code, once

    assert stats.total_bytes == 3                    # ASSERT: compare with what you know is right
```

**The name says what is guaranteed.** When it fails in six months, the name alone tells you what broke.

### Three pytest tools you will use every day

| Tool | What it does |
|---|---|
| `tmp_path` | A **fixture**: something pytest prepares and gives to your test because you named it as a parameter. This one is a new empty folder. |
| `@pytest.mark.parametrize` | Runs the same test with several inputs |
| `with pytest.raises(ValueError):` | Passes only if the code inside raises that error |

### Why pytest and not unittest?

`unittest` comes with Python, but it needs a class for everything and special methods (`self.assertEqual(a, b)`). pytest uses plain functions and plain `assert`, and shows you both values when they differ. It also runs old `unittest` tests. Almost every Python AI project uses pytest.
""")

L.md("""
### Exercise 9: write tests that catch bugs

This time **you** write the tests, and I plant bugs in your code. A good test suite notices each one. This technique is called **mutation testing**.

Complete the list with your own cases, as pairs `(size, expected text)`. Think about borders. Then complete the second test.
""")

L.project(
    "tests/test_units.py",
    blanks=[
        ('        (1023, "1023 B"),\n        (1024, "1.0 KiB"),\n        (1536, "1.5 KiB"),\n        (5 * 1024**2, "5.0 MiB"),\n        (3 * 1024**4, "3.0 TiB"),\n        (1024**2 - 1, "1.0 MiB"),\n        (5000 * 1024**5, "5000.0 PiB"),\n',
         "        # add your cases here\n"),
        ("    with pytest.raises(ValueError):\n        human_size(-1)", "    ____"),
    ],
)

L.mutants("9.1", "tests/test_units.py", "src/optistore/units.py", {
    "1000 instead of 1024": ("size /= 1024", "size /= 1000"),
    "one KiB is shown as 1024 B": (">= 1024 and", "> 1024 and"),
    "the 1024.0 KiB bug is back": ("round(size, 1) >= 1024", "size >= 1024"),
    "crash above PiB": ("len(UNITS) - 1", "len(UNITS)"),
    "no digit after the dot": (":.1f", ":.0f"),
    "negative sizes are accepted": ("size_bytes < 0", "size_bytes < -99"),
})

L.hints(
    "For each bug marked MISSED, ask: which size would give a *different* text with this bug? Add that size to your list.",
    "Useful sizes: 1023, 1024, 1536 (1.5 KiB), `1024**2 - 1`, something in TiB, and something enormous like `5000 * 1024**5`.",
)

L.md("""
**Remember this:** 100% of lines covered by tests does not mean the tests are good. What counts is whether a test *fails when the code is wrong*.

The tests for `stats.py` are given. Read them: each one is an example of "arrange, act, assert".
""")

L.project("tests/test_stats.py")
L.tests("9.2", "tests/test_units.py", "tests/test_stats.py")

# ---------------------------------------------------------------- 10 ruff
L.md("""
---
## 10. Ruff: a robot that reads your code

Some mistakes don't need a human to be found. A **linter** reads code without running it and reports suspicious things. A **formatter** rewrites the layout (spaces, line breaks) so that everybody's code looks the same and nobody argues about it.

**Ruff** does both. Let's give it a bad file.
""")

L.code('''
bad = playground("-ruff") / "bad.py"
bad.write_text("""import os
import json

def add(item, basket=[]):
    basket.append(item)
    return baskt
""")
terminal(f'ruff check --isolated --select E,F,B --output-format concise "{bad.as_posix()}"');
''')

L.md("""
Without running anything, it found the unused imports (`F401`), the mutable default from section 6 (`B006`), and the typo that would crash later (`F821`). Every rule has a code, and `ruff rule B006` explains it.

In `pyproject.toml` we chose these families: `E` and `F` (errors), `I` (import order), `B` (likely bugs), `UP` (modern syntax), `SIM` (simpler code).

**Why Ruff and not Flake8 + Black + isort?** Those three tools do the same jobs separately. Ruff replaces them with one much faster tool and one configuration. You will still see the old names in older projects, so it is good to recognise them.

### Exercise 10: repair the function

Fix all three problems. The rule: each call without a basket must start with a new one.
""")

L.exercise(
    """
def add(item, basket=____):
    ____
    basket.append(item)
    return ____
""",
    """
def add(item, basket=None):
    if basket is None:
        basket = []
    basket.append(item)
    return basket
""",
)

L.check("10.1", "no more shared basket", """
assert add("a") == ["a"]
assert add("b") == ["b"], "the basket is still shared between calls"
mine = ["x"]
assert add("y", mine) is mine, "when a basket is given, use that one"
assert add("z", basket=(empty := [])) is empty, "an empty basket is still a basket: test `is None`, not `not basket`"
""")

# ---------------------------------------------------------------- 11 CLI
L.md("""
---
## 11. A command people can use

Right now, only someone who opens Python can use your code. A **CLI** (command-line interface) turns it into a command: `optistore stats Documents`.

`argparse` comes with Python. It reads the words typed after the command, checks them, and writes the `--help` page for you.

Two details that separate a script from a tool:
- **The exit code.** A program returns a number when it ends: `0` means success, anything else means failure. Other programs (such as the CI in section 13) only look at this number.
- **`main(argv=None)`** accepts the words as a parameter. In real use it reads the terminal. In a test you call `main(["stats", "folder"])`. **Code that is easy to test is code that receives what it needs instead of going to get it.** You will meet this idea again as *dependency injection* in notebook 4.
""")

CLI_V1 = '''
"""The ``optistore`` command."""

import argparse
import logging
from pathlib import Path

from optistore.stats import folder_stats
from optistore.units import human_size


def show_stats(args: argparse.Namespace) -> int:
    stats = folder_stats(args.folder)
    print(f"files: {stats.file_count}, total size: {human_size(stats.total_bytes)}")
    for extension, size in stats.bytes_by_extension.items():
        print(f"  {extension:<10} {human_size(size):>12}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="optistore", description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="show the details")
    commands = parser.add_subparsers(required=True, metavar="command")
    command = commands.add_parser("stats", help="count the files of a folder")
    command.add_argument("folder", type=Path)
    command.set_defaults(action=show_stats)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)
    if not args.folder.is_dir():
        print(f"error: not a folder: {args.folder}")
        return 2
    return args.action(args)
'''
L.project(
    "src/optistore/cli.py",
    text=CLI_V1,
    blanks=[
        ('    stats = folder_stats(args.folder)\n    print(f"files: {stats.file_count}, total size: {human_size(stats.total_bytes)}")',
         '    stats = ____\n    print(____)  # for example: files: 12, total size: 3.4 MiB'),
        ("        return 2\n", "        return ____  # any number that means failure\n"),
    ],
)

L.hints(
    "`args.folder` is already a `Path`, because of `type=Path`. You wrote the function that turns a folder into statistics.",
    'The line to print is `f"files: {stats.file_count}, total size: {human_size(stats.total_bytes)}"`. For the failure code, use 2: it is the usual number for "you called me wrongly".',
)

L.project("tests/test_cli.py", text='''
from optistore.cli import main


def test_stats(tmp_path, capsys):
    (tmp_path / "a.txt").write_bytes(b"12345")

    assert main(["stats", str(tmp_path)]) == 0

    output = capsys.readouterr().out
    assert "files: 1, total size: 5 B" in output
    assert ".txt" in output


def test_a_missing_folder_is_a_clear_error(tmp_path, capsys):
    assert main(["stats", str(tmp_path / "nowhere")]) == 2
    assert "not a folder" in capsys.readouterr().out
''')
L.tests("11.1", "tests/test_cli.py")

L.md("""
`capsys` is another pytest fixture: it captures what the program prints. Now use your command for real:
""")
L.code("""
terminal("optistore --help")
terminal("optistore stats src")
terminal("optistore stats nowhere");
""")

L.md("""
**Why argparse, and not Click or Typer?**

| | argparse | Click | Typer |
|---|---|---|---|
| Install | Comes with Python | One library | One library, built on Click |
| Style | You describe the arguments | Decorators | Reads your type hints |
| Best for | One or two commands | Large tools | Large tools with typed code |

We have two commands, so a new dependency isn't worth it. **Every dependency is something to update, to secure and to explain.** If OptiStore grew to ten commands, I would move to Typer.
""")

# ---------------------------------------------------------------- 12 Git
L.md("""
---
## 12. Git: the four places your code can be

Git confuses people because the same file can be in **four places** at once. Learn the picture and the commands become obvious.

![The four places of Git: working folder, staging area, local repository, remote](../assets/01_git.svg)

| Command | Moves code | Needs internet? |
|---|---|---|
| `git add file` | working folder → staging area (what goes in the next snapshot) | No |
| `git commit -m "..."` | staging area → **your local** repository, as a permanent snapshot | **No** |
| `git push` | your local repository → the remote (GitHub) | **Yes** |
| `git pull` | the remote → your local repository *and* your working folder | Yes |

**The point many people miss: a commit does not send anything to GitHub.** You can make 20 commits on a train without internet, then push them all at once.

Let's prove it. We create a repository, and next to it a second one that plays the role of GitHub.
""")

L.code("""
git_lab = playground("-git")
mine = git_lab / "mine"
mine.mkdir()

terminal("git init --quiet --bare --initial-branch=main fake_github", cwd=git_lab)
terminal("git init --quiet --initial-branch=main", cwd=mine)
terminal("git config user.name Student", cwd=mine)
terminal("git config user.email student@example.com", cwd=mine)
terminal("git remote add origin ../fake_github", cwd=mine)

(mine / "notes.txt").write_text("first idea\\n")
terminal("git status --short", cwd=mine)
terminal("git add notes.txt", cwd=mine)
terminal('git commit --quiet -m "Add notes"', cwd=mine)

print("\\n--- what is on my computer?")
terminal("git log --oneline main", cwd=mine)
print("\\n--- what is on the fake GitHub?")
terminal("git branch --list", cwd=git_lab / "fake_github");
""")

L.md("""
The commit is on "your computer", and the fake GitHub is empty. Now push:
""")

L.code("""
terminal("git push --quiet origin main", cwd=mine)
print("--- and now, on the fake GitHub?")
terminal("git log --oneline main", cwd=git_lab / "fake_github");
""")

L.md("""
### Branches

A **branch** is a parallel version of the project. You try something on a branch, and `main` stays clean and working. Technically a branch is just a name pointing at a commit, so creating one is instant and free.
""")

L.code("""
terminal("git switch --quiet -c better-notes", cwd=mine)          # create a branch and go to it
(mine / "notes.txt").write_text("first idea\\nmuch better idea\\n")
terminal('git commit --quiet -am "Improve the notes"', cwd=mine)

terminal("git switch --quiet main", cwd=mine)
print("on main        :", (mine / "notes.txt").read_text().split("\\n"))
terminal("git switch --quiet better-notes", cwd=mine)
print("on better-notes:", (mine / "notes.txt").read_text().split("\\n"))
terminal("git log --oneline --graph --all", cwd=mine);
""")

L.md("""
### What is a pull request?

A **pull request** (PR) is **not a Git command**. It is a page on GitHub that says: *"I pushed a branch. Here is what changes. Please look at it before it joins `main`."*

On that page, three things happen:
1. **People review.** They see the exact difference and comment line by line.
2. **Robots check.** The CI runs your tests (next section).
3. **Someone merges.** Only then does `main` change.

**Why open pull requests when you work alone?** Because it is how every team works, and recruiters who open your repository can see it. A history of small, described pull requests shows *how you think*. One giant commit called "first commit" shows nothing.

**A good commit message** completes the sentence *"If applied, this commit will..."*: `Add duplicate detection`, `Fix size rounding below 1 MiB`. Not `update` or `fix stuff`.

### Exercise 12: which command?

For each situation, write one answer from this list: `"commit"`, `"push"`, `"pull"`, `"branch"`, `"pull request"`, `"add"`.
""")

L.exercise(
    """
git_answers = {
    "You are on a train without internet and want to save a snapshot of your work": "____",
    "Your laptop may break tonight: your commits must also be on GitHub": "____",
    "You want a colleague to review your work before it joins main": "____",
    "You changed 5 files but want only 2 of them in the next snapshot": "____",
    "You want to try a risky idea without breaking main": "____",
    "A colleague merged something and you want it on your computer": "____",
}
""",
    """
git_answers = {
    "You are on a train without internet and want to save a snapshot of your work": "commit",
    "Your laptop may break tonight: your commits must also be on GitHub": "push",
    "You want a colleague to review your work before it joins main": "pull request",
    "You changed 5 files but want only 2 of them in the next snapshot": "add",
    "You want to try a risky idea without breaking main": "branch",
    "A colleague merged something and you want it on your computer": "pull",
}
""",
)

L.check("12.1", "the right Git word", """
import hashlib

fingerprints = ["9505cacb7c", "d107ea3629", "763fae517f", "7e9e5ac30f", "f38c764c8a", "c5f5571c2c"]
for (situation, answer), expected in zip(git_answers.items(), fingerprints, strict=True):
    given = hashlib.sha256(answer.strip().lower().encode()).hexdigest()[:10]
    assert "____" not in answer, "____"
    assert given == expected, f"look again at: {situation}"
""")

# ---------------------------------------------------------------- 13 CI
L.md("""
---
## 13. CI: the robot that never forgets

**The problem.** You always run the tests before pushing. Except on Friday at 6 pm, that one time.

**Continuous integration (CI)** means: at every push to a pull request, a clean machine in the cloud downloads your code, installs it, and runs the checks. If something is red, the merge is blocked.

It also answers "but it works on my machine": the CI machine is *not* your machine. If you forgot to declare a dependency, the CI fails.

With GitHub Actions, you describe this in a YAML file inside `.github/workflows/`. YAML is a text format where **spaces at the start of a line matter**, like in Python.
""")

L.project(".github/workflows/ci.yml")

L.md("""
| Lines | Meaning |
|---|---|
| `on: push: branches: [main]` and `pull_request:` | Run for every pull request, and for every change of `main` |
| `permissions: contents: read` | The robot may read the code and nothing else. **Least privilege**: give only the rights that are needed. You will see it again with AWS |
| `runs-on: ubuntu-latest` | Use a fresh Linux machine, destroyed at the end |
| `uses: actions/checkout@3d3c...` | Use an action written by someone else |
| `run: uv sync --locked` | Install, and **fail** if `uv.lock` does not match `pyproject.toml` |

**Why that long number after `@`, and not `@v7`?** `v7` is a label that its owner can move to different code later. If their account is hacked, the bad code would run in your project. The long number is the fingerprint (hash) of one exact version, so it can't change. Notebook 2 explains how a hash makes that possible.

### Even earlier: pre-commit

CI answers in a minute or two. **pre-commit** runs the quick checks on your own computer at each `git commit`, in a second. CI is still necessary, because someone can forget to install pre-commit.
""")

L.project(".pre-commit-config.yaml")

L.md("""
### Last files: what not to share, and the front door

`.gitignore` lists what Git must never record. The most important line is `.env`, the file where passwords live. **A password that was pushed to GitHub once is public forever**, even if you delete it in the next commit, because Git keeps the history. The only fix is to change the password.
""")
L.project(".gitignore")
L.project("README.md")

L.md("""
Look at what you have built:
""")
L.code("""
show_tree()
""")
L.code("""
terminal("ruff check .")
terminal("ruff format --check .");
""")
L.tests("13.1", "tests")

# ---------------------------------------------------------------- 14 transfer
L.md("""
---
## 14. Transfer challenge: a different problem, alone

You learned these tools on files. Now use them on something else, **without looking up**. This is the step that turns "I followed a course" into "I can do it".

**The task.** A server writes one line per event:

```
2026-01-03 ERROR payment refused
2026-01-03 INFO user logged in
```

Write:
1. A frozen dataclass `LogSummary` with `lines: int`, `by_level: dict[str, int]` and `invalid: int`.
2. A property `error_rate`: the number of `ERROR` lines divided by `lines`, and `0.0` if there are no lines.
3. A function `summarise(lines)` that accepts **any iterable of texts** (a list, a generator, an open file) and returns a `LogSummary`.

**Rules**
- A line is valid if it has at least 3 words and the second one is `DEBUG`, `INFO`, `WARNING` or `ERROR`.
- `lines` counts the valid lines only. Other lines count in `invalid`, except blank lines, which are ignored.
- Go through the lines only once.
""")

L.exercise(
    """
# Your code here. Start with the dataclass.
""",
    """
from collections import defaultdict
from collections.abc import Iterable

LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR"}


@dataclass(frozen=True, slots=True)
class LogSummary:
    lines: int
    by_level: dict[str, int]
    invalid: int

    @property
    def error_rate(self) -> float:
        if self.lines == 0:
            return 0.0
        return self.by_level.get("ERROR", 0) / self.lines


def summarise(lines: Iterable[str]) -> LogSummary:
    valid = invalid = 0
    by_level: dict[str, int] = defaultdict(int)
    for line in lines:
        words = line.split()
        if not words:
            continue
        if len(words) < 3 or words[1] not in LEVELS:
            invalid += 1
            continue
        valid += 1
        by_level[words[1]] += 1
    return LogSummary(valid, dict(by_level), invalid)
""",
)

L.check("14.1", "log summary", """
log = [
    "2026-01-03 ERROR payment refused", "2026-01-03 INFO user logged in", "",
    "garbage", "2026-01-04 INFO ok done", "2026-01-04 FATAL unknown level", "2026-01-04 DEBUG x",
]
result = summarise(log)
assert (result.lines, result.invalid) == (4, 2), f"got {result}"
assert result.by_level == {"ERROR": 1, "INFO": 2, "DEBUG": 1}
assert result.error_rate == 0.25
assert summarise(line for line in log) == result, "a generator must work too: read the lines only once"
assert summarise([]).error_rate == 0.0, "no lines: no division by zero"
""")

L.md("""
**Go deeper (optional).** Write three pytest tests for `summarise` in a file of your own, then break the function on purpose and see whether your tests notice.
""")

# ---------------------------------------------------------------- 15 quiz
L.md("""
---
## 15. Quiz
""")
L.quiz([
    {"q": "You run `git commit` on your laptop. Where is the new snapshot?",
     "options": {"A": "On GitHub and on your laptop", "B": "Only on your laptop", "C": "Only on GitHub"},
     "answer": "B", "why": "Commit is local. `git push` is what sends commits to GitHub.",
     "wrong": {"A": "Commit sends nothing. Run section 12 again and look at the fake GitHub after the commit.", "C": "Nothing goes to GitHub before `git push`."}},
    {"q": "What is a pull request?",
     "options": {"A": "The command that downloads the latest version", "B": "A request on GitHub to review a branch and merge it into another", "C": "A copy of a repository"},
     "answer": "B", "why": "It is a GitHub page about a branch: people review, CI checks, then someone merges.",
     "wrong": {"A": "That is `git pull`. The names are close, the ideas are not.", "C": "That is a clone (on your computer) or a fork (on GitHub)."}},
    {"q": "`def f(x: int)` is called with `f(\"hello\")`. What does plain Python do?",
     "options": {"A": "Raises a TypeError", "B": "Converts the text to a number", "C": "Runs the function anyway"},
     "answer": "C", "why": "Type hints are not checked at run time. Editors, type checkers and libraries like Pydantic use them.",
     "wrong": {"A": "Python never checks hints by itself. Look at `double(\"ha\")` in section 5.", "B": "Python does no conversion. Pydantic can, in notebook 4."}},
    {"q": "Why is a bare `except:` dangerous?",
     "options": {"A": "It is slow", "B": "It hides bugs, including your own typos", "C": "It does not work inside loops"},
     "answer": "B", "why": "It catches everything, so a mistake becomes a silent wrong result.",
     "wrong": {"A": "Speed is not the issue. Look at `size_of` in section 7: which bug stayed invisible?", "C": "It works everywhere, which is part of the problem."}},
    {"q": "You need to go through 10 million paths once. Best choice?",
     "options": {"A": "A list, because it is faster to write", "B": "A generator, because memory stays small", "C": "A dictionary, to find them again"},
     "answer": "B", "why": "One pass over many items is exactly what generators are for.",
     "wrong": {"A": "The list would hold all 10 million at once. Look at the measure in section 8.", "C": "You go through them once, so you never need to find them again."}},
    {"q": "All your tests pass and cover 100% of the lines. What do you know?",
     "options": {"A": "The code has no bugs", "B": "Every line ran at least once, and the checks you wrote are true", "C": "The code is ready for production"},
     "answer": "B", "why": "Coverage says that lines ran, not that the results were checked well. Mutation testing measures that.",
     "wrong": {"A": "Tests show the presence of bugs, never their absence.", "C": "The tests may miss important cases, as the planted bugs of section 9 showed."}},
    {"q": "What is the job of a lock file such as `uv.lock`?",
     "options": {"A": "It records the exact version of every installed package", "B": "It stops other people from editing the project", "C": "It stores passwords safely"},
     "answer": "A", "why": "`pyproject.toml` says what you accept, the lock file says exactly what you got.",
     "wrong": {"B": "Nothing is locked for people. The versions are.", "C": "Never put passwords in a file that Git records."}},
    {"q": "You pushed a password to GitHub by mistake. What do you do first?",
     "options": {"A": "Delete the file and commit again", "B": "Make the repository private", "C": "Change the password"},
     "answer": "C", "why": "It must be considered stolen. Change it first, clean up the history after.",
     "wrong": {"A": "The old commit still contains it, and anyone can read the history.", "B": "Robots read public repositories within minutes. It may already have been copied."}},
])

L.md("""
---
## 16. Interview questions

Answer **out loud**, in about one minute each, before opening. Then compare.
""")
L.fold("Why do you use type hints if Python ignores them?", """
They catch mistakes in the editor before running, they document what a function expects, and some libraries use them: FastAPI and Pydantic build their checks from them. In a team I would also run a type checker such as mypy or Pyright in the CI.
""")
L.fold("What is the difference between a list and a generator?", """
A list holds all its items in memory and can be read many times. A generator computes items one at a time and can be read once. I use a generator to go through many files, because memory stays constant. I use a list when I need to sort or reread.
""")
L.fold("How do you know that your tests are good?", """
Coverage tells me which lines ran, but not whether the result was checked. So I also ask: if I break this line, does a test fail? In my project I did it with planted bugs, which is called mutation testing. It showed me that I had missed a border case: a size just below 1 MiB was displayed as "1024.0 KiB".
""")
L.fold("Describe your workflow, from an idea to the main branch.", """
I create a branch, write the code with its tests, and run Ruff and pytest. pre-commit runs the quick checks at each commit. I push, open a pull request that says what changes and why, and the CI runs everything on a clean machine. When it is green and reviewed, I merge.
""")
L.fold("What is a mutable default argument, and why is it a problem?", """
Default values are created once, when the function is defined. If the default is a list, all the calls share the same list, so data leaks from one call to the next. The fix is to use None as the default and create the list inside the function.
""")

L.md("""
---
## 17. Keep this page

**The project recipe, for any new project**
1. `uv init --package my-project`, then `uv add --dev pytest ruff pre-commit`
2. Code in `src/`, tests in `tests/`, settings in `pyproject.toml`
3. Pure functions first, then a thin CLI or API on top
4. A test for each border: empty, one, the limit, an invalid value
5. `.gitignore` with `.env` **before** the first commit
6. CI from the first day

**Vocabulary**

| English | French | In one line |
|---|---|---|
| package | paquet | A folder of Python modules |
| virtual environment | environnement virtuel | Private libraries for one project |
| dependency | dépendance | A library your project needs |
| lock file | fichier de verrouillage | The exact versions installed |
| type hint | annotation de type | What a function expects and returns |
| exception | exception | An error that stops the normal flow |
| generator | générateur | Gives items one at a time |
| unit test | test unitaire | Checks one small piece of code |
| linter | analyseur de code | Finds suspicious code without running it |
| commit | commit | A local snapshot |
| pull request | demande de fusion | Asks to review and merge a branch |
| CI | intégration continue | Checks run on every push |

### Now, in your terminal

The notebook wrote the files. These steps make it a real repository. Do them by hand: this is the part you must know without help.

```bash
cd my_project
uv sync                          # creates .venv and uv.lock
uv run pytest
git init --initial-branch=main
git add .
git status                       # read the list: no .env, no .venv
git commit -m "Create the project skeleton"
uv run pre-commit install
```

Then create an empty repository on GitHub, follow the two lines it shows you (`git remote add...` and `git push...`), and look at the **Actions** tab: your CI is running. If you already have an OptiStore repository, copy the files into it on a new branch and open a pull request.

### Official documentation
- Python tutorial, chapters 6 (modules) and 9 (classes): https://docs.python.org/3/tutorial/
- pytest, "Get Started": https://docs.pytest.org
- Pro Git, chapters 1 to 3, free, also in French: https://git-scm.com/book
- uv, "Projects": https://docs.astral.sh/uv/
""")
L.code("""
progress()
""")
L.md("""
**Next: notebook 2.** You will hide the difference between a folder, AWS and Azure behind one interface, find duplicates without comparing every pair of files, and stop an attacker from reading files outside the folder.
""")
