from builder import Lesson

lesson = L = Lesson("02", "storage_and_duplicates", "Storage, hashing and exact duplicates", uses=("matplotlib",))

L.md("""
# Notebook 2: Storage, hashing and exact duplicates

**Time:** about 2h45. **You need:** notebook 1 finished.

Your program can measure a folder. Now it will **understand what is inside**, find identical files, and set the copies aside safely.

**You will be able to explain**
- what an interface is, and why it lets one program work on a folder, AWS and Azure
- how an attacker reads files outside your folder, and how to stop it
- what a hash is, and why SHA-256 and not MD5
- why comparing every pair of files is hopeless, and what to do instead (Big O, with real measures)
- how to move files without ever risking losing one
- why text files sometimes show `Ã©` instead of `é`
""")

L.code("""
from coursekit import (
    add_dependencies, catch_up, check, check_mutants, check_quiz, playground, progress,
    project_dir, run_tests, setup, show_tree, terminal,
)

setup("02")
""")

L.md("""
**Warm-up.** Answer from memory, without going back to notebook 1:
1. What is the difference between `git commit` and `git push`?
2. Why is a bare `except:` dangerous?
3. How many times can you read a generator?
""")
L.fold("Answers", """
1. Commit saves a snapshot on your computer. Push sends your commits to GitHub.
2. It also catches your own mistakes, so a typo becomes a silent wrong result.
3. Once.
""")

# ------------------------------------------------------------------ 1
L.md("""
---
## 1. The problem: three storages, one program

Files can live on a local disk, in an AWS S3 bucket, or in an Azure container. Each one speaks its own language:

| | Local disk | AWS S3 | Azure Blob |
|---|---|---|---|
| List files | `path.rglob("*")` | `list_objects_v2`, 1000 at a time | `list_blobs` |
| Read a file | `path.open("rb")` | `get_object(...)["Body"]` | `download_blob()` |
| Name of a file | a path | a **key** | a **blob name** |

Without a plan, the code becomes this:

```python
def find_duplicates(kind, place):
    if kind == "local":
        files = ...
    elif kind == "s3":
        files = ...
    elif kind == "azure":
        files = ...
```

And the same `if / elif / elif` comes back in the scanner, in the search, in the cost engine... With 10 features and 3 storages you maintain 30 cases. When Google Cloud arrives, you edit 10 files.

**The idea that saves us:** `find_duplicates` doesn't care *where* the files are. It needs three abilities: list files, describe a file, open a file. Write down these abilities as a **contract**. Then anything that respects the contract will work.
""")

L.md("""
### Definitions

- **Interface**: a list of methods that a class promises to have. *What* it can do, not *how*.
- **Implementation**: a class that keeps the promise, in its own way.
- **Polymorphism**: the same line, `provider.open(key)`, does different things depending on the object behind it.

An everyday picture: a wall socket. The lamp doesn't know whether the electricity comes from wind or nuclear power. The shape of the socket is the contract.

### Three ways to write an interface in Python
""")

L.code("""
# 1. Duck typing: no contract at all. "If it walks like a duck, it is a duck."
class Folder:
    def list_files(self):
        return ["a.txt"]

class Bucket:
    def list_file(self):          # oops: the "s" is missing
        return ["b.txt"]

for storage in (Folder(), Bucket()):
    try:
        print(storage.list_files())
    except AttributeError as error:
        print("discovered late, in the middle of the work:", error)
""")

L.code("""
# 2. An abstract base class (ABC): the contract is checked when you create the object.
from abc import ABC, abstractmethod

class Storage(ABC):
    @abstractmethod
    def list_files(self): ...

class Bucket(Storage):
    def list_file(self):
        return ["b.txt"]

try:
    Bucket()
except TypeError as error:
    print("discovered at once:", error)
""")

L.md("""
**3. A `Protocol`** (from `typing`) describes the methods without any inheritance. Only a type checker verifies it, before running.

| | Duck typing | **ABC** (our choice) | Protocol |
|---|---|---|---|
| Error found | When the method is called | When the object is created | By a type checker, before running |
| Classes must inherit from it | No | Yes | No |
| Can share ready-made methods | No | **Yes** | Not its purpose |
| Best for | Small scripts | Your own family of classes | Classes you did not write |

**Why ABC here?** We write all the providers ourselves, we want the mistake to show at once, and we want to share code: `read_bytes` is the same for everyone, so it is written once in the base class, on top of `open`.
""")

# ------------------------------------------------------------------ 2
L.md("""
---
## 2. The contract

Here is the real file. Read it as a document: it is the most important file of the project, and it contains almost no code.

Three decisions to notice:

1. **`key` is a text, always with `/`.** S3 has no folders, only names that contain slashes. Windows uses `\\`. We choose one form for everybody.
2. **`modified_at` has a time zone.** "3 pm" means nothing if the server is in Ireland and you are in Troyes. We store UTC everywhere.
3. **There is no `write` and no `delete`.** A provider can *only read*. What is not in the contract cannot be done by accident.
""")

L.project("src/optistore/storage/__init__.py")
L.project("src/optistore/storage/base.py")

L.md("""
**New here: your own exceptions.** `class KeyNotAllowedError(StorageError)` is a new kind of error. It is a *child* of `StorageError`, so `except StorageError` catches both. The calling code can react to one precise problem, or to the whole family.

`BinaryIO` means "something you can `.read()` bytes from": an open file, a network download, or bytes in memory. The caller can't tell, and that's the point.

### Exercise 2: the simplest storage in the world

The best first implementation is a **dictionary**: the keys are the file names, the values are the contents. No disk, no network. It will also make our tests very fast.

`io.BytesIO(content)` wraps bytes so that they behave like an open file.
""")

L.project(
    "src/optistore/storage/memory.py",
    bodies={
        "MemoryProvider.list_files": """
Yield a FileInfo for each key, in alphabetical order.
Use self.get_info, so that the description is written only once.
""",
        "MemoryProvider.get_info": """
1. If the key is unknown, raise KeyNotFoundError(f"no such file: {key!r}").
2. Return a FileInfo. Every file has the same date: datetime(2026, 1, 1, tzinfo=UTC).
""",
        "MemoryProvider.open": """
1. If the key is unknown, raise KeyNotFoundError. (self.get_info already knows how.)
2. Return the content as a BytesIO.
""",
    },
)

