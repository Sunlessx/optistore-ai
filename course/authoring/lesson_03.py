from builder import Lesson

lesson = L = Lesson("03", "database", "The database: SQL, SQLAlchemy and Alembic", uses=("matplotlib",))

L.md("""
# Notebook 3: The database

**Time:** about 3h. **You need:** notebooks 1 and 2 finished.

Your program forgets everything when it stops. In this notebook it gets a memory. You will write SQL by hand first, because every tool in this field sits on top of it, and because it is asked in almost every interview. Then you will use SQLAlchemy and Alembic, as professional teams do.

**You will be able to explain**
- why a database, and not a JSON file
- `SELECT`, `WHERE`, `GROUP BY`, `HAVING`, `JOIN`, and the order in which they really run
- how SQL injection works and how to stop it
- what an index is, when it helps, and what it costs
- what a transaction protects you from
- what an ORM does for you, what it hides, and the famous "N+1" problem
- how a team changes a database that already contains data
""")
L.code("""
import os
import sqlite3
import time

from coursekit import (
    add_dependencies, catch_up, check, check_mutants, check_quiz, playground, progress,
    project_dir, run_tests, setup, show_tree, terminal,
)

setup("03")
""")
L.md("""
**Warm-up, from memory:**
1. Why do we group files by size before hashing them?
2. Two files have different hashes. Are their contents *very* different?
3. In the quarantine, which comes first, the label or the move? Why?
""")
L.fold("Answers", """
1. A file whose size is unique cannot have a duplicate, so we avoid reading it.
2. We don't know. One changed character gives a completely different hash.
3. The label. If the program stops between the two steps, no file is left without an origin.
""")

# ------------------------------------------------------------------ 1
L.md("""
---
## 1. Why not simply a JSON file?

It would be the easiest way to remember our files. Let's try, and let the power go out while we save.
""")
L.code("""
import json

lab = playground()
path = lab / "files.json"
path.write_text(json.dumps([{"key": "a.pdf", "size": 100}, {"key": "b.pdf", "size": 200}]))

def save_and_crash(path, files):
    text = json.dumps(files)
    with path.open("w") as stream:          # "w" empties the file first!
        stream.write(text[:30])
        raise RuntimeError("power cut")

try:
    save_and_crash(path, [{"key": "a.pdf", "size": 100}, {"key": "c.pdf", "size": 300}])
except RuntimeError as error:
    print("!!", error)

print("on the disk now:", path.read_text())
""")
L.md("""
Everything is lost: the new data **and the old data**. A database is a program whose job is to make this impossible. It gives four guarantees, known as **ACID**:

| Letter | Guarantee | For us |
|---|---|---|
| **A**tomicity | A group of changes happens completely or not at all | A power cut in the middle of a scan leaves the old state, intact |
| **C**onsistency | The rules you wrote are always respected | Never two files with the same key in one location |
| **I**solation | People working at the same time don't see each other's half-finished work | You browse your files while a scan is writing |
| **D**urability | What was confirmed survives a crash | "Scan done" really means done |

And there is more: a JSON file must be loaded completely to find one line. A database finds one row among ten million in less than a millisecond (section 5).

### Which database?

| | What it is | Best for |
|---|---|---|
| **SQLite** (we start here) | A library. The whole database is **one file**, no server | One machine, applications, tests. It is inside every phone |
| **PostgreSQL** (later) | A server | Many users writing at the same time. The usual choice for a web product |
| **MongoDB** and other "NoSQL" | Stores documents without fixed columns | Data whose shape changes a lot. You give up part of the guarantees and of SQL |
| **Vector databases** | Search by similarity | Notebook 5 |

**Why SQLite first, and PostgreSQL later?** SQLite needs no installation, and thanks to SQLAlchemy the same Python code will work on both. We will switch when we have a real reason: several people writing at once.
""")

# ------------------------------------------------------------------ 2
L.md("""
---
## 2. SQL by hand

**Definitions.** A **table** is like a sheet with fixed columns. A **row** is one thing (one file). A **column** is one property (its size), with a type. **SQL** is the language to ask questions: you describe *what* you want, and the database decides *how* to find it.

Let's create a small company's files.
""")
L.code('''
db = sqlite3.connect(":memory:")            # a database in memory, perfect for learning

db.executescript("""
CREATE TABLE files (
    id        INTEGER PRIMARY KEY,
    key       TEXT    NOT NULL,
    extension TEXT    NOT NULL,
    size      INTEGER NOT NULL,
    year      INTEGER NOT NULL,
    sha256    TEXT
);
INSERT INTO files (key, extension, size, year, sha256) VALUES
    ('legal/contract.pdf',      '.pdf',   800, 2021, 'aaa'),
    ('legal/contract_copy.pdf', '.pdf',   800, 2024, 'aaa'),
    ('finance/budget_v1.xlsx',  '.xlsx',  150, 2023, NULL),
    ('finance/budget_v2.xlsx',  '.xlsx',  160, 2025, NULL),
    ('media/launch.mp4',        '.mp4',  9000, 2022, NULL),
    ('media/interview.mp4',     '.mp4',  7000, 2025, NULL),
    ('media/logo.png',          '.png',    40, 2021, 'bbb'),
    ('web/logo.png',            '.png',    40, 2022, 'bbb'),
    ('mail/logo.png',           '.png',    40, 2023, 'bbb'),
    ('notes/todo.txt',          '.txt',     2, 2025, NULL);
""")

def show(query, values=()):
    """Run a query and print the result as a table."""
    cursor = db.execute(query, values)
    names = [column[0] for column in cursor.description]
    rows = cursor.fetchall()
    widths = [max(len(str(value)) for value in column) for column in zip(names, *rows)]
    for row in (names, ["-" * width for width in widths], *rows):
        print("  ".join(str(value).ljust(width) for value, width in zip(row, widths)))

show("SELECT key, size FROM files WHERE extension = '.pdf'")
''')
L.md("""
Read it like a sentence: *select* the key and the size, *from* the table files, *where* the extension is .pdf.

| Piece | Role | Example |
|---|---|---|
| `SELECT` | Which columns | `SELECT key, size` (`*` means all) |
| `FROM` | Which table | `FROM files` |
| `WHERE` | Which rows | `WHERE size > 100 AND year < 2023` |
| `ORDER BY` | In which order | `ORDER BY size DESC` (biggest first) |
| `LIMIT` | How many | `LIMIT 3` |

### Exercise 2.1

Show the `key` and the `size` of the **3 largest files**, largest first. Write your query between the quotes.
""")