L.hints(
    "The size of a content is `len(self.files[key])`. `FileInfo` takes the key, the size, then the date.",
    "In `list_files`, loop over `sorted(self.files)` and `yield self.get_info(key)`. In `open`, call `self.get_info(key)` first: if the key is unknown it raises the right error for you.",
)

L.check("2.1", "a storage in memory", """
memory = MemoryProvider({"b.txt": b"bb", "a.txt": b"a"})
assert [info.key for info in memory.list_files()] == ["a.txt", "b.txt"]
assert memory.get_info("b.txt").size == 2
assert memory.read_bytes("b.txt") == b"bb", "read_bytes is inherited, and uses your open()"
for action in (memory.get_info, memory.open):
    try:
        action("nope")
    except Exception as error:
        assert type(error).__name__ == "KeyNotFoundError", f"got {type(error).__name__}"
    else:
        raise AssertionError("an unknown key must raise KeyNotFoundError")
""")

L.md("""
You wrote 3 methods and got `read_bytes` for free. That is what sharing code through an abstract class gives you.
""")

# ------------------------------------------------------------------ 3
L.md("""
---
## 3. The local disk, and how to attack it

In notebook 4, people will send keys to our API: "please open `reports/q3.pdf`". One day someone will send something else.

**Predict:** our program may only read the folder `public`. What will this print?
""")

L.code("""
lab = playground("-attack")
(lab / "public").mkdir()
(lab / "public" / "hello.txt").write_text("hello")
(lab / "secret.txt").write_text("the password is 1234")

def naive_open(key):
    return (lab / "public" / key).read_text()

print(naive_open("hello.txt"))
print(naive_open("../secret.txt"))
""")

L.md("""
`..` means "the folder above". This attack is called **path traversal**. It is old, simple, and still found in real products every year.

First idea: check that the full path *starts with* the allowed folder. Two traps wait for you.
""")

L.code("""
import os

allowed = lab / "public"
(lab / "public-old").mkdir(exist_ok=True)
(lab / "public-old" / "salaries.txt").write_text("private")

def looks_safe(key):
    return str(allowed / key).startswith(str(allowed))

print("trap 1:", looks_safe("../secret.txt"))                       # the text does start with .../public

def looks_safer(key):
    return str((allowed / key).resolve()).startswith(str(allowed.resolve()))

print("fixed :", looks_safer("../secret.txt"))
print("trap 2:", looks_safer("../public-old/salaries.txt"))         # ".../public-old" starts with ".../public"
""")

L.md("""
- **Trap 1:** `/data/public/../secret.txt` starts with `/data/public`, *as a text*. You must first compute the real path. `resolve()` removes the `..` and follows the symbolic links.
- **Trap 2:** `/data/public-old` also starts with `/data/public`, *as a text*. Paths are not texts: compare them folder by folder. `path.is_relative_to(root)` does exactly that.

**The rule for all security checks:** first transform the input into its final form, then check it, then use *that* checked form. Never check one thing and use another.

### Exercise 3: write the guard

`safe_path` is the only door between a key and the disk. Write it. Everything else in the class is given, but read the comments: each line avoids a real problem.
""")

L.project(
    "src/optistore/storage/local.py",
    bodies={
        "LocalProvider.safe_path": """
1. Join self.root and key, and resolve() the result.
   On strange input, resolve() can raise OSError or ValueError:
   turn both into KeyNotAllowedError(f"invalid key: {key!r}").
2. If the path is not inside self.root, raise KeyNotAllowedError.
3. If it is not an existing file, raise KeyNotFoundError.
4. Return the path.
""",
    },
)

L.hints(
    "Python needs `try:` around the line that joins and resolves, then `except (OSError, ValueError) as error:` and `raise KeyNotAllowedError(...) from error`.",
    "`from error` keeps the first error attached to the new one, so the log shows both. After that you need two `if not ...: raise ...` with `path.is_relative_to(self.root)` and `path.is_file()`.",
)

L.check("3.1", "the guard", """
def refusal(provider, key):
    try:
        provider.safe_path(key)
    except Exception as error:
        if isinstance(error, NotImplementedError):
            raise
        return type(error).__name__
    return "accepted"

local = LocalProvider(lab / "public")
assert local.read_bytes("hello.txt") == b"hello"
assert refusal(local, "../secret.txt") == "KeyNotAllowedError"
assert refusal(local, "../public-old/salaries.txt") == "KeyNotAllowedError", "this is trap 2"
assert refusal(local, str(lab / "secret.txt")) == "KeyNotAllowedError", "a full path must be refused too"
assert refusal(local, "nope.txt") == "KeyNotFoundError"
assert refusal(local, "hello\\x00.txt") == "KeyNotAllowedError", "strange characters must give a clean error"
""")

L.md("""
**Why does a missing file outside the folder also answer "not allowed"?** Because the check comes *before* `is_file()`. If we answered "not found" for some files and "not allowed" for others, an attacker could discover which files exist on the server, without opening any.

Some details of the class worth understanding:

| Line | Reason |
|---|---|
| `self.root = Path(root).resolve()` | The root must be in its final form too, otherwise the comparison makes no sense |
| `subfolders[:] = sorted(...)` | `walk()` reads this list to know where to go next. `[:]` changes the list itself; `subfolders = ...` would create a new one that `walk()` never sees |
| `if path.is_symlink()` | A link inside the folder may point outside it |
| `.as_posix()` | Gives `/` on Windows too |
| `except OSError` inside the loop | One unreadable file is skipped with a warning, and the scan goes on |

### One test suite for every storage

Here is the reward of having a contract: **the same tests run on every implementation.** `params=["local", "memory"]` makes pytest run each test twice, once per provider. When we add S3, we add one word to this list.
""")

L.project("tests/test_storage.py", end="# --- Rules that only", part=1)

L.md("""
Now the tests that concern only the local disk. **You complete the list of attacks**, and I will put holes in your guard to see whether the tests notice.
""")

L.project(
    "tests/test_storage.py",
    start="# --- Rules that only",
    part=2,
    blanks=[
        ('["../secret.txt", "docs/../../secret.txt", "a\\x00b"]', '["../secret.txt"]'),
        ('    with pytest.raises(KeyNotAllowedError):\n        LocalProvider(tmp_path / "files").open("../files-secret/x.txt")',
         "    ____  # this must raise KeyNotAllowedError"),
        ("    with pytest.raises(KeyNotAllowedError):\n        LocalProvider(root).open(str(secret))", "    ____  # give the full path of the secret: it must be refused"),
    ],
)

L.mutants("3.2", "tests/test_storage.py", "src/optistore/storage/local.py", {
    "no check at all": ("if not path.is_relative_to(self.root):", "if False:"),
    "the text comparison of trap 2": ("not path.is_relative_to(self.root)", "not str(path).startswith(str(self.root))"),
    "strange characters are not handled": ("except (OSError, ValueError) as error:", "except OSError as error:"),
    "links are followed": ("if path.is_symlink() or not path.is_file():", "if not path.is_file():"),
})
L.hints(
    'To test an error: `with pytest.raises(KeyNotAllowedError):` and on the next line, the call that must fail.',
    'The character `"\\x00"` is never allowed in a file name. Add a key that contains it to the list.',
)

L.code("""
print(f"{'key':<50}{'size':>10}   modified (UTC)")
for number, info in enumerate(LocalProvider(project_dir()).list_files()):
    if number == 8:
        break
    print(f"{info.key:<50}{info.size:>10}   {info.modified_at:%Y-%m-%d %H:%M}")
""")

# ------------------------------------------------------------------ 4 hashing
L.md("""
---
## 4. Hashing: a fingerprint for every content

Are two files identical? Comparing them byte by byte works for *two* files. But we want to recognise *any* file among a million, and remember it for next year. We need a short **fingerprint** of the content.

A **hash function** takes data of any size and returns a value of fixed size.

### From scratch: a bad one

Add up all the bytes. Simple. **Predict:** how can two different files get the same number?
""")

L.code("""
def bad_hash(content: bytes) -> int:
    return sum(content) % 1000

for content in (b"budget 2025: 50 000", b"budget 2025: 05 000", b"tegdub"):
    print(content, "->", bad_hash(content))
""")

L.md("""
Two different files with the same hash: this is a **collision**. Here it is easy to cause: just swap two characters. For us a collision is a disaster, because we would call two different files "duplicates".

A good hash for our use needs three properties:

1. **Same content, same hash.** Always, on every computer.
2. **Avalanche effect:** change one bit and everything changes.
3. **Collision resistance:** nobody can find two contents with the same hash, even on purpose.

**SHA-256** has them. It returns 256 bits, written as 64 hexadecimal characters.
""")

L.code("""
import hashlib

one = hashlib.sha256(b"budget 2025: 50 000").hexdigest()
two = hashlib.sha256(b"budget 2025: 50 001").hexdigest()
print(one)
print(two)

bits_one, bits_two = (f"{int(value, 16):0256b}" for value in (one, two))
changed = sum(a != b for a, b in zip(bits_one, bits_two, strict=True))
print(f"one character changed, {changed} bits out of 256 changed ({changed / 256:.0%})")
""")

L.md("""
About half of the bits flip. Nothing in the hash tells you that the two texts were similar.

> **Remember this for notebook 5.** A hash answers "are these *exactly* the same?" and nothing else. "Contract v1" and "contract v2" with one comma of difference look like complete strangers. To find *similar* files, we will need another tool: embeddings.

### How likely is an accidental collision?

This is the **birthday problem**: in a group of only 23 people, there is a 50% chance that two share a birthday, because what counts is the number of *pairs*. With `n` files and a hash of `b` bits, the chance is about `n² / 2^(b+1)`.

Let's test the formula with a short 32-bit hash, `crc32`, on 200,000 different texts.
""")

L.code("""
import zlib

count = 200_000
expected = count**2 / 2**33
distinct = len({zlib.crc32(f"file number {number}".encode()) for number in range(count)})
random_like = len({int.from_bytes(hashlib.sha256(str(number).encode()).digest()[:4]) for number in range(count)})
print(f"32 bits, formula            : about {expected:.1f} collisions expected")
print(f"32 bits of SHA-256, measured: {count - random_like} collisions")
print(f"crc32, measured             : {count - distinct} collisions")
print(f"256 bits, a billion files   : chance of one collision = {(10**9) ** 2 / 2**257:.0e}")
""")

L.md("""
With 32 bits, collisions appear at 200,000 files. With 256 bits and a **billion** files, the chance is so small that your disk failing at that very moment is far more likely. We can safely say "same SHA-256, same content".

(`crc32` can do better or worse than the formula on names that look alike, because it is not designed to behave randomly. It is made to detect transmission errors, not to identify files.)

### Why SHA-256 and not another?

Let's measure the speed on your machine.
""")

L.code("""
import time

data = os.urandom(50_000_000)
for name in ("md5", "sha1", "sha256", "blake2b"):
    started = time.perf_counter()
    hashlib.new(name, data).hexdigest()
    seconds = time.perf_counter() - started
    print(f"{name:<8} {hashlib.new(name).digest_size * 8:>4} bits   {50 / seconds:>6.0f} MB/s")
""")