L.code('''
def compare(query, expected):
    """Used by the checks: explains what is different."""
    assert "____" not in query, "____"
    rows = db.execute(query).fetchall()
    assert rows == expected, f"expected {expected}\\nyour query gives {rows}"
''')
L.exercise('''
largest = """
____
"""
show(largest) if "____" not in largest else print("write the query first")
''', '''
largest = """
SELECT key, size
FROM files
ORDER BY size DESC
LIMIT 3
"""
show(largest) if "____" not in largest else print("write the query first")
''')
L.check("2.1", "the 3 largest files", """
compare(largest, [("media/launch.mp4", 9000), ("media/interview.mp4", 7000), ("legal/contract.pdf", 800)])
""")
L.md("""
### Grouping

`GROUP BY` puts the rows with the same value in one box, and gives **one line per box**. For each box you compute something: `COUNT(*)`, `SUM(size)`, `MAX(year)`, `AVG(size)`.

It is the same idea as our dictionary of boxes in notebook 2. The database does it for you.
""")
L.code('''
show("""
SELECT year, COUNT(*) AS how_many, MAX(size) AS biggest
FROM files
GROUP BY year
ORDER BY year
""")
''')
L.md("""
### Exercise 2.2

For each `extension`: the extension, the number of files, and the total size. Biggest total first.
""")
L.exercise('''
by_type = """
____
"""
show(by_type) if "____" not in by_type else print("write the query first")
''', '''
by_type = """
SELECT extension, COUNT(*), SUM(size)
FROM files
GROUP BY extension
ORDER BY SUM(size) DESC
"""
show(by_type) if "____" not in by_type else print("write the query first")
''')
L.check("2.2", "size by type", """
compare(by_type, [(".mp4", 2, 16000), (".pdf", 2, 1600), (".xlsx", 2, 310), (".png", 3, 120), (".txt", 1, 2)])
""")
L.md("""
### The trap: the order in which SQL really runs

You *write* `SELECT` first, but the database runs it almost last:

```
FROM  ->  WHERE  ->  GROUP BY  ->  HAVING  ->  SELECT  ->  ORDER BY  ->  LIMIT
```

So `WHERE` runs **before** the boxes exist. You can't write `WHERE COUNT(*) > 1`. To filter the *boxes*, there is another word: `HAVING`.

- `WHERE` filters **rows**, before grouping.
- `HAVING` filters **groups**, after grouping.

### Another trap: NULL

`NULL` means "unknown". It is not zero and not an empty text. **Predict** the three numbers:
""")
L.code('''
show("""
SELECT
    COUNT(*)      AS all_rows,
    COUNT(sha256) AS with_a_hash,
    (SELECT COUNT(*) FROM files WHERE sha256 = NULL) AS equals_null
FROM files
""")
''')
L.md("""
- `COUNT(*)` counts rows. `COUNT(column)` counts the rows where the column is **not** NULL.
- `sha256 = NULL` is never true. "Is this unknown value equal to that unknown value?" Unknown! Write `IS NULL` or `IS NOT NULL`.

### Exercise 2.3: the heart of OptiStore in one query

Find the duplicates. For each `sha256` that appears **more than once**: the hash, the number of files, and the **reclaimable size** (all the copies except one). Biggest waste first. Ignore the files without a hash.

All the files with the same hash have the same size, so `MAX(size)` or `MIN(size)` gives the size of one copy.
""")
L.exercise('''
duplicates = """
____
"""
show(duplicates) if "____" not in duplicates else print("write the query first")
''', '''
duplicates = """
SELECT sha256, COUNT(*), (COUNT(*) - 1) * MAX(size)
FROM files
WHERE sha256 IS NOT NULL
GROUP BY sha256
HAVING COUNT(*) > 1
ORDER BY (COUNT(*) - 1) * MAX(size) DESC
"""
show(duplicates) if "____" not in duplicates else print("write the query first")
''')
L.hints(
    "The structure is SELECT, FROM, WHERE (ignore NULL), GROUP BY, HAVING (more than one), ORDER BY.",
    "With 3 copies of 40 bytes, you can reclaim 2 × 40. So: `(COUNT(*) - 1) * MAX(size)`.",
)
L.check("2.3", "duplicates in SQL", """
compare(duplicates, [("aaa", 2, 800), ("bbb", 3, 80)])
""")

# ------------------------------------------------------------------ 3 relations
L.md("""
---
## 3. Several tables, and JOIN

Files belong to a location (a folder, a bucket). Where do we write the name of the location?

**Bad idea: repeat it on every row.** If "Paris office" is written on 50,000 rows and you rename it, you must change 50,000 rows. If the program stops halfway, half your data disagrees with the other half.

**Good idea: one fact, one place.** Put the locations in their own table. Each file only stores the *number* of its location. This way of organising tables is called **normalisation**.

- **Primary key**: the column that identifies a row. `locations.id`
- **Foreign key**: a column that contains the primary key of another table. `files.location_id`
- **Constraint**: a rule that the database enforces, whatever your code does: `NOT NULL`, `UNIQUE`, foreign keys.

![The three tables of OptiStore](../assets/03_tables.svg)
""")
L.code('''
db.executescript("""
CREATE TABLE locations (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
INSERT INTO locations (id, name) VALUES (1, 'Paris office'), (2, 'Marketing'), (3, 'New bucket');

ALTER TABLE files ADD COLUMN location_id INTEGER REFERENCES locations(id);
UPDATE files SET location_id = 1;
UPDATE files SET location_id = 2 WHERE key LIKE 'media/%' OR key LIKE 'web/%';
""")

show("""
SELECT files.key, locations.name
FROM files
JOIN locations ON locations.id = files.location_id
WHERE files.extension = '.png'
""")
''')
L.md("""
`JOIN ... ON` glues the rows of two tables together when the condition is true.

| | Keeps |
|---|---|
| `JOIN` (or `INNER JOIN`) | Only the rows that have a partner on both sides |
| `LEFT JOIN` | **All** the rows of the left table. If there is no partner, the other columns are NULL |

### Exercise 3.1

For **every** location, show its name and its number of files, in alphabetical order of name. "New bucket" has no file yet, and it must appear with `0`.

*Careful with what you count.* Read again the difference between `COUNT(*)` and `COUNT(column)`.
""")
L.exercise('''
per_location = """
____
"""
show(per_location) if "____" not in per_location else print("write the query first")
''', '''
per_location = """
SELECT locations.name, COUNT(files.id)
FROM locations
LEFT JOIN files ON files.location_id = locations.id
GROUP BY locations.id
ORDER BY locations.name
"""
show(per_location) if "____" not in per_location else print("write the query first")
''')
L.hints(
    "Start from the table that must be complete: `FROM locations LEFT JOIN files ON ...`. Then one group per location.",
    "For \"New bucket\", the LEFT JOIN produces one row full of NULL. `COUNT(*)` counts this row, `COUNT(files.id)` doesn't.",
)
L.check("3.1", "LEFT JOIN", """
if "____" not in per_location:
    rows = dict(db.execute(per_location).fetchall())
    assert "New bucket" in rows, "a location without files must appear: which JOIN keeps everything on the left?"
    assert rows["New bucket"] == 0, "it says 1: COUNT(*) also counts the row full of NULL"
compare(per_location, [("Marketing", 4), ("New bucket", 0), ("Paris office", 6)])
""")
L.md("""
### A SQLite surprise

**Predict:** location 99 does not exist. Will the database refuse this file?
""")
L.code("""
def add_orphan():
    try:
        db.execute("INSERT INTO files (key, extension, size, year, location_id) VALUES ('x', '.x', 1, 2025, 99)")
        print("accepted!")
    except sqlite3.IntegrityError as error:
        print("refused:", error)
    db.rollback()

add_orphan()
db.execute("PRAGMA foreign_keys = ON")
add_orphan()
""")
L.md("""
For historical reasons, **SQLite ignores foreign keys unless you ask, on each connection**. PostgreSQL always checks them. You will see this `PRAGMA` line again in our project. Many people only discover it after months of broken data.
""")

# ------------------------------------------------------------------ 4 injection
L.md("""
---
## 4. SQL injection: when data becomes code

Here is a search box, written the wrong way: it glues the user's text into the query.
""")
L.code('''
def unsafe_search(word):
    return db.execute(f"SELECT key FROM files WHERE key LIKE '%{word}%'").fetchall()

print(unsafe_search("budget"))
print()
print(unsafe_search("' UNION SELECT 'STOLEN: ' || name FROM locations --"))
''')
L.md("""
The user typed a quote `'`, which closed our text. The rest was understood as **SQL code**, and read *another table*. With passwords instead of location names, the whole company is exposed. This is **SQL injection**, one of the oldest and most expensive security holes on the web.

**The fix: never build a query with an f-string or `+`.** Write a `?` and give the value separately. The database receives the code and the data by two different roads, so data can never become code.

(In notebook 12 you will meet its modern cousin, *prompt injection*, where a document gives orders to an AI. The idea is the same: data that is taken for instructions. The defence is much harder.)
""")
L.exercise("""
def safe_search(word):
    return db.execute("SELECT key FROM files WHERE key LIKE ____", (____,)).fetchall()
""", """
def safe_search(word):
    return db.execute("SELECT key FROM files WHERE key LIKE ?", (f"%{word}%",)).fetchall()
""")
L.hints("The `%` signs belong to the *value*, not to the query. So the value is `f\"%{word}%\"`, and the query only contains `?`.")
L.check("4.1", "no more injection", """
assert safe_search("budget") == [("finance/budget_v1.xlsx",), ("finance/budget_v2.xlsx",)]
assert safe_search("' UNION SELECT name FROM locations --") == []
assert safe_search("l'été") == [], "a normal French word with an apostrophe must not crash"
""")

# ------------------------------------------------------------------ 5 index
L.md("""
---
## 5. Indexes: finding without reading everything

How do you find "photosynthesis" in a 900-page biology book? You don't read it from page 1. You open the **index** at the end, which is sorted, and it tells you the page.

A database index is the same thing: a sorted copy of one column, with the position of each row. Technically it is a **B-tree**, a tree that is very wide and very flat: three or four steps are enough for millions of rows.

Without an index, the database reads **every row**. This is a *full scan*. Let's measure, with 300,000 files.
""")
L.code("""
big = sqlite3.connect(":memory:")
big.execute("CREATE TABLE files (id INTEGER PRIMARY KEY, key TEXT, sha256 TEXT, size INTEGER)")
rows = ((f"folder{n % 500}/file{n}.pdf", f"{n * 7919 % 299_993:064x}", n % 90_000) for n in range(300_000))
big.executemany("INSERT INTO files (key, sha256, size) VALUES (?, ?, ?)", rows)

def measure(label):
    wanted = (f"{12345:064x}",)
    query = "SELECT key FROM files WHERE sha256 = ?"
    started = time.perf_counter()
    for _ in range(20):
        big.execute(query, wanted).fetchall()
    milliseconds = (time.perf_counter() - started) / 20 * 1000
    plan = big.execute("EXPLAIN QUERY PLAN " + query, wanted).fetchone()[3]
    print(f"{label:<14} {milliseconds:8.3f} ms    plan: {plan}")
    return milliseconds

before = measure("without index")
big.execute("CREATE INDEX files_sha256 ON files (sha256)")
after = measure("with index")
print(f"about {before / after:,.0f} times faster")
""")
L.md("""
`EXPLAIN QUERY PLAN` shows how the database will work. **SCAN** means "I read everything". **SEARCH ... USING INDEX** means "I go straight to the right place". When a query is slow, this is the first thing to look at.

### So, an index on every column?

**No.** Each index must be updated at every `INSERT`. Let's measure the price.
""")
L.code("""
def time_inserts(index_count):
    test = sqlite3.connect(":memory:")
    test.execute("CREATE TABLE files (id INTEGER PRIMARY KEY, a TEXT, b TEXT, c TEXT, d TEXT)")
    for column in "abcd"[:index_count]:
        test.execute(f"CREATE INDEX index_{column} ON files ({column})")
    values = [tuple(f"{(n * factor) % 100_003:06d}" for factor in (7919, 104_729, 1299, 15_485)) for n in range(100_000)]
    started = time.perf_counter()
    test.executemany("INSERT INTO files (a, b, c, d) VALUES (?, ?, ?, ?)", values)
    return time.perf_counter() - started

for index_count in (0, 1, 4):
    print(f"{index_count} indexes: {time_inserts(index_count):.2f} s to add 100,000 rows")
""")
L.md("""
**When to create an index**

| Yes | No |
|---|---|
| Columns in your frequent `WHERE`, `JOIN` and `ORDER BY` | Tables of a few hundred rows |
| Foreign keys (we often ask "all the files of this location") | Columns with 2 or 3 different values, like `is_present` |
| | "Just in case" |

A `PRIMARY KEY` and a `UNIQUE` rule already come with an index.

**A detail interviewers like:** an index on two columns `(location_id, key)` works like a phone book sorted by last name, *then* first name. It helps to find a last name, or a last name + first name. It does not help to find a first name alone.
""")