L.md("""
| Hash | Safe against someone who *wants* a collision? | Comment |
|---|---|---|
| MD5 | **No.** Two different files with the same MD5 can be made in seconds | Still used as a simple checksum |
| SHA-1 | **No.** Broken in public in 2017 | Git still uses it by default, with extra protection |
| **SHA-256** | Yes | Our choice. The standard: uv.lock, Docker images, AWS |
| BLAKE2b | Yes | Often faster without special CPU support. A good choice too |
| xxHash | No, not its goal | Extremely fast. Good inside a program, when nobody is attacking |

**Why does safety matter for duplicates?** If someone can build two different files with the same MD5, they can make your program put a *good* file in quarantine because it "matches" theirs. SHA-256 costs little and closes that door. On many recent processors it is even accelerated by the hardware.

### Read big files in pieces

`path.read_bytes()` loads the whole file in memory. For a 5 GB video on a laptop with 8 GB of memory, that hurts. A hash can be fed **piece by piece** with `update()`, and the result is the same.

### Exercise 4: hash a stream

The walrus operator `:=` gives a value to a variable *and* returns it. `while chunk := stream.read(1000):` means "read 1000 bytes into `chunk`, and go on while it is not empty".
""")

L.project("src/optistore/inventory/__init__.py")
L.project(
    "src/optistore/inventory/hashing.py",
    bodies={
        "hash_stream": """
1. Create an empty SHA-256 object.
2. Read chunk_size bytes at a time, until there is nothing left, and feed each piece to it.
3. Return the result as 64 hexadecimal characters.
"""
    },
)
L.hints(
    "`digest = hashlib.sha256()` starts empty. `digest.update(chunk)` adds bytes. `digest.hexdigest()` gives the text.",
)

L.check("4.1", "hash_stream", """
import io

for size in (0, 1, 9, 10, 11, 1000):
    content = bytes(number % 251 for number in range(size))
    expected = hashlib.sha256(content).hexdigest()
    assert hash_stream(io.BytesIO(content), chunk_size=10) == expected, f"wrong for a file of {size} bytes"
""")

L.md("""
Now the proof that it was worth it. We hash a file of 200 MB both ways:
""")

L.code("""
import tracemalloc
from optistore.units import human_size

big = lab / "public" / "video.bin"
big.write_bytes(os.urandom(1_000_000) * 200)
local = LocalProvider(lab / "public")

def all_at_once():
    return hashlib.sha256(big.read_bytes()).hexdigest()

def in_pieces():
    return hash_file(local, "video.bin")

results = set()
for function in (all_at_once, in_pieces):
    tracemalloc.start()
    started = time.perf_counter()
    results.add(function())
    seconds = time.perf_counter() - started
    print(f"{function.__name__:<12} {seconds:.2f} s   peak memory {human_size(tracemalloc.get_traced_memory()[1])}")
    tracemalloc.stop()
print("same hash:", len(results) == 1)
big.unlink()
""")

L.md("""
No time lost, and the memory stays small whatever the size of the file.

**Why not `hashlib.file_digest()`, which does this for you?** It exists since Python 3.11 and it is excellent for local files. But it needs a real file object with special methods. Our loop only needs `.read()`, so it will also work on a download from S3. Knowing *why* you don't use the shortcut is worth more than not knowing the shortcut.
""")

# ------------------------------------------------------------------ 5 duplicates
L.md("""
---
## 5. Finding duplicates: the power of a good algorithm

### The naive way

Compare every file with every other file. How many comparisons is that? For `n` files: `n × (n - 1) / 2`.

### The better way

Put each file in a box labelled with its hash. Files in the same box are identical. You look at each file **once**.

Let's measure both on files that are already in memory, so that we compare the algorithms and nothing else.
""")

L.code("""
import random
import matplotlib.pyplot as plt

def make_files(count, seed=0):
    rng = random.Random(seed)
    return [rng.randbytes(200) for _ in range(count)]

def compare_all_pairs(files):
    return sum(files[i] == files[j] for i in range(len(files)) for j in range(i + 1, len(files)))

def group_by_hash(files):
    boxes = {}
    for content in files:
        boxes.setdefault(hashlib.sha256(content).digest(), []).append(content)
    return sum(len(box) - 1 for box in boxes.values())

counts = [250, 500, 1000, 2000, 4000]
times = {compare_all_pairs: [], group_by_hash: []}
for count in counts:
    files = make_files(count)
    for function in times:
        started = time.perf_counter()
        function(files)
        times[function].append(time.perf_counter() - started)

figure, axes = plt.subplots()
for (function, seconds), label in zip(times.items(), ["every pair", "group by hash"], strict=True):
    axes.plot(counts, seconds, marker="o", markersize=5)
    axes.annotate(label, (counts[-1], seconds[-1]), xytext=(6, 0), textcoords="offset points", va="center")
axes.set(title="Twice the files, four times the work", xlabel="number of files", ylabel="seconds")
axes.set_xlim(right=4900)
plt.show()

per_pair = times[compare_all_pairs][-1] / (4000 * 3999 / 2)
per_file = times[group_by_hash][-1] / 4000
for total in (1_000_000, 10_000_000):
    print(f"{total:>10,} files: every pair {per_pair * total**2 / 2 / 86400:>6.1f} days, "
          f"by hash {per_file * total:>5.0f} seconds")
""")

L.md("""
### Big O, in plain words

**Big O** describes how the work grows when the input grows. It ignores the constants.

| Name | Twice the input means | Example here |
|---|---|---|
| **O(1)** constant | the same work | Look up a key in a dictionary |
| **O(n)** linear | 2 × the work | Hash each file once |
| **O(n log n)** | a bit more than 2 × | Sort the files |
| **O(n²)** quadratic | **4 ×** the work | Compare every pair |

And these files were tiny and already in memory. With real files on a disk, comparing every pair is hopeless. O(n²) is not always bad, though: for 100 items nobody will notice. This exact pattern, *replace a double loop with a dictionary*, solves a surprising number of coding interview questions (Two Sum, Group Anagrams, Contains Duplicate...).

### Reading less: a filter before the hash

Hashing means reading **every byte of every file**. But two files with different sizes *cannot* be identical, and the size is known without opening the file. So:

1. Group by size. Free.
2. A file that is alone in its size group has no duplicate. Skip it.
3. Hash only the others.

**The general idea:** put a cheap test before an expensive one. You will use it again in notebook 7 for search, where a fast model filters before a slow one judges.

### Which copy do we keep?

Somebody must decide, and it must be the same decision every time. Our rule is `keep_first`: the oldest file, then the shortest path, then alphabetical order. A path like `backup/old/copy (2).pdf` usually loses. Sorting by a tuple compares the first values, and looks at the next ones only in case of a tie.
""")

L.project("src/optistore/inventory/duplicates.py", end="def find_duplicates", part=1)

L.md("""
### Exercise 5: find the duplicates

Write the three key steps. Careful with these details:
- **Empty files** are all identical to each other, but setting them aside saves nothing. We ignore them.
- `original, *copies = [1, 2, 3]` puts `1` in `original` and `[2, 3]` in `copies`.
""")

L.project(
    "src/optistore/inventory/duplicates.py",
    start="def find_duplicates",
    part=2,
    blanks=[
        ("        if info.size > 0:\n            by_size[info.size].append(info)", "        ____  # put the file in the box of its size, unless it is empty"),
        ("        if len(same_size) < 2:\n            continue", "        ____  # a file alone in its box has no duplicate: go to the next box"),
        ("            by_hash[sha256].append(info)", "            ____  # put the file in the box of its hash"),
        ("sorted(same_content, key=keep_first)", "____  # sort with keep_first"),
    ],
)
L.hints(
    "`by_size` is a `defaultdict(list)`: a missing key starts as an empty list. So `by_size[info.size].append(info)` always works.",
    "For the second blank you need two lines: `if len(same_size) < 2:` and `continue`. For the last one: `sorted(same_content, key=keep_first)`.",
)

L.code("""
lab = playground("-dup")

def write(key, content, age=0):
    path = lab / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    os.utime(path, (1_700_000_000 - age, 1_700_000_000 - age))     # choose the modification date

contract = b"contract " * 5000
write("legal/contract.pdf", contract, age=900)
write("backup/contract (copy).pdf", contract)
write("mail/attachments/contract.pdf", contract, age=100)
write("notes/a.txt", b"same size, first ")
write("notes/b.txt", b"same size, second")
write("empty1", b"")
write("empty2", b"")
for number in range(200):
    write(f"photos/{number}.jpg", os.urandom(1000 + number))

report = find_duplicates(LocalProvider(lab))
for group in report.groups:
    print(f"{human_size(group.reclaimable_bytes)} to reclaim, keep {group.original.key}")
    for copy in group.copies:
        print("   copy:", copy.key)
print(f"{report.files_seen} files seen, only {report.files_hashed} had to be read")
""")

L.check("5.1", "find_duplicates", """
report = find_duplicates(LocalProvider(lab))
assert len(report.groups) == 1, "only the contract is duplicated"
(group,) = report.groups
assert group.original.key == "legal/contract.pdf", "keep the oldest"
assert [copy.key for copy in group.copies] == ["mail/attachments/contract.pdf", "backup/contract (copy).pdf"]
assert report.reclaimable_bytes == 2 * len(contract)
assert report.files_seen == 207
assert report.files_hashed == 5, "only files that share a size with another one should be hashed"
""")

L.md("""
**Go deeper: a third filter.** Many large files have the same size (videos cut every 100 MB, database exports). You could first hash only the first 64 KB, and read the rest only if two files agree on that. It adds code and saves time only in some cases. Good engineers measure first: count how many bytes would really be saved on *your* folder before adding it.
""")

# ------------------------------------------------------------------ 6 quarantine
L.md("""
---
## 6. Quarantine: act without ever losing a file

We know which files are copies. Should we delete them? **No.** Our program may have a bug. The user may change their mind. Deleting is the one action you can never repair.

Instead, we **move** the copies to a hidden folder, with a label that says where they came from. Everything can be undone.

Three dangers, and how the code answers each one:

**1. The file changed since the scan.** You scan at 9:00. At 9:05 the user edits the copy. At 9:10 you move it, thinking that it is still a duplicate. This kind of bug has a name: **time of check to time of use** (TOCTOU). The answer: hash both files again, just before moving. The dangerous window shrinks from hours to milliseconds. (Closing it completely would need file locks.)

**2. The power goes out in the middle.** We do two things: write the label, move the file. Which one first?
""")
L.fold("Think, then open", """
| Order | If the power goes out between the two |
|---|---|
| Move, then label | A file in quarantine that nobody can identify. **Its original place is lost.** |
| **Label, then move** | A label with no file. The original is still in its place. Nothing is lost. |

The rule: order your steps so that stopping at *any* moment leaves a situation you can repair.
""")
L.md("""
**3. Restoring erases a newer file.** While the copy was in quarantine, the user created a new file with the same name. The answer: refuse, and explain.

**Why `rename` and not copy + delete?** Inside one disk, `rename` only changes the *name* in the file table. It is instant even for 100 GB, and it is **atomic**: it happens completely or not at all. That is why the quarantine folder is placed inside the same root, on the same disk.

### Exercise 6: move and restore
""")

L.project(
    "src/optistore/inventory/quarantine.py",
    blanks=[
        ("""        sha256 = hash_file(self.provider, key)
        if sha256 != hash_file(self.provider, original_key):
            raise QuarantineError(f"{key!r} is no longer identical to {original_key!r}")""",
         """        sha256 = ____  # hash the copy again, now
        ____  # if the original has another hash, raise QuarantineError"""),
        ("""        self._entry_folder(entry.id).mkdir(parents=True)
        self._save(entry)
        source.rename(self._content_path(entry.id))""",
         """        self._entry_folder(entry.id).mkdir(parents=True)
        ____  # first step
        ____  # second step"""),
        ("""        if target.exists():
            raise QuarantineError(f"another file is now at {entry.key!r}")""",
         """        ____  # never write over an existing file: raise QuarantineError"""),
    ],
)
L.hints(
    "`hash_file(self.provider, key)` gives the hash of the copy. Compare it with the hash of `original_key`.",
    "First step: `self._save(entry)` writes the label. Second step: `source.rename(self._content_path(entry.id))` moves the file.",
)

L.project("tests/test_inventory.py")
L.tests("6.1", "tests/test_inventory.py")