# ------------------------------------------------------------------ 6 transactions
L.md("""
---
## 6. Transactions: all or nothing

A **transaction** groups several changes. At the end you say `COMMIT` (keep everything) or `ROLLBACK` (cancel everything). If the program dies in the middle, the database does the rollback itself.

Same story as the JSON file, with a very different ending:
""")
L.code("""
db.commit()
count = "SELECT COUNT(*) FROM files"
print("before:", db.execute(count).fetchone()[0], "files")

try:
    with db:                                     # commit at the end, or rollback if there is an error
        db.execute("DELETE FROM files WHERE extension = '.png'")
        print("inside:", db.execute(count).fetchone()[0], "files")
        raise RuntimeError("power cut")
except RuntimeError as error:
    print("!!", error)

print("after :", db.execute(count).fetchone()[0], "files")
""")
L.md("""
### Transactions are also about speed

A commit means "this is safe on the disk now", and the database must really wait for the disk. **Predict:** 1,000 rows, with one commit per row, or one commit at the end. Which one wins, and by how much?
""")
L.code("""
def insert_rows(commit_every):
    database = sqlite3.connect(playground("-commit") / "test.db")
    database.execute("CREATE TABLE t (n INTEGER)")
    started = time.perf_counter()
    for number in range(1, 1001):
        database.execute("INSERT INTO t VALUES (?)", (number,))
        if number % commit_every == 0:
            database.commit()
    seconds = time.perf_counter() - started
    database.close()
    return seconds

for commit_every in (1, 100, 1000):
    print(f"commit every {commit_every:>4} rows: {insert_rows(commit_every) * 1000:7.1f} ms")
""")
L.md("""
So why not one single commit at the end of a scan? Because if the program stops after two hours, you lose two hours. Our scanner commits **every 100 files**: almost as fast, and at most 100 files to redo. This balance between speed and safety is a decision you will meet everywhere.
""")

# ------------------------------------------------------------------ 7 ORM
L.md("""
---
## 7. ORM: from rows to objects

With `sqlite3` you receive tuples: `row[3]`. Is that the size or the year? You also write the same `INSERT` again and again. An **ORM** (*object-relational mapper*) connects classes with tables: a class is a table, an object is a row, an attribute is a column.

### A tiny ORM from scratch

No magic. An ORM reads your class and writes SQL:
""")
L.code("""
from dataclasses import dataclass, fields

@dataclass
class Book:
    title: str
    pages: int

SQL_TYPES = {str: "TEXT", int: "INTEGER"}

def create_table(cls):
    columns = ", ".join(f"{field.name} {SQL_TYPES[field.type]}" for field in fields(cls))
    return f"CREATE TABLE {cls.__name__.lower()} ({columns})"

def insert(item):
    names = [field.name for field in fields(item)]
    sql = f"INSERT INTO {type(item).__name__.lower()} ({', '.join(names)}) VALUES ({', '.join('?' for _ in names)})"
    return sql, [getattr(item, name) for name in names]

def select_all(connection, cls):
    names = ", ".join(field.name for field in fields(cls))
    return [cls(*row) for row in connection.execute(f"SELECT {names} FROM {cls.__name__.lower()}")]

library = sqlite3.connect(":memory:")
print(create_table(Book))
library.execute(create_table(Book))
library.execute(*insert(Book("Dune", 896)))
print(select_all(library, Book))
""")
L.md("""
(Here the f-strings are safe: they contain names from *our* code, never a value from a user. The values go through `?`.)

**SQLAlchemy** is this idea with twenty years of work: relations, transactions, every database, and protection against injection.

| | Good at | Limits |
|---|---|---|
| **SQLAlchemy 2** (our choice) | Complete, works with every framework, close to SQL | Takes time to learn |
| Django ORM | Simple, very productive | Only inside Django |
| SQLModel | SQLAlchemy + Pydantic, less code | Younger. You need SQLAlchemy for the hard parts anyway |
| Raw SQL | Full control, best for big reports | Repetitive for everyday work |

### The tables of OptiStore

`mapped_column` describes a column, and the type hint gives its type: `Mapped[str]` cannot be NULL, `Mapped[str | None]` can.

First, a trap with dates that catches almost everybody. **Predict** what comes back:
""")
L.code("""
add_dependencies("sqlalchemy>=2.0", "alembic>=1.13")
""")
L.code("""
from datetime import UTC, datetime
from sqlalchemy import DateTime, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

class DemoBase(DeclarativeBase):
    pass

class Event(DemoBase):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

demo_engine = create_engine("sqlite://")
DemoBase.metadata.create_all(demo_engine)

now = datetime.now(UTC)
with Session(demo_engine) as session:
    session.add(Event(at=now))
    session.commit()
with Session(demo_engine) as session:
    read = session.scalar(select(Event)).at

print("saved:", now)
print("read :", read)
try:
    print(now > read)
except TypeError as error:
    print("TypeError:", error)
""")
L.md("""
SQLite has no real date type: it stores a text, and the time zone is lost. A date without a zone is called **naive**, and Python refuses to compare it with a real one. For us it is serious: we compare the date on the disk with the date in the database to know whether a file changed.

The solution is our own column type, `UtcDateTime`. It converts to UTC when saving, and puts the zone back when reading. It also **refuses** naive dates: better an error today than a wrong hour in six months.
""")
L.project("src/optistore/db/__init__.py")
L.project("src/optistore/db/models.py", end="class ScanStatus", part=1)

L.md("""
### Exercise 7.1: the models

Look at the drawing of section 3 again and complete the classes. What you need:

| You want | You write |
|---|---|
| A primary key | `mapped_column(primary_key=True)` |
| A column that may be empty | `Mapped[str \\| None]` |
| A foreign key | `mapped_column(ForeignKey("locations.id", ondelete="CASCADE"))` |
| A value by default | `mapped_column(default=0)` |
| An index | `mapped_column(index=True)` |
| A rule on two columns together | `__table_args__ = (UniqueConstraint("a", "b"),)` |

`ondelete="CASCADE"` means: when a location is deleted, the database deletes its rows too. (Rows in our database, never real files.)
""")
L.project(
    "src/optistore/db/models.py", start="class ScanStatus", end="class TextChunk", part=2,
    blanks=[
        ('    __table_args__ = (UniqueConstraint("location_id", "key"),)', '    __table_args__ = (____,)  # a key appears only once in each location'),
        ('    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"))\n    key: Mapped[str]\n',
         '    location_id: Mapped[int] = mapped_column(____)  # points to locations.id, with CASCADE\n    key: Mapped[str]\n'),
        ('    sha256: Mapped[str | None] = mapped_column(index=True)\n', '    sha256: Mapped[____] = mapped_column(____)  # may be empty, and we search by hash\n'),
        ('    is_present: Mapped[bool] = mapped_column(default=True)\n', '    is_present: Mapped[bool] = mapped_column(____)  # true by default\n'),
    ],
)
L.md("""
Choices to understand in this file:

| Line | Why |
|---|---|
| `size: ... BigInteger` | In PostgreSQL a normal integer stops at 2.1 billion, about 2 GB. A bigger video would crash the scan. |
| `status: Mapped[str]` and not a database enum | Adding a value to a database enum needs a migration. A text is simpler, and `StrEnum` protects the Python side. |
| `is_present` and not deleting the row | A file that disappeared is information: when did we last see it? |
| `relationship(back_populates=...)` | Not a column. It lets you write `location.files` and `file.location` in Python. |
""")
L.project("src/optistore/db/session.py")
L.md("""
**New words**
- **Engine**: knows how to connect. One for the whole program.
- **Session**: a workspace. It remembers the objects you loaded and changed, and sends the SQL when you `commit()`. Short life: one per task.
- **WAL** (*write-ahead log*): a SQLite mode where people can read while someone writes. Without it, browsing your files during a scan could fail with "database is locked".
""")
L.check("7.1", "the models", """
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

engine = make_engine("sqlite://")
Base.metadata.create_all(engine)
columns = {column["name"]: column for column in inspect(engine).get_columns("files")}
assert columns["sha256"]["nullable"] and not columns["key"]["nullable"]
assert ["sha256"] in [index["column_names"] for index in inspect(engine).get_indexes("files")], "sha256 needs an index"
assert inspect(engine).get_unique_constraints("files")[0]["column_names"] == ["location_id", "key"]
foreign_key = inspect(engine).get_foreign_keys("files")[0]
assert foreign_key["referred_table"] == "locations"
assert foreign_key["options"].get("ondelete") == "CASCADE"

details = {"extension": ".txt", "size": 1, "modified_at": datetime.now(UTC)}
with make_session_factory(engine)() as session:
    place = Location(name="demo", kind="local", uri="/demo", files=[File(key="a.txt", **details)])
    session.add(place)
    session.commit()
    assert place.files[0].is_present is True, "is_present must be true by default"
    session.add(File(location=place, key="a.txt", **details))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
    else:
        raise AssertionError("the same key was accepted twice in one location")
    session.delete(place)
    session.commit()
    assert session.scalars(select(File)).all() == [], "deleting a location must delete its files"
engine.dispose()
""")