L.md("""
**New syntax in this file**
- `uuid4().hex` creates a random identifier of 32 characters, unique without asking anyone for the next number.
- `asdict(entry)` turns a dataclass into a dictionary, ready for `json.dumps`. `QuarantineEntry(**data)` does the reverse: `**` spreads a dictionary into named arguments.
- `replace(entry, restored_at=...)` makes a copy of a frozen object with one field changed.

Let's use it for real, and undo it:
""")

L.code("""
quarantine = Quarantine(LocalProvider(lab))
for group in find_duplicates(LocalProvider(lab)).groups:
    for copy in group.copies:
        entry = quarantine.move(copy.key, group.original.key)
        print("quarantined", entry.key)

print("duplicates left:", len(find_duplicates(LocalProvider(lab)).groups))
for entry in quarantine.list_entries():
    quarantine.restore(entry.id)
print("after restoring:", len(find_duplicates(LocalProvider(lab)).groups))
""")

# ------------------------------------------------------------------ 7 text
L.md("""
---
## 7. Reading the text inside documents

The search and the chatbot will need the *words* inside the files. Each format hides them differently.

### A text file is not text

A disk stores bytes. An **encoding** is the table that says which bytes mean which letter. **Predict** what the last line prints:
""")

L.code("""
word = "é"
print("UTF-8 :", word.encode("utf-8"))
print("cp1252:", word.encode("cp1252"))
print("written in UTF-8, read in cp1252:", "Été à Troyes".encode("utf-8").decode("cp1252"))
""")

L.md("""
`Ã©` is what you see when a program reads UTF-8 with the wrong table. You have surely received emails like that.

- **UTF-8** is today's standard. It can write every language.
- **cp1252** is the old Windows table for Western Europe. Old French documents are full of it.
- **The BOM** is three invisible bytes that some Windows programs add at the start of UTF-8 files. `utf-8-sig` removes them if they are there.

**Our strategy:** try UTF-8 first. Its rules are strict, so text in another encoding almost always fails. Only then use cp1252, which accepts nearly everything. The opposite order would never fail, and would silently produce `Ã©`.

### A .docx is a zip file

Really. Let's open one without any library:
""")

L.code("""
add_dependencies("pypdf>=5.0", "python-docx>=1.1")
add_dependencies("fpdf2>=2.8", group="dev")
""")

L.code("""
import re
import zipfile
import docx                                   # the python-docx library

path = playground("-docx") / "report.docx"
document = docx.Document()
document.add_paragraph("The budget is 65 000 euros.")
document.save(path)

with zipfile.ZipFile(path) as archive:
    print(archive.namelist()[:4], "...")
    xml = archive.read("word/document.xml").decode("utf-8")
print(re.findall(r"<w:t[^>]*>(.*?)</w:t>", xml))
""")

L.md("""
A Word file is a zip archive of XML files, and the text sits between `<w:t>` tags. Why use `python-docx` then? Because real documents have tables, headers, and sentences cut into 15 tags. The library handles what our one-line pattern doesn't.

**PDF is another story.** A PDF doesn't contain paragraphs. It contains instructions such as "draw this letter at position (72, 700)". The library must *guess* the words from the positions. That's why text from a PDF is sometimes in a strange order. A **scanned** PDF contains only a picture: no text at all. It needs OCR, which comes later in the program.

| PDF library | Strong point | Weak point |
|---|---|---|
| **pypdf** (our choice) | Pure Python, installs everywhere, permissive licence | Basic quality on complex layouts |
| pdfplumber | Very good at tables | Slower |
| PyMuPDF | Fast, high quality | **AGPL licence**: a company must publish its code or buy a licence |

**A licence is a technical choice too.** Many companies forbid AGPL libraries. Checking this before choosing makes you look experienced in an interview.
""")

L.project("src/optistore/inventory/extract.py", end="def read_plain_text", part=1)

L.md("""
**`StrEnum`** is a closed list of possible values. `TextStatus.OK` is safer than writing `"ok"` everywhere: a typo like `TextStatus.OKK` fails at once, while `"okk"` would travel silently into your database.

**Why five statuses, and not just "worked / failed"?** Each one calls for a different action. `EMPTY` means "try OCR". `FAILED` means "the file is damaged, tell the user". `UNSUPPORTED` is perfectly normal for a photo.

Next, one reader per format. They all have the same shape: bytes in, text out. So we can put them **in a dictionary**: functions are values like any others.
""")

L.project(
    "src/optistore/inventory/extract.py",
    start="def read_plain_text",
    end="def extract_text",
    part=2,
    blanks=[
        ('        return content.decode("utf-8-sig")\n    except UnicodeDecodeError:\n        return content.decode("cp1252", errors="replace")',
         '        return ____  # try UTF-8, removing the BOM if there is one\n    except ____:\n        return ____  # cp1252, with errors="replace"'),
        ('    ".txt": read_plain_text,\n    ".md": read_plain_text,\n    ".pdf": read_pdf,\n    ".docx": read_docx,\n',
         '    ".txt": read_plain_text,\n    # add .md, .pdf and .docx\n'),
    ],
)

L.md("""
This dictionary replaces a chain of `if extension == ".pdf": ... elif ...`. To support a new format, you add one line and touch nothing else. This idea is known as the **open/closed principle**: open to additions, closed to modifications.

`errors="replace"` puts `�` where a byte has no meaning, instead of crashing.

### Exercise 7: extract without ever crashing

In notebook 1, I told you never to write `except Exception`. Here is the exception to the rule. **Think:** what makes this case different?
""")
L.fold("Answer", """
We run *someone else's* parser on *damaged files we don't control*. It can raise anything: `KeyError`, `ValueError`, `zlib.error`, `PdfReadError`... We can't list them all. And we don't hide the error: we **record it** as data (`FAILED` + the message) and log it. The bug stays visible, and the scan goes on.

A broad `except` is acceptable at a clear border, when the error is recorded and the reason is written in a comment.
""")