L.md("""
### What the session does for you

Let's watch the SQL that SQLAlchemy writes. **Predict:** how many `UPDATE` statements for three changes on the same object?
""")
L.code("""
from sqlalchemy import event

engine = make_engine("sqlite://")
Base.metadata.create_all(engine)
new_session = make_session_factory(engine)

statements = []

@event.listens_for(engine, "before_cursor_execute")
def remember(connection, cursor, statement, *rest):
    statements.append(" ".join(statement.split()))

with new_session() as session:
    place = Location(name="demo", kind="local", uri="/demo")
    session.add(place)
    session.commit()

    statements.clear()
    place.name = "first name"
    place.name = "second name"
    place.uri = "/new"
    print("before commit:", len(statements), "statements sent")
    session.commit()
    print("after commit :", statements)

    same = session.get(Location, place.id)
    print("same object in memory:", same is place)
""")
L.md("""
- **Unit of work:** the session waits, then sends one `UPDATE` with everything that changed.
- **Identity map:** inside one session, one row is one object. Asking twice for location 1 gives you the *same* Python object.

### The N+1 problem

This is *the* interview question about ORMs. We have 31 locations and we want to know how many files each one has.
""")
L.code("""
from sqlalchemy.orm import selectinload

with new_session() as session:
    for number in range(30):
        files = [
            File(key=f"{n}.txt", extension=".txt", size=n, modified_at=datetime.now(UTC)) for n in range(5)
        ]
        session.add(Location(name=f"L{number}", kind="local", uri=f"/{number}", files=files))
    session.commit()

def count_queries(query):
    statements.clear()
    with new_session() as session:
        total = sum(len(location.files) for location in session.scalars(query))
    return total, len(statements)

print("simple loop :  %d files, %d queries" % count_queries(select(Location)))
print("selectinload:  %d files, %d queries" % count_queries(select(Location).options(selectinload(Location.files))))
""")
L.md("""
The innocent `location.files` sends a query **at each turn of the loop**: 1 query for the list + 31 for the details. That is N+1. On your laptop you notice nothing. On a server where each query takes 5 ms, 1,000 locations take 5 seconds.

`selectinload` says "I will need the files of all of them": 2 queries, whatever the number. **The danger of an ORM is that it hides SQL.** That is why you learned SQL first, and why you should look at the queries when a page is slow.
""")

# ------------------------------------------------------------------ 8 reports
L.md("""
---
## 8. Asking questions with SQLAlchemy

The words are the same as in SQL, in the same places:

| SQL | SQLAlchemy |
|---|---|
| `SELECT key, size FROM files` | `select(File.key, File.size)` |
| `WHERE size > 100 AND is_present` | `.where(File.size > 100, File.is_present)` |
| `GROUP BY extension` | `.group_by(File.extension)` |
| `HAVING COUNT(*) > 1` | `.having(func.count() > 1)` |
| `ORDER BY size DESC LIMIT 10` | `.order_by(File.size.desc()).limit(10)` |
| `COUNT(*)`, `SUM(size)` | `func.count()`, `func.sum(File.size)` |

And to run it:

| You want | You write |
|---|---|
| A list of objects | `session.scalars(select(File)).all()` |
| Rows with several columns | `session.execute(select(File.key, File.size)).all()` |
| One single value | `session.scalar(select(func.count())...)` |
| An object by its primary key | `session.get(File, 12)` |

### Exercise 8.1: the reports

You already wrote these queries in SQL in section 2. Translate them. **Every report must ignore the files that are no longer present.**
""")
L.project(
    "src/optistore/db/reports.py",
    blanks=[
        ("    query = select(File).where(File.is_present).order_by(File.size.desc(), File.key).limit(limit)\n", "    query = ____  # the largest first; same size: alphabetical; only `limit` files\n"),
        ("""        select(File.extension, func.count(), total_bytes)
        .where(File.is_present)
        .group_by(File.extension)
""", """        select(____)  # the extension, the number of files, the total size
        .where(____)
        .group_by(____)
"""),
        ("        select(File.sha256).where(*in_location).group_by(File.sha256).having(func.count() > 1)", "        select(File.sha256).where(*in_location).group_by(File.sha256).having(____)"),
    ],
)
L.md("""
**`COALESCE(SUM(size), 0)`** in `totals`: the sum of zero rows is not 0, it is NULL. `COALESCE` returns the first value that is not NULL. Without it, an empty database would show "None bytes". Another border case.

**`duplicate_files` has a query inside a query.** The inner one finds the hashes that repeat, the outer one loads all the files with these hashes. Two steps in Python would have worked too, but the database does it in one trip.
""")
L.project("tests/conftest.py")
L.project("tests/test_db.py")
L.tests("8.1", "tests/test_db.py")
L.md("""
`conftest.py` is a special name for pytest: its fixtures are available in every test file, without importing them. And look at `test_orm_and_raw_sql_agree`: it checks the ORM against SQL written by hand. When you doubt a query, write it a second way and compare.
""")