L.project(
    "src/optistore/inventory/extract.py",
    start="def extract_text",
    part=3,
    bodies={
        "extract_text": """
1. Find the reader in READERS. If there is none, return Extraction(TextStatus.UNSUPPORTED).
2. If the file is bigger than MAX_BYTES, return TOO_LARGE. Do it before reading the file!
3. In a try block: read the bytes and give them to the reader.
   On any Exception, log a warning and return FAILED,
   with error=f"{type(error).__name__}: {error}"
4. Clean the text: text.replace("\\x00", "").strip()
5. Return OK with the text, or EMPTY if nothing is left.
"""
    },
)
L.hints(
    "`READERS.get(info.extension)` returns `None` when the extension is unknown, instead of raising an error.",
    "The heart of the function is `text = reader(provider.read_bytes(info.key))`. A function stored in a variable is called like any other.",
    "A conditional expression chooses the status: `TextStatus.OK if text else TextStatus.EMPTY`.",
)

L.project("tests/test_extract.py")
L.tests("7.1", "tests/test_extract.py")

L.check("7.2", "too large is decided without reading", """
from datetime import UTC, datetime
from optistore.storage.base import FileInfo

class Exploding:
    def read_bytes(self, key):
        raise AssertionError("you read a 10 TiB file into memory: check the size first")

huge = FileInfo("huge.txt", 10 * 1024**4, datetime(2026, 1, 1, tzinfo=UTC))
assert extract_text(Exploding(), huge).status == TextStatus.TOO_LARGE
""")

L.md("""
The whole project, once more:
""")
L.code("""
terminal("ruff check .")
show_tree(project_dir() / "src")
""")
L.tests("7.3", "tests")

# ------------------------------------------------------------------ 8 transfer
L.md("""
---
## 8. Transfer challenge: duplicates inside a zip

A colleague sends you a big `.zip` and asks: "are there duplicates inside?" You don't want to unpack it.

Write a class `ZipProvider(StorageProvider)`. If the interface is good, `find_duplicates` will work on it **without changing one line**.

**What you need**
- `archive = zipfile.ZipFile(path)` opens the file. `archive.infolist()` gives one `ZipInfo` per entry.
- A `ZipInfo` has `.filename`, `.file_size`, `.is_dir()` and `.date_time`, a tuple `(year, month, day, hour, minute, second)`.
- `archive.open(name)` returns a stream of bytes. `archive.getinfo(name)` raises `KeyError` for an unknown name.

**Rules**
- Ignore the folders. List in alphabetical order.
- A zip has no time zone: treat its dates as UTC.
- An unknown key raises `KeyNotFoundError`, like in every other provider.

There are no hints. You have already written two providers.
""")
L.exercise(
    """
from optistore.storage.base import FileInfo, KeyNotFoundError, StorageProvider

# Your class here.
""",
    """
from optistore.storage.base import FileInfo, KeyNotFoundError, StorageProvider


class ZipProvider(StorageProvider):
    def __init__(self, path):
        self.archive = zipfile.ZipFile(path)

    def list_files(self):
        for entry in sorted(self.archive.infolist(), key=lambda entry: entry.filename):
            if not entry.is_dir():
                yield self.get_info(entry.filename)

    def get_info(self, key):
        try:
            entry = self.archive.getinfo(key)
        except KeyError as error:
            raise KeyNotFoundError(key) from error
        return FileInfo(key, entry.file_size, datetime(*entry.date_time, tzinfo=UTC))

    def open(self, key):
        self.get_info(key)
        return self.archive.open(key)
""",
)
L.check("8.1", "a zip is just another storage", """
zip_path = playground("-zip") / "delivery.zip"
with zipfile.ZipFile(zip_path, "w") as archive:
    archive.mkdir("photos")
    archive.writestr(zipfile.ZipInfo("photos/z.jpg", (2025, 5, 1, 0, 0, 0)), b"beach" * 100)
    archive.writestr(zipfile.ZipInfo("photos/a.jpg", (2025, 6, 1, 0, 0, 0)), b"beach" * 100)
    archive.writestr("readme.txt", b"hello")

in_zip = ZipProvider(zip_path)
assert [info.key for info in in_zip.list_files()] == ["photos/a.jpg", "photos/z.jpg", "readme.txt"]
assert in_zip.read_bytes("readme.txt") == b"hello"
assert in_zip.get_info("photos/z.jpg").modified_at == datetime(2025, 5, 1, tzinfo=UTC)
try:
    in_zip.open("nope")
except KeyNotFoundError:
    pass
else:
    raise AssertionError("an unknown key must raise KeyNotFoundError")

(group,) = find_duplicates(in_zip).groups
assert group.original.key == "photos/z.jpg", "the oldest one is the original"
assert extract_text(in_zip, in_zip.get_info("readme.txt")).text == "hello"
in_zip.archive.close()
""")
L.md("""
Duplicate detection and text extraction just worked on a storage they had never heard of. **That is what a good interface buys you.** In a later notebook, AWS S3 will arrive in exactly the same way.
""")