# ------------------------------------------------------------------ 9 alembic
L.md("""
---
## 9. Alembic: changing a database that is already in use

`create_all()` creates the missing tables. But it never *changes* an existing one. Next month you add a column to `File`. What happens to the users who already have a database full of data?
""")
L.code("""
os.environ["OPTISTORE_DATABASE_URL"] = f"sqlite:///{(playground('-old') / 'old.db').as_posix()}"
old = create_engine(os.environ["OPTISTORE_DATABASE_URL"])
with old.begin() as connection:
    connection.execute(text("CREATE TABLE files (id INTEGER PRIMARY KEY, key TEXT)"))     # last month
    connection.execute(text("INSERT INTO files (key) VALUES ('precious.pdf')"))

Base.metadata.create_all(old)                                                           # today
try:
    with Session(old) as session:
        session.scalars(select(File)).all()
except Exception as error:
    print(str(error).splitlines()[0])
old.dispose()
""")
L.md("""
The code expects columns that the old table doesn't have. Deleting the database and starting again is not an option when it contains a customer's data.

A **migration** is a small Python file that says how to go from one version of the tables to the next (`upgrade`) and back (`downgrade`). The files are numbered, saved in Git, and each database remembers which one it is at. It is Git for the *shape* of your data.

**Alembic** does this for SQLAlchemy. It needs three setup files:
""")
L.project("alembic.ini")
L.project("migrations/env.py")
L.project("migrations/script.py.mako")
L.md("""
You will write `env.py` once per project, and rarely open it again. Three points to understand:
- `target_metadata=Base.metadata` tells Alembic what the tables *should* look like: your models.
- `render_as_batch=True`: SQLite can't change most things in an existing table. Alembic then builds a new table, copies the data, and swaps them.
- `render_item`: a migration is history. It must still work in two years, even if our `UtcDateTime` class is renamed, so it must not import our code.

Now the magic moment. Alembic compares your models with the (empty) database, and writes the migration:
""")
L.code("""
database = playground("-inventory") / "inventory.db"
os.environ["OPTISTORE_DATABASE_URL"] = f"sqlite:///{database.as_posix()}"

versions = project_dir() / "migrations" / "versions"
versions.mkdir(exist_ok=True)
if not list(versions.glob("0001*")):
    terminal("alembic revision --autogenerate --rev-id 0001 -m inventory")
    terminal("ruff format migrations")

print((versions / "0001_inventory.py").read_text()[:1500])
""")
L.files.append("migrations/versions/0001_inventory.py")
L.md("""
**Always read a generated migration.** Alembic guesses, and it can guess wrong. The classic: you rename a column, and Alembic sees "one column deleted, one column added". Applied without reading, it **destroys the data** of that column.

Apply it, look, go back, and apply it again:
""")
L.code("""
def tables():
    engine = create_engine(os.environ["OPTISTORE_DATABASE_URL"])
    names = sorted(inspect(engine).get_table_names())
    engine.dispose()
    return names

terminal("alembic upgrade head")
print("tables:", tables())
terminal("alembic current")
terminal("alembic downgrade base")
print("tables:", tables())
terminal("alembic upgrade head");
""")
L.md("""
`alembic_version` is a small table where the database remembers its version.

The next test compares the migrations with the models. If someone changes a model and forgets the migration, the CI turns red. It is one of the most useful tests in a real project, and few people write it.
""")
L.project("tests/test_migrations.py")
L.tests("9.1", "tests/test_migrations.py")

# ------------------------------------------------------------------ 10 scanner
L.md("""
---
## 10. The scanner: keeping the memory up to date

We have a storage (notebook 2) and a database. The **scanner** connects them. The first scan is easy: save everything. The interesting question is the **second** scan. On a folder with 100,000 files where 12 changed, we don't want to read everything again.

For each file, there are four cases:

| On the disk | In the database | It is | We do |
|---|---|---|---|
| Yes | No | **new** | Add it, read its text |
| Yes | Yes, same size and date | **unchanged** | Nothing |
| Yes | Yes, different size or date | **changed** | Update it, read it again |
| No | Yes | **missing** | Mark it, but keep the row |

**How sure is "same size and same date"?** Not 100%: a program can change a file and put the old date back. A new hash each time would be certain, but it means reading everything. `git status`, `rsync` and most backup tools accept the same compromise. Knowing the limit of your method and saying it is part of the job.

**Idempotent.** Running the scan twice must give the same result as running it once. An operation with this property is called *idempotent*. It is precious: after a crash, you simply start again.
""")
L.project("src/optistore/storage/factory.py")
L.md("""
A **factory** is a function that chooses which class to create. This is the only place in the project that knows the list of storage kinds. S3 and Azure will be two more lines here.

`run_scan` is the conductor. Note the `try / except / else`: the `else` block runs only if there was no error. Whatever happens, the scan ends with a status and a date. **A failure is recorded, never hidden.**
""")
L.project("src/optistore/inventory/scanner.py", end="def sync_files", part=1)
L.md("""
### Exercise 10.1: the comparison

`known` is a dictionary `key → row` built with **one** query. (Asking the database once per file would be N+1 again.) Complete the four cases.
""")
L.project(
    "src/optistore/inventory/scanner.py", start="def sync_files", end="def read_texts", part=2,
    blanks=[
        ("        file = known.get(info.key)\n        if file is None:", "        file = known.get(info.key)\n        if ____:  # new"),
        ("        elif (file.size, file.modified_at) != (info.size, info.modified_at):", "        elif ____:  # changed: another size, or another date"),
        ("        if key not in seen and file.is_present:\n            file.is_present = False\n            scan.files_missing += 1",
         "        ____  # if it was present and we did not see it: mark it, and count it"),
    ],
)
L.md("""
**Why erase `sha256` and `text` when a file changed?** They describe the *old* content. A wrong hash is worse than no hash: it would announce duplicates that don't exist. When a source changes, everything computed from it must go. This is called **cache invalidation**, and it is famous for being one of the hard problems of computer science.
""")
L.project(
    "src/optistore/inventory/scanner.py", start="def read_texts", part=3,
    blanks=[
        ("        if position % BATCH_SIZE == 0:\n            session.commit()", "        ____  # every BATCH_SIZE files, save what is done"),
        ("        if files_per_size[file.size] < 2 or file.sha256 is not None:\n            continue", "        ____  # skip it if its size is unique, or if we already have its hash"),
    ],
)
L.hints(
    "`Counter` counts: `files_per_size[800]` is the number of files of 800 bytes. Every 100 turns: `position % BATCH_SIZE == 0`.",
    "A tuple comparison is handy for \"changed\": `(file.size, file.modified_at) != (info.size, info.modified_at)`.",
)
L.md("""
### The service layer

In a moment the command line will start scans. In notebook 4, the web API will too. The rule "never two scans of the same location at once" must be true for both, so it cannot live in either of them. It goes in one place that both call: `services.py`.
""")
SERVICES_V1 = '''
"""The actions of OptiStore. The command line and the API both call these."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from optistore.db.models import Location, Scan, ScanStatus
from optistore.inventory.scanner import run_scan

UNFINISHED = (ScanStatus.PENDING, ScanStatus.RUNNING)


class ScanAlreadyRunningError(Exception):
    """Two scans of the same location at once would step on each other."""


def create_scan(session: Session, location: Location) -> Scan:
    """Write down that a scan is wanted. Nothing runs yet."""
    unfinished = select(Scan.id).where(Scan.location_id == location.id, Scan.status.in_(UNFINISHED))
    if session.scalar(unfinished) is not None:
        raise ScanAlreadyRunningError(f"a scan is already running for {location.name!r}")
    scan = Scan(location_id=location.id)
    session.add(scan)
    session.commit()
    return scan


def perform_scan(session: Session, scan: Scan) -> Scan:
    """Do the work of a scan created earlier."""
    return run_scan(session, scan)
'''
L.project("src/optistore/services.py", text=SERVICES_V1)
L.md("""
### Exercise 10.1, second half: test it

Two tests are empty. Write them, following their names. The fixtures `session`, `location` and `folder` come from `conftest.py`: `folder` contains 4 files, of which 2 are identical. To simulate a file that disappears, move it outside the folder with `path.rename(folder.parent / "elsewhere.md")`.
""")
L.project(
    "tests/test_scanner.py",
    bodies={
        "test_second_scan_has_nothing_to_do": """
Scan once, then scan again.
The second scan must see 4 files, with nothing new, nothing changed and nothing hashed.
""",
        "test_missing_file_is_kept_but_marked": """
1. Scan. Move plan.md out of the folder. Scan again.
   The scan must count 1 missing file, and the row must say is_present is False.
2. Put the file back and scan again: is_present must be True.
""",
    },
)
L.mutants("10.1", "tests/test_scanner.py", "src/optistore/inventory/scanner.py", {
    "missing files are not noticed": ("file.is_present = False", "pass"),
    "a file that comes back stays missing": ("            file.is_present = True\n            continue", "            continue"),
    "changed files keep their old hash": ("file.sha256 = file.text = file.text_status = None", "file.text = file.text_status = None"),
    "everything is hashed at every scan": (" or file.sha256 is not None", ""),
    "a changed size is not a change": ("(file.size, file.modified_at) != (info.size, info.modified_at)", "file.modified_at > info.modified_at"),
})