# ------------------------------------------------------------------ 9 quiz
L.md("""
---
## 9. Quiz
""")
L.quiz([
    {"q": "What does an abstract base class give you compared with plain duck typing?",
     "options": {"A": "The program runs faster", "B": "A missing method is discovered when the object is created", "C": "Classes no longer need an `__init__`"},
     "answer": "B", "why": "The contract is checked at once, not in the middle of a scan.",
     "wrong": {"A": "Speed does not change.", "C": "Unrelated. Look at the two versions of `Bucket` in section 1."}},
    {"q": "Why isn't `str(path).startswith(str(root))` a safe check, even after `resolve()`?",
     "options": {"A": "`/data/public-old` also starts with `/data/public`", "B": "It is slower than `is_relative_to`", "C": "It does not work on Linux"},
     "answer": "A", "why": "Texts are compared letter by letter, paths must be compared folder by folder.",
     "wrong": {"B": "Speed is not the problem, the wrong answer is.", "C": "It runs everywhere, and is wrong everywhere."}},
    {"q": "Two files have different SHA-256 values. What do you know for sure?",
     "options": {"A": "Their contents are very different", "B": "Their contents are not identical", "C": "Their names are different"},
     "answer": "B", "why": "One changed bit is enough to change the whole hash. It says nothing about how similar they are.",
     "wrong": {"A": "One comma of difference gives a completely different hash. Look at the avalanche demo.", "C": "The hash depends on the content only, never on the name."}},
    {"q": "Why do we group files by size before hashing?",
     "options": {"A": "To sort the results", "B": "Because SHA-256 needs the size", "C": "To avoid reading files that cannot have a duplicate"},
     "answer": "C", "why": "The size is free to know, reading the content is expensive.",
     "wrong": {"A": "The results are sorted later, by reclaimable bytes.", "B": "SHA-256 needs only the bytes."}},
    {"q": "An O(n²) algorithm takes 1 second for 1,000 files. About how long for 10,000?",
     "options": {"A": "10 seconds", "B": "100 seconds", "C": "20 seconds"},
     "answer": "B", "why": "10 times the files, 10² = 100 times the work.",
     "wrong": {"A": "That would be O(n).", "C": "Square the growth: 10 × 10."}},
    {"q": "In the quarantine, why is the label written before the file is moved?",
     "options": {"A": "If we stop in between, no file is lost", "B": "It is faster", "C": "JSON files must be written first"},
     "answer": "A", "why": "A label without a file is harmless. A file without a label has lost its origin.",
     "wrong": {"B": "The order doesn't change the speed.", "C": "There is no such rule. Imagine the power going out between the two steps."}},
    {"q": "Why try UTF-8 before cp1252, and not the opposite?",
     "options": {"A": "cp1252 is slower", "B": "cp1252 accepts almost any bytes, so it would never fail and give `Ã©`", "C": "UTF-8 files are smaller"},
     "answer": "B", "why": "Try the strict one first: its failure is useful information.",
     "wrong": {"A": "Speed is not the reason.", "C": "Size is not the reason. Which of the two can tell you it is wrong?"}},
    {"q": "When is `except Exception` acceptable?",
     "options": {"A": "Never", "B": "At a clear border, when the error is recorded and work can go on", "C": "Whenever a function might fail"},
     "answer": "B", "why": "Like around a parser running on damaged files, with the error saved as data.",
     "wrong": {"A": "Almost. Section 7 shows a justified case.", "C": "That hides your own bugs. Catch what you expect."}},
])

L.md("""
---
## 10. Interview questions

One minute each, out loud, then open.
""")
L.fold("How does your project support several cloud providers?", """
All the analysis code depends on one abstract class, StorageProvider, with three methods: list the files, describe one, open one. Each storage is a subclass. The same test suite runs on every provider, so I know that they behave the same way. To check the design, I wrote a provider for zip files, and duplicate detection worked without changing a line.
""")
L.fold("How do you find duplicates among a million files?", """
Not by comparing pairs, that is O(n²). First I group by size, which costs nothing, and drop the files that are alone in their group. Then I hash the others with SHA-256, reading 1 MiB at a time so that memory stays constant, and group by hash. The total is linear. If many large files shared the same size, I could add a hash of the first 64 KB as an extra filter, after measuring that it helps.
""")
L.fold("Why SHA-256 and not MD5?", """
MD5 is broken: someone can create two different files with the same MD5. In my case, that could make the tool quarantine a legitimate file. SHA-256 has no known collision, and disk or network speed is usually the limit anyway.
""")
L.fold("What is path traversal and how did you prevent it?", """
A user sends a path like ../../etc/passwd to read files outside the allowed folder. I resolve the final path first, which removes the dots and follows links, then I check that it is inside the root with is_relative_to, not with a text comparison, because /data-secret starts with /data. My tests include these attacks.
""")
L.fold("How do you make sure your tool never loses a file?", """
It never deletes. Copies are moved to a quarantine with a label, and can be restored. Before moving, both files are hashed again, because they may have changed since the scan. The label is written before the move, so an interruption never leaves an unidentified file. And restoring refuses to overwrite.
""")

L.md("""
---
## 11. Keep this page

**Patterns to reuse in other projects**

| Pattern | One line | Use it when |
|---|---|---|
| Interface + implementations | Code depends on *what*, not on *how* | Several databases, payment systems, AI models... |
| Contract tests | One test suite, run on every implementation | You have an interface |
| Cheap filter, then expensive check | Eliminate before you compute | Search, matching, fraud detection |
| Dictionary instead of a double loop | O(n²) becomes O(n) | "Find pairs that..." |
| Table of functions | `READERS[extension]` instead of `if / elif` | A list of cases that will grow |
| Resolve, check, use | Security check on the final form | Any path, URL or name given by a user |
| Label, then move | Safe at every step | Any action in several steps |

**Vocabulary**

| English | French | In one line |
|---|---|---|
| interface | interface | The list of what a class promises to do |
| abstract class | classe abstraite | A class that cannot be created directly |
| polymorphism | polymorphisme | Same call, different behaviour |
| hash | empreinte, hachage | A fixed-size fingerprint of a content |
| collision | collision | Two contents with the same hash |
| complexity | complexité | How the work grows with the input |
| path traversal | traversée de répertoires | Escaping from the allowed folder with `..` |
| encoding | encodage | The table between bytes and letters |
| atomic | atomique | Completely done, or not at all |
| quarantine | quarantaine | Set aside, can be restored |

### Now, in your terminal

```bash
cd my_project
git switch -c storage-and-duplicates
uv sync && uv run pytest
git add . && git status
git commit -m "Add storage interface, duplicate detection and quarantine"
git push -u origin storage-and-duplicates
```

Open the pull request on GitHub. In the description, write *why* there is an interface. Wait for the green check, then merge.

### Official documentation
- `abc`: https://docs.python.org/3/library/abc.html
- `hashlib`: https://docs.python.org/3/library/hashlib.html
- OWASP, Path Traversal: https://owasp.org/www-community/attacks/Path_Traversal
- pypdf, "Extract Text": https://pypdf.readthedocs.io
""")
L.code("""
progress()
""")
L.md("""
**Next: notebook 3.** Your program forgets everything when it stops. You will give it a memory: a real database, written first in SQL by hand, then with the tool that professional teams use.
""")