L.md("""
### The command, upgraded

`optistore scan folder` saves a folder in the database and lists its duplicates. This version **replaces** the command file of notebook 1. The two commands share the same parser code thanks to a small loop.
""")
L.project("src/optistore/cli.py", replace=True)
L.project("tests/test_cli.py", replace=True)
L.tests("10.2", "tests")
L.code("""
from pathlib import Path

demo = playground("-demo")
for key, content in {
    "legal/contract.txt": "The budget is 50 000 euros.",
    "backup/contract.txt": "The budget is 50 000 euros.",
    "notes/ideas.md": "# Ideas",
}.items():
    (demo / key).parent.mkdir(parents=True, exist_ok=True)
    (demo / key).write_text(content)

terminal(f'optistore scan "{demo.as_posix()}"')
(demo / "notes" / "ideas.md").write_text("# Ideas\\n\\nA second idea.")
(demo / "notes" / "new.md").write_text("new")
print("\\n--- one file changed, one file added ---")
terminal(f'optistore scan "{demo.as_posix()}"');
""")
L.md("""
The second scan did only the necessary work. Between the two commands the program had **stopped completely**. It remembered.

**Try it on a real folder of yours** by replacing the path. Only reading, nothing is modified.
""")

# ------------------------------------------------------------------ 11 transfer
L.md("""
---
## 11. Transfer challenge: track your alternance applications

A database you can really use this winter. Build it alone, with SQLAlchemy.

**Models** (on the `TrackerBase` given below)
- `Company`: table `companies`, with `id`, `name` (unique) and `city`.
- `Application`: table `applications`, with `id`, `company_id` (foreign key), `role`, `sent_on` (a `date`), and `status`, `"sent"` by default. The other values are `"interview"`, `"offer"` and `"rejected"`.
- `company.applications` and `application.company` must work.

**Functions**
- `to_follow_up(session, today, days=14)`: the applications still `"sent"`, sent `days` days ago **or more**, the oldest first.
- `summary_by_city(session)`: a list of tuples `(city, number of applications, number that got an interview or an offer)`, for **every** city, even those without any application. Most applications first, then by city name.

For the second function, SQL can count with a condition: `func.count(Application.id).filter(Application.status.in_([...]))`.
""")
L.exercise("""
from datetime import date, timedelta
from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import relationship

class TrackerBase(DeclarativeBase):
    pass

# Your models and your two functions here.
""", """
from datetime import date, timedelta
from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import relationship

class TrackerBase(DeclarativeBase):
    pass


class Company(TrackerBase):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    city: Mapped[str]

    applications: Mapped[list["Application"]] = relationship(back_populates="company")


class Application(TrackerBase):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    role: Mapped[str]
    sent_on: Mapped[date]
    status: Mapped[str] = mapped_column(default="sent")

    company: Mapped[Company] = relationship(back_populates="applications")


def to_follow_up(session, today, days=14):
    query = (
        select(Application)
        .where(Application.status == "sent", Application.sent_on <= today - timedelta(days=days))
        .order_by(Application.sent_on)
    )
    return list(session.scalars(query))


def summary_by_city(session):
    total = func.count(Application.id)
    positive = total.filter(Application.status.in_(["interview", "offer"]))
    query = (
        select(Company.city, total, positive)
        .outerjoin(Application)
        .group_by(Company.city)
        .order_by(total.desc(), Company.city)
    )
    return [tuple(row) for row in session.execute(query)]
""")
L.check("11.1", "the alternance tracker", """
tracker = create_engine("sqlite://")
TrackerBase.metadata.create_all(tracker)
today = date(2027, 1, 20)
with Session(tracker) as session:
    cloudy = Company(name="Cloudy", city="Paris")
    vector = Company(name="Vectorix", city="Paris")
    lyo = Company(name="Lyo", city="Lyon")
    session.add_all([cloudy, vector, lyo, Company(name="Silent", city="Troyes")])
    session.add_all([
        Application(company=cloudy, role="AI engineer", sent_on=today - timedelta(days=14)),
        Application(company=cloudy, role="Data engineer", sent_on=today - timedelta(days=13)),
        Application(company=vector, role="ML engineer", sent_on=today - timedelta(days=30)),
        Application(company=vector, role="FDE", sent_on=today - timedelta(days=40), status="interview"),
        Application(company=lyo, role="AI", sent_on=today, status="rejected"),
    ])
    session.commit()
    assert len(cloudy.applications) == 2
    assert [a.role for a in to_follow_up(session, today)] == ["ML engineer", "AI engineer"]
    assert [a.role for a in to_follow_up(session, today, days=20)] == ["ML engineer"]
    assert summary_by_city(session) == [("Paris", 4, 1), ("Lyon", 1, 0), ("Troyes", 0, 0)]
""")

# ------------------------------------------------------------------ 12 quiz
L.md("""
---
## 12. Quiz
""")
L.quiz([
    {"q": "You want only the extensions that have more than 10 files. Where does the condition go?",
     "options": {"A": "`WHERE COUNT(*) > 10`", "B": "`HAVING COUNT(*) > 10`", "C": "`ORDER BY COUNT(*) > 10`"},
     "answer": "B", "why": "HAVING filters groups. WHERE runs before the groups exist.",
     "wrong": {"A": "WHERE runs before GROUP BY, so there is nothing to count yet.", "C": "ORDER BY only sorts, it removes nothing."}},
    {"q": "`SELECT * FROM files WHERE sha256 = NULL` returns...",
     "options": {"A": "The rows without a hash", "B": "Nothing, ever", "C": "An error"},
     "answer": "B", "why": "Comparing with an unknown value is never true. Write IS NULL.",
     "wrong": {"A": "That needs `IS NULL`. Run the NULL demo of section 2 again.", "C": "No error, and that makes it treacherous: just an empty result."}},
    {"q": "What stops SQL injection?",
     "options": {"A": "Sending values separately, with `?` or an ORM", "B": "Removing the quotes from the text", "C": "Using HTTPS"},
     "answer": "A", "why": "Code and data travel separately, so data can never become code.",
     "wrong": {"B": "There are ways around it, and names like O'Brien would break.", "C": "HTTPS protects the trip, not what the server does with the text."}},
    {"q": "You add an index on every column. What happens?",
     "options": {"A": "Everything becomes faster", "B": "Reads may be faster, writes become slower and the file grows", "C": "Nothing"},
     "answer": "B", "why": "Every INSERT must update every index. Index what you search by.",
     "wrong": {"A": "Look at the insert times of section 5.", "C": "You measured the difference in section 5."}},
    {"q": "Your page shows 200 locations with their files and sends 201 queries. What is it?",
     "options": {"A": "The N+1 problem: load the files together with `selectinload`", "B": "A missing index", "C": "Normal behaviour, nothing to do"},
     "answer": "A", "why": "One query for the list, then one per item. Eager loading makes it 2 queries.",
     "wrong": {"B": "An index makes each query faster, but there would still be 201 of them.", "C": "It works on your laptop and becomes slow on a real server."}},
    {"q": "A colleague adds a column to a model and merges without a migration. In production...",
     "options": {"A": "The column appears by itself", "B": "Queries fail: the code expects a column that the table doesn't have", "C": "The database is erased"},
     "answer": "B", "why": "create_all never changes an existing table. The migration does.",
     "wrong": {"A": "Nothing changes a table by itself. Look at the start of section 9.", "C": "The data is safe, but the program is broken."}},
    {"q": "Running a scan twice gives the same result as running it once. This property is called...",
     "options": {"A": "Atomic", "B": "Normalised", "C": "Idempotent"},
     "answer": "C", "why": "It lets you simply retry after a crash.",
     "wrong": {"A": "Atomic means all or nothing.", "B": "Normalised describes tables where each fact is written once."}},
    {"q": "Why commit every 100 files and not only at the end?",
     "options": {"A": "Because SQLite allows at most 100 changes", "B": "To lose little work if the program stops, without paying for a commit per file", "C": "Because it is the fastest option"},
     "answer": "B", "why": "A balance between safety and speed.",
     "wrong": {"A": "There is no such limit.", "C": "One commit at the end is slightly faster, but you could lose everything."}},
])

L.md("""
---
## 13. Interview questions
""")
L.fold("What is the difference between WHERE and HAVING?", """
WHERE filters rows before they are grouped. HAVING filters the groups afterwards, so it can use COUNT or SUM. To find duplicates, I use WHERE to ignore the files without a hash, then GROUP BY the hash, then HAVING COUNT(*) > 1.
""")
L.fold("A query is slow. What do you do?", """
I look at the plan with EXPLAIN. If it reads the whole table, I check whether an index on the filtered or joined columns would help, create it, and measure again. In my project, an index on the hash changed a full scan into a direct search. I also check that the problem isn't N+1: many fast queries instead of a slow one.
""")
L.fold("Why use an ORM? What are its drawbacks?", """
It removes repetitive code, gives typed objects, protects against injection, and works on several databases. The drawback is that it hides the SQL: it is easy to send hundreds of queries without noticing. So I learned SQL first, I count the queries when something is slow, and for a complex report I can still write SQL by hand.
""")
L.fold("How do you change a table in production?", """
With a migration, written with Alembic and versioned in Git. I read what was generated, because a rename can look like a delete plus an add. I test it on a copy. A test in my CI also checks that the models and the migrations agree.
""")
L.fold("How does your scanner avoid doing the same work twice?", """
It loads the known files in one query, then compares the size and the date with the disk. Only new and changed files are read. When a file changes, I erase its old hash and text, because they describe the old content. The limit is a file modified without changing its size or date: I accept it, like rsync does by default, because checking would mean reading everything.
""")

L.md("""
---
## 14. Keep this page

**The SQL skeleton**
```sql
SELECT   extension, COUNT(*), SUM(size)
FROM     files
JOIN     locations ON locations.id = files.location_id
WHERE    is_present              -- filters rows
GROUP BY extension
HAVING   COUNT(*) > 1            -- filters groups
ORDER BY SUM(size) DESC
LIMIT    10;
```

**Checklist for a new table**
1. What identifies a row? → primary key, `UNIQUE`
2. What can be unknown? → nullable or not
3. What does it belong to? → foreign key, and what happens on delete
4. How will I search it? → index
5. Migration generated, **read**, and tested

**Vocabulary**

| English | French | In one line |
|---|---|---|
| primary key | clé primaire | Identifies a row |
| foreign key | clé étrangère | Points to a row of another table |
| join | jointure | Combines two tables |
| index | index | A sorted copy, to find quickly |
| transaction | transaction | Changes that succeed or fail together |
| normalisation | normalisation | Each fact is written in one place |
| ORM | mapping objet-relationnel | Classes for tables, objects for rows |
| migration | migration | A versioned change of the tables |
| idempotent | idempotent | Twice gives the same as once |

### Now, in your terminal
```bash
cd my_project
git switch main && git pull
git switch -c database
uv sync && uv run pytest
uv run alembic upgrade head              # creates optistore.db, ignored by Git
uv run optistore scan path/to/a/folder
git add . && git commit -m "Remember scans in a database"
git push -u origin database
```
Then open the pull request.

### Official documentation
- SQLite, "Query Planning": https://www.sqlite.org/queryplanner.html
- SQLAlchemy, "Unified Tutorial": https://docs.sqlalchemy.org
- Alembic, "Tutorial" and "Autogenerating Migrations": https://alembic.sqlalchemy.org
- To practise SQL: https://sqlbolt.com and https://pgexercises.com
""")
L.code("""
engine.dispose()
progress()
""")
L.md("""
**Next: notebook 4.** For now, only someone with a terminal can use OptiStore. You will open it to the world with a web API, and make sure that a long scan doesn't freeze it.
""")
