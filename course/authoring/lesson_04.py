from builder import REFERENCE, Lesson

lesson = L = Lesson("04", "fastapi", "The web API with FastAPI", uses=("matplotlib",))


def without(path: str, *pairs: tuple[str, str]) -> str:
    """The version of a file before notebook 5 adds the search to it."""
    text = (REFERENCE / path).read_text(encoding="utf-8")
    for new, old in pairs:
        assert text.count(new) == 1, f"{path}: {new!r}"
        text = text.replace(new, old)
    return text


L.md("""
# Notebook 4: The web API with FastAPI

**Time:** about 3h. **You need:** notebooks 1 to 3 finished.

Today only a person with a terminal can use OptiStore. A **web API** lets any program use it: a website, a phone, another service, and soon an AI agent.

**You will be able to explain**
- what really travels on the network when you open a page
- how FastAPI works inside (you will build a mini version)
- why all the data coming from outside must be validated
- what dependency injection is, and why it makes testing easy
- `async` or not? With measures, because most people get this wrong
- how to run a job of 10 minutes without making the user wait
- how to protect an API: keys, allowed folders, CORS
""")
L.code("""
import json
import os
import secrets
import socket
import threading
import time

from coursekit import (
    add_dependencies, catch_up, check, check_mutants, check_quiz, playground, progress,
    project_dir, run_tests, setup, show_tree, terminal,
)

setup("04")
""")
L.md("""
**Warm-up, from memory:**
1. `WHERE` or `HAVING` to keep only the hashes that appear twice?
2. What is the N+1 problem?
3. What does *idempotent* mean?
""")
L.fold("Answers", """
1. `HAVING COUNT(*) > 1`: the condition is about a group.
2. One query for a list, then one more query for each item. The fix is to load the related rows together.
3. Doing it twice gives the same result as doing it once.
""")

# ------------------------------------------------------------------ 1 HTTP
L.md("""
---
## 1. HTTP: two people sending texts to each other

**Definitions**
- A **server** waits for requests. A **client** sends them (a browser, a phone, a script).
- **HTTP** is the format of the messages.
- An **API** (*application programming interface*) is the list of requests that a program accepts from other programs.

HTTP/1.1 messages are simply text. To prove it, let's write a server with no library at all.
""")
L.code(r'''
def tiny_server(listener):
    connection, _ = listener.accept()
    request = connection.recv(4096).decode()
    print("--- the server received ---")
    print(request)
    body = json.dumps({"message": "bonjour"})
    connection.sendall(
        f"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n{body}".encode()
    )
    connection.close()

listener = socket.create_server(("127.0.0.1", 0))         # port 0: "give me any free port"
port = listener.getsockname()[1]
thread = threading.Thread(target=tiny_server, args=(listener,))
thread.start()

client = socket.create_connection(("127.0.0.1", port))
client.sendall(b"GET /hello?name=Lina HTTP/1.1\r\nHost: localhost\r\nX-API-Key: secret\r\n\r\n")
answer = client.recv(4096).decode()
thread.join()
client.close()
listener.close()
print("--- the client received ---")
print(answer)
''')
L.md("""
| Part | In our example | Role |
|---|---|---|
| **Method** | `GET` | What you want to do |
| **Path** | `/hello` | On what |
| **Query** | `?name=Lina` | Options |
| **Headers** | `X-API-Key: secret` | Information about the message |
| **Status** | `200 OK` | How it went |
| **Body** | `{"message": "bonjour"}` | The content, often in JSON |

**127.0.0.1**, or `localhost`, is your own computer. The **port** is like an apartment number: one machine, many programs.

### Methods and status codes

| Method | Means | Changes something? | Safe to repeat? |
|---|---|---|---|
| `GET` | Read | No | Yes |
| `POST` | Create, or start an action | Yes | **No**: twice may create two |
| `PUT` | Replace | Yes | Yes |
| `PATCH` | Change a part | Yes | Not always |
| `DELETE` | Delete | Yes | Yes |

The first digit of the status tells you who has to act:

| Code | Meaning | Whose problem? |
|---|---|---|
| **200** OK, **201** Created, **202** Accepted (not finished) | It worked | Nobody's |
| **400** Bad request, **422** Invalid data | The request is wrong | The client's |
| **401** Who are you? **403** I know who you are, and it's no | Access refused | The client's |
| **404** Not found, **409** Conflict with the current state | | The client's |
| **500** Internal error | Our code crashed | **Ours** |

**REST** is a style of API: paths are *things* (nouns), methods are the actions. We write `POST /locations/3/scans`, not `GET /startScan?location=3`.

### Exercise 1: think like an API

Choose the status code for each situation: 200, 201, 202, 401, 403, 404, 409, 422 or 500.
""")
L.exercise("""
codes = {
    "GET /scans/999, and this scan does not exist": ____,
    "POST /locations created a new location": ____,
    "POST /locations/3/scans: the scan will take 10 minutes": ____,
    "The X-API-Key header is missing": ____,
    "The key is right, but this folder is forbidden": ____,
    "The limit must be a number, and we received 'abc'": ____,
    "This folder was already added": ____,
    "Our code divided by zero": ____,
}
""", """
codes = {
    "GET /scans/999, and this scan does not exist": 404,
    "POST /locations created a new location": 201,
    "POST /locations/3/scans: the scan will take 10 minutes": 202,
    "The X-API-Key header is missing": 401,
    "The key is right, but this folder is forbidden": 403,
    "The limit must be a number, and we received 'abc'": 422,
    "This folder was already added": 409,
    "Our code divided by zero": 500,
}
""")
L.check("1.1", "status codes", """
import hashlib

fingerprints = "9c2c 1528 7888 1b00 c911 1b46 0d6f 4856".split()
for (situation, code), expected in zip(codes.items(), fingerprints, strict=True):
    given = hashlib.sha256(f"{situation}{code}".encode()).hexdigest()[:4]
    assert given == expected, f"look again at: {situation}"
""")

# ------------------------------------------------------------------ 2 mini framework
L.md("""
---
## 2. A mini FastAPI, from scratch

FastAPI looks magical:

```python
@app.get("/double/{number}")
def double(number: int):
    return {"result": number * 2}
```

You write a normal function, and it becomes a web page that checks its inputs. How? Two ideas that you already know:

**1. A decorator** receives a function. Ours will simply write it down in a list: "for this path, call this function".

**2. Type hints can be read by the program.** Python ignores them, but `inspect.signature` gives them to anyone who asks. FastAPI asks.
""")
L.code(r"""
import inspect
import re

class MiniAPI:
    def __init__(self):
        self.routes = []

    def get(self, path):
        pattern = re.compile(re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path))     # /double/{number} -> a regex
        def remember(function):
            self.routes.append((pattern, function))
            return function                                                    # the function itself is unchanged
        return remember

    def call(self, path, **query):
        for pattern, function in self.routes:
            if match := pattern.fullmatch(path):
                values = match.groupdict() | query
                arguments = {}
                for name, parameter in inspect.signature(function).parameters.items():
                    if name not in values:
                        if parameter.default is inspect.Parameter.empty:
                            return 422, f"{name} is missing"
                        continue
                    try:
                        arguments[name] = parameter.annotation(values[name])   # int("21") -> 21
                    except ValueError:
                        return 422, f"{name} must be of type {parameter.annotation.__name__}"
                return 200, function(**arguments)
        return 404, "not found"

mini = MiniAPI()

@mini.get("/double/{number}")
def double(number: int, times: int = 1):
    return {"result": number * 2 ** times}

print(mini.call("/double/21"))
print(mini.call("/double/21", times="3"))
print(mini.call("/double/hello"))
print(mini.call("/nowhere"))
""")
L.md("""
Everything that arrives by the web is **text**: `"21"`. The type hint `int` is used to *convert* and to *refuse*. The real FastAPI adds a lot (JSON bodies, documentation, security, speed), but this is its heart.

### Why FastAPI, and not Flask or Django?

| | FastAPI (our choice) | Flask | Django |
|---|---|---|---|
| Idea | An API described by type hints | A small core, you choose the rest | Everything included |
| Checks the inputs | **Yes, by itself** | You write it or add a library | With forms, or Django REST Framework |
| Documentation of the API | **Automatic** | To add | To add |
| Admin pages, users, ORM | No | No | **Yes** |
| Best for | APIs, AI services | Small sites | Complete websites with accounts and admin |

Most AI products expose their models with FastAPI: the models are in Python, the exchange is JSON, and answers are often sent word by word (*streaming*), which it handles well.
""")

# ------------------------------------------------------------------ 3 pydantic
L.md("""
---
## 3. Pydantic: never trust what comes from outside

**The rule:** inside your program, you trust your types. At the border, you trust nothing. Every request is guilty until checked.

A **Pydantic model** looks like a dataclass, but it checks and converts the values when the object is created.
""")
L.code("""
add_dependencies("fastapi>=0.115", "pydantic-settings>=2.7", "uvicorn[standard]>=0.30")
add_dependencies("httpx2>=2.0", group="dev")
""")
L.code("""
from dataclasses import dataclass
from pydantic import BaseModel, Field, ValidationError

@dataclass
class PlanData:
    name: str
    price: float

class Plan(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    price: float = Field(ge=0)                       # ge: greater or equal

print("dataclass:", PlanData(name="", price="free"))        # accepts anything
print("pydantic :", Plan(name="basic", price="9.90"))       # the text became a number
try:
    Plan(name="", price=-5)
except ValidationError as error:
    for problem in error.errors():
        print("refused  :", problem["loc"], problem["msg"])
""")
L.md("""
Notice that Pydantic reports **all** the problems at once, each with its place. FastAPI sends this list to the client with the code 422.

| | dataclass | Pydantic model |
|---|---|---|
| Checks the types when running | No | **Yes** |
| Converts `"9.90"` to `9.9` | No | **Yes** |
| Reads and writes JSON | By hand | **Yes** |
| Cost | Almost nothing | A little time for each object |
| Use it for | Data inside the program | Data at the border: requests, files, **answers of an AI** |

That last point is why AI engineers love Pydantic. In notebook 8 you will ask an LLM for JSON, and check its answer with exactly this tool.

### Exercise 3: a scan request

Write the model `ScanRequest`:
- `folder`: a text of at least 1 character
- `max_files`: a whole number between 1 and 100,000, equal to 1000 if absent
- `extensions`: a list of texts, empty if absent
""")
L.exercise("""
class ScanRequest(BaseModel):
    ____
""", """
class ScanRequest(BaseModel):
    folder: str = Field(min_length=1)
    max_files: int = Field(default=1000, ge=1, le=100_000)
    extensions: list[str] = []
""")
L.hints("A field with a default value and limits: `max_files: int = Field(default=1000, ge=1, le=100_000)`. `le` means *less or equal*.",
        "Unlike a function, Pydantic copies the default value for each object, so `extensions: list[str] = []` is safe here.")
L.check("3.1", "ScanRequest", """
def refused(**values):
    try:
        ScanRequest(**values)
    except ValidationError:
        return True
    return False

request = ScanRequest(folder="docs")
assert (request.max_files, request.extensions) == (1000, [])
assert ScanRequest(folder="docs", max_files="50").max_files == 50
assert refused(folder=""), "an empty folder must be refused"
assert refused(folder="docs", max_files=0) and refused(folder="docs", max_files=100_001)
assert refused(max_files=5), "folder is required"
assert not refused(folder="docs", max_files=100_000), "100,000 is allowed"
request.extensions.append(".pdf")
assert ScanRequest(folder="docs").extensions == []
""")

# ------------------------------------------------------------------ 4 first API
L.md("""
---
## 4. Your first real API

`TestClient` calls the application directly, without starting a server. Perfect to learn and to test.
""")
L.code("""
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

app = FastAPI(title="Plans")
plans = {1: {"name": "basic", "price": 9.9, "secret_margin": 0.8}}

class PlanOut(BaseModel):
    name: str
    price: float

@app.get("/plans/{plan_id}")
def get_plan(plan_id: int) -> PlanOut:                  # plan_id is in the path
    if plan_id not in plans:
        raise HTTPException(status_code=404, detail="unknown plan")
    return plans[plan_id]

@app.get("/plans")
def list_plans(max_price: float = 100) -> list[PlanOut]:   # not in the path: it is a query option
    return [plan for plan in plans.values() if plan["price"] <= max_price]

@app.post("/plans", status_code=201)
def create_plan(plan: Plan) -> PlanOut:                 # a Pydantic model: it is the JSON body
    plans[len(plans) + 1] = plan.model_dump() | {"secret_margin": 0.5}
    return plan

client = TestClient(app)
for answer in (
    client.get("/plans/1"),
    client.get("/plans/99"),
    client.get("/plans/abc"),
    client.post("/plans", json={"name": "pro", "price": 30}),
    client.get("/plans", params={"max_price": 10}),
):
    print(answer.status_code, answer.request.method, answer.request.url.path, "->", answer.text[:150])
""")
L.md("""
**How FastAPI knows where to look:**

| The parameter is... | FastAPI takes it from... |
|---|---|
| in the path, `{plan_id}` | the path |
| a simple type (`int`, `str`...) | the query, `?max_price=10` |
| a Pydantic model | the JSON body |

**Look at the first answer: `secret_margin` did not go out.** The return type `PlanOut` works as a filter. Without it, the whole dictionary would be sent, secrets included. **Always have a separate model for what goes out.** Leaking an internal field (a password hash, a margin, a private path) is one of the most common security mistakes in APIs.

**And the documentation wrote itself.** When the server runs, `/docs` shows an interactive page where you can try each route. It is built from `/openapi.json`, a standard description that other tools can read. We will open it in section 9.
""")

# ------------------------------------------------------------------ 5 DI
L.md("""
---
## 5. Dependency injection: ask, don't fetch

Almost all our routes need a database session. First idea: create it inside each one.

```python
@app.get("/files")
def list_files():
    session = make_session_factory(make_engine("sqlite:///optistore.db"))()    # repeated everywhere
    ...                                                                       # and who closes it?
```

Three problems: repeated code, sessions that are never closed, and **impossible to test** without touching the real database.

**Dependency injection** is a big name for a simple idea: *a function receives what it needs, instead of going to get it.* You already did it in notebook 1 with `main(argv=None)`, and in notebook 2 with `find_duplicates(provider)`.

In FastAPI, you write a function that prepares something, and you ask for it with `Depends`. With `yield`, the function can also clean up afterwards.

There is a trap in this first version. **Predict** what is printed for the route `/bad`, which fails:
""")
L.code("""
from typing import Annotated
from fastapi import Depends

shop = FastAPI()

def get_connection():
    print("   open the connection")
    yield "a connection"                       # like a generator: give it, then wait
    print("   close the connection")           # continue here after the route

Connection = Annotated[str, Depends(get_connection)]        # give this recipe a short name

@shop.get("/good")
def good(connection: Connection):
    print("   working with", connection)
    return "ok"

@shop.get("/bad")
def bad(connection: Connection):
    raise HTTPException(500, "something broke")

shop_client = TestClient(shop)
print("good:")
shop_client.get("/good")
print("bad:")
shop_client.get("/bad");
""")
L.md("""
After an error, **the connection was never closed**. FastAPI raises the error *at the `yield` line*, so the lines below it are skipped. On a real server, a few hundred errors later, there are no connections left and everything stops.

The fix is `try / finally`: the `finally` block runs whatever happens. A `with` block does the same thing for you, and that's what our project will use.
""")
L.code("""
def get_connection_safely():
    print("   open the connection")
    try:
        yield "a connection"
    finally:
        print("   close the connection")

shop.dependency_overrides[get_connection] = get_connection_safely            # replace one recipe by another
print("bad, with try / finally:")
shop_client.get("/bad")

shop.dependency_overrides[get_connection] = lambda: "a FAKE connection"
print("in a test:")
shop_client.get("/good");
""")
L.md("""
- With `try / finally` (or `with`), the connection is **always closed**.
- `dependency_overrides` replaces the real thing with a fake one, in one line. The route doesn't know. That's how we will test without the real database.
- `Annotated[str, Depends(...)]` reads: "the type is `str`, and here is how to get it". Give it a name and every route becomes one short line.

Dependencies can depend on each other, and FastAPI resolves the chain. We will write: *check the key → needs the settings*, and *find the location or answer 404 → needs the session*.
""")

# ------------------------------------------------------------------ 6 async
L.md("""
---
## 6. `async def` or `def`? Let's measure

Ten users call your API at the same moment. Each request waits 0.3 s for something (a disk, a database, another service). How long do they wait?

**Two ways to serve several people:**

🧑‍🍳 **Threads** (`def`). Like a kitchen with 40 cooks. Each one takes an order and may stand waiting in front of the oven.

🧑‍🍳 **The event loop** (`async def`). One single cook, very quick. They put a dish in the oven, and *instead of waiting* they start the next order. `await` means exactly this: "this takes time, do something else meanwhile".

One cook is enough if nobody ever blocks them. But if the cook stands in front of the oven for 5 minutes, **the whole restaurant stops**.

We write the same route in three ways, and send 10 requests at once to a real server. **Predict** the total time of each version.
""")
L.code("""
import asyncio
import uvicorn

kitchen = FastAPI()

@kitchen.get("/blocking-async")
async def blocking_async():
    time.sleep(0.3)               # MISTAKE: the only cook is standing still
    return "ok"

@kitchen.get("/threads")
def threads():
    time.sleep(0.3)               # fine: another cook takes the next order
    return "ok"

@kitchen.get("/real-async")
async def real_async():
    await asyncio.sleep(0.3)      # fine: the cook does something else meanwhile
    return "ok"

class BackgroundServer:
    '''Runs a real uvicorn server next to the notebook.'''
    def __init__(self, application):
        config = uvicorn.Config(application, host="127.0.0.1", port=0, log_level="warning")
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        while not self.server.started:
            time.sleep(0.01)
        port = self.server.servers[0].sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *_):
        self.server.should_exit = True
        self.thread.join()
""")
L.code("""
from concurrent.futures import ThreadPoolExecutor

import httpx2
import matplotlib.pyplot as plt

def send_ten(url):
    started = time.perf_counter()
    with httpx2.Client(timeout=30) as http, ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda _: http.get(url).raise_for_status(), range(10)))
    return time.perf_counter() - started

with BackgroundServer(kitchen) as address:
    seconds = {path: send_ten(f"{address}/{path}") for path in ("blocking-async", "threads", "real-async")}

labels = ["async def + time.sleep\\n(the mistake)", "def + time.sleep\\n(threads)", "async def + await\\n(event loop)"]
figure, axes = plt.subplots(figsize=(7.5, 2.6))
bars = axes.barh(labels, seconds.values(), height=0.5)
axes.bar_label(bars, fmt="%.2f s", padding=5)
axes.set(title="Ten requests at once, 0.3 s of waiting in each", xlabel="seconds until everybody is served")
axes.grid(axis="y", visible=False)
axes.invert_yaxis()
plt.show()
""")
L.md("""
The first version serves people **one after the other**: 10 × 0.3 s. And it is written `async`, the word that beginners add "to go faster". During those 3 seconds the server answers *nobody*, not even a simple health check.

**The decision, once and for all**

| Your function... | Write | Because |
|---|---|---|
| uses normal libraries that wait (SQLAlchemy sessions, files, `requests`) | **`def`** | FastAPI runs it in a thread |
| uses libraries made for `await` (async HTTP client, most LLM clients) | **`async def`** | Thousands of waits at once with little memory |
| computes for a long time (hashing, ML) | **`def`**, or better a separate worker | The loop must stay free |
| you are not sure | **`def`** | Being wrong costs little |

**Our choice: `def` everywhere in OptiStore**, since SQLAlchemy sessions and file reading wait in the normal way. In the chatbot notebook we will switch to `async def`, because the program will spend its time waiting for an LLM.

*Good to know:* FastAPI uses a limited number of threads (40 by default). The 41st request waits.
""")

# ------------------------------------------------------------------ 7 project
L.md("""
---
## 7. The real API: settings and schemas

### Settings live outside the code

The address of the database, the key, the allowed folders: these change between your laptop and the server, and some are secret. So they don't belong in the code. We read them from **environment variables**, small named texts that the system gives to a program. During development they come from a `.env` file, which Git ignores.

`pydantic-settings` reads and checks them when the program starts. If something is missing, **it stops at once** with a clear message. Failing at start-up is much better than failing at 3 am on the first real request. This is called *fail fast*.
""")
L.project("src/optistore/config.py")
L.project(".env.example")
L.md("""
| Detail | Why |
|---|---|
| `api_key: SecretStr` with no default | No key, no start. And `SecretStr` prints `**********`, so the key doesn't end up in the logs |
| `allowed_roots: list[Path] = []` | Empty means *nothing is allowed*. A safe default: forgetting a setting must close the door, never open it |
| `.env.example` is in Git, `.env` is not | The example shows which settings exist, without any value that matters |
| `@lru_cache` | Read the settings once, then reuse them |

`embedding_model` will be used in notebook 5.
""")
L.code("""
settings = Settings(_env_file=None, api_key="my-secret")
print(settings)
os.environ["OPTISTORE_ALLOWED_ROOTS"] = '["/data", "/shared"]'
print(Settings(_env_file=None, api_key="x").allowed_roots)
del os.environ["OPTISTORE_ALLOWED_ROOTS"]
try:
    Settings(_env_file=None)
except ValidationError as error:
    print("refuses to start:", error.errors()[0]["loc"], error.errors()[0]["msg"])
""")
L.md("""
### Exercise 7.1: the shape of the JSON

`from_attributes=True` lets Pydantic read an object (`file.key`) and not only a dictionary (`file["key"]`). So a database row becomes an answer in one line: `FileOut.model_validate(file)`.

Complete three classes. For `FileOut`, think: **what must a client never receive in a list of 200 files?**
""")
L.project("src/optistore/api/__init__.py")
L.project(
    "src/optistore/api/schemas.py", end="class SearchHitOut", part=1,
    blanks=[
        ("    name: str = Field(min_length=1, max_length=100)\n", "    name: str = ____  # between 1 and 100 characters\n"),
        ("    id: int\n    location_id: int\n    key: str\n    extension: str\n    size: int\n    modified_at: datetime\n    text_status: str | None\n",
         "    ____  # id, location_id, key, extension, size, modified_at, text_status\n"),
        ("    items: list[FileOut]\n    total: int\n", "    items: ____  # a list of files\n    total: int\n"),
    ],
)
L.fold("What must not be in FileOut?", """
The `text` of the document. It can be huge: 200 files × 1 MB of text would be an answer of 200 MB. It may also be private. We send only `text_status`. If one day a client needs the text, that will be a separate route for one file.
""")
L.check("7.1", "schemas", """
from datetime import UTC, datetime
from optistore.db.models import File

file = File(id=1, location_id=2, key="a.txt", extension=".txt", size=5, modified_at=datetime(2026, 1, 1, tzinfo=UTC), text="PRIVATE")
sent = FileOut.model_validate(file).model_dump()
assert set(sent) == {"id", "location_id", "key", "extension", "size", "modified_at", "text_status"}, f"fields: {sorted(sent)}"
assert "PRIVATE" not in str(sent)
assert FilePage(items=[file], total=1, limit=50, offset=0).items[0].key == "a.txt"
for bad in ({"name": "", "uri": "x"}, {"name": "n" * 101, "uri": "x"}, {"name": "ok", "uri": "x", "kind": "ftp"}):
    try:
        LocationCreate(**bad)
    except ValidationError:
        continue
    raise AssertionError(f"this must be refused: {bad}")
""")

# ------------------------------------------------------------------ deps
DEPS_V1 = without(
    "src/optistore/api/deps.py",
    ("from optistore.search.service import SearchService\n", ""),
    ("""

def get_search(request: Request) -> SearchService:
    return request.app.state.search


SearchDep = Annotated[SearchService, Depends(get_search)]
""", ""),
)
L.md("""
### Exercise 7.2: the dependencies

**A subtle attack.** To check a key you would write `given == expected`. But `==` stops at the first different character, so a key with the right first letter takes a tiny bit longer to refuse. By measuring many answers, an attacker could guess the key letter by letter. This is a **timing attack**. `secrets.compare_digest(a, b)` always takes the same time.

`request.app.state` is a place where the application stores shared things (engine, settings) when it starts.
""")
L.project(
    "src/optistore/api/deps.py", text=DEPS_V1,
    blanks=[
        ("    with request.app.state.session_factory() as session:\n        yield session", "    with request.app.state.session_factory() as session:\n        ____  # give the session, and close it after the request"),
        ("    if given is None or not secrets.compare_digest(given.encode(), expected.encode()):\n        raise HTTPException(status.HTTP_401_UNAUTHORIZED, \"missing or wrong X-API-Key header\")",
         "    ____  # no key, or a wrong one: 401. Compare the .encode() of both with secrets.compare_digest"),
        ("    if location is None:\n        raise HTTPException(status.HTTP_404_NOT_FOUND, f\"no location with id {location_id}\")",
         "    ____  # unknown: 404"),
    ],
)
L.hints(
    "`yield session` inside the `with`. FastAPI comes back after the request, the `with` block ends, and the session is closed.",
    "`if given is None or not secrets.compare_digest(given.encode(), expected.encode()):` then `raise HTTPException(status.HTTP_401_UNAUTHORIZED, \"...\")`.",
)

# ------------------------------------------------------------------ 8 routes
L.md("""
---
## 8. The routes

**The golden rule:** a route checks the request, calls a service, and shapes the answer. If a route contains business logic, the command line and the future agent can't reuse it.

An **`APIRouter`** is a small group of routes. One file per subject, assembled in `main.py`.
""")
L.project("src/optistore/api/routes/__init__.py")
L.project("src/optistore/api/routes/health.py")
L.md("""
`/health` is for machines. Docker, AWS and monitoring tools call it every few seconds to know whether the program is alive. It also checks the database, because an API without its database is not healthy.

### Exercise 8.1: locations

With this route a client chooses a folder **on the server**. Dangerous! Without a limit, someone could add `/etc` or your whole home folder, and read everything. So a folder is accepted only if it is inside one of the `allowed_roots`.

For "already added", we don't look first and insert after. Between the two, another request could insert the same folder (the TOCTOU problem of notebook 2, again). We insert, and let the `UNIQUE` rule of the database decide.
""")
L.project(
    "src/optistore/api/routes/locations.py",
    blanks=[
        ("    if not any(folder.is_relative_to(root) for root in allowed):", "    if ____:  # the folder is not inside any of the allowed roots"),
        ("        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, \"this folder does not exist\")", "        ____  # 422"),
        ("    except IntegrityError as error:\n        raise HTTPException(status.HTTP_409_CONFLICT, \"this folder was already added\") from error",
         "    except ____ as error:  # the UNIQUE rule refused it\n        raise ____ from error  # 409"),
    ],
)
L.hints(
    "`any(... for root in allowed)` is true if at least one is true. You already know the right path comparison from notebook 2: `is_relative_to`.",
    "When a database rule is broken, SQLAlchemy raises `IntegrityError` (imported at the top).",
)
L.md("""
**Why check "allowed" before "exists"?** Same reason as in notebook 2: otherwise the difference between 403 and 422 would tell an attacker which folders exist on the server.

### Long jobs: accept now, work later

A scan can take 10 minutes. An HTTP request can't: browsers and servers give up after 30 to 60 seconds. The classic solution has three steps:

1. `POST /locations/3/scans` → **202 Accepted**, with the scan number, immediately.
2. The work happens in the background.
3. The client asks `GET /scans/7` from time to time: `running`... `running`... `done`. This is called **polling**.

| To run work in the background | Good at | Limits |
|---|---|---|
| **FastAPI `BackgroundTasks`** (our choice) | Nothing to install | Same process: if the server stops, the job is lost |
| Celery, RQ, Dramatiq | Several machines, retries, schedules | Needs one more server (Redis or RabbitMQ) |
| AWS SQS + Lambda | No server to manage | Tied to AWS, limited duration |

For one server and one scan at a time, `BackgroundTasks` is enough. We handle its weakness in `main.py`.
""")
SCANS_V1 = without(
    "src/optistore/api/routes/scans.py",
    ("from optistore.search.service import SearchService\n", ""),
    ("import LocationDep, SearchDep, SessionDep", "import LocationDep, SessionDep"),
    ("""    location: LocationDep,
    session: SessionDep,
    search: SearchDep,
    request: Request,
    background: BackgroundTasks,
""", """    location: LocationDep, session: SessionDep, request: Request, background: BackgroundTasks
"""),
    ("request.app.state.session_factory, search, scan.id", "request.app.state.session_factory, scan.id"),
    ("""def scan_in_background(
    session_factory: sessionmaker[Session], search: SearchService, scan_id: int
) -> None:""", "def scan_in_background(session_factory: sessionmaker[Session], scan_id: int) -> None:"),
    ("session.get_one(Scan, scan_id), search)", "session.get_one(Scan, scan_id))"),
)
L.project(
    "src/optistore/api/routes/scans.py", text=SCANS_V1,
    blanks=[
        ("    background.add_task(scan_in_background, request.app.state.session_factory, scan.id)\n", "    background.add_task(____)  # the function, then its arguments\n"),
        ("status_code=status.HTTP_202_ACCEPTED", "status_code=____"),
    ],
)
L.md("""
**Question:** why does `scan_in_background` open its own session, instead of receiving the one of the request?
""")
L.fold("Answer", """
The session of the request belongs to the request. FastAPI may close it when the answer has been sent, while the background job goes on. A session is also not made to be shared between threads. So we give the job the **id** of the scan, a simple number, and it opens its own session. General rule: pass identifiers to background jobs, not live objects.
""")
L.md("""
### Exercise 8.2: a list with pages

Never return "all the files": there may be a million. We return **pages**, with `limit` (how many) and `offset` (how many to skip).

Two traps:

**1. The order must be complete.** If you sort only by size and 500 files have the same size, the database can order them differently at each request. A file could appear on two pages, or on none. So the sort always ends with something unique: the `id`.

**2. The client must not choose freely how to sort.** Accepting any column name means gluing a text into a query. We offer a closed list, `FileOrder`, and translate it. FastAPI refuses everything else with a 422.

`Annotated[int, Query(ge=1, le=200)]` puts limits on an option of the query.
""")
L.project("src/optistore/api/routes/files.py", blanks=[
    ("    FileOrder.LARGEST: (File.size.desc(), File.id),\n    FileOrder.OLDEST: (File.modified_at, File.id),\n",
     "    FileOrder.LARGEST: (____, File.id),  # the biggest first\n    FileOrder.OLDEST: (____, File.id),  # the oldest first\n"),
    ("    if location_id is not None:\n        conditions.append(File.location_id == location_id)\n    if extension is not None:\n        conditions.append(File.extension == extension.lower())\n",
     "    if location_id is not None:\n        conditions.append(____)\n    if extension is not None:\n        conditions.append(____)  # \".PDF\" must find \".pdf\"\n"),
    (".limit(limit).offset(offset)\n", ".____\n"),
])
L.md("""
**Go deeper: the limit of `offset`.** For `offset=1000000`, the database finds a million rows and throws them away. Large products use **cursor pagination**: "give me the 50 files after the key `reports/q3.pdf`". With an index, it takes the same time on every page. The price: you can't jump to page 312. For our sizes, `offset` is simpler and fast enough.

### The assembly

`create_app` builds the application. Why a function, and not a global `app = FastAPI()`? For the tests: each one creates its own application, with its own settings and its own empty database.

**`lifespan`** runs code when the server starts and stops. Here it repairs the weakness of `BackgroundTasks`: if the server was stopped during a scan, that scan is still marked `running` in the database, and it would block every new scan forever. At start-up, nothing can be running, so we close these scans as `failed`, with the reason `interrupted`.
""")
MAIN_V1 = without(
    "src/optistore/api/main.py",
    ("import files, health, locations, scans, search\n", "import files, health, locations, scans\n"),
    ("from optistore.search.embeddings import make_embedder\nfrom optistore.search.service import SearchService\n", ""),
    ("""        app.state.search = SearchService(make_embedder(app.state.settings.embedding_model))
        app.state.search.refresh(session)
""", ""),
    ("(locations, scans, files, search)", "(locations, scans, files)"),
)
L.project("src/optistore/api/main.py", text=MAIN_V1, blanks=[
    ("    for module in (locations, scans, files):\n        app.include_router(module.router, dependencies=[Depends(require_api_key)])",
     "    for module in (locations, scans, files):\n        app.include_router(module.router, dependencies=[____])  # every route needs the key"),
])
L.md("""
**Why put the key check on the whole router, and not on each route?** If you add it route by route, one day someone will forget one, and nobody will notice. Here, a new route is protected by default. Only `/health` is open, and we can see it.

**`add_exception_handler`** turns our own `StorageError` into a clean 400 answer, wherever it happens. Without it the client would get a 500, and it would look like *our* bug.

### CORS, in one minute

You are logged in to your bank in one tab. In another tab, a bad website tries to call the bank's API *with your browser*. Browsers block this by default: a page can only read answers from its own **origin** (address + port). **CORS** is the list of exceptions: "I accept the pages that come from `http://localhost:5173`".

Two things people get wrong: CORS protects *users in a browser*, not your API (a Python script ignores it, so you still need the key). And `allow_origins=["*"]` "because it fixes the error" opens the door to everyone.
""")

# ------------------------------------------------------------------ tests
L.md("""
### Exercise 8.3: test the refusals

Beginners test what works. Attackers try what doesn't. **You write the three tests about adding folders.** The fixtures `client`, `folder` and `location_id` are ready: `client` already sends the right key, and only `folder` (and what it contains) is allowed.
""")
TESTS_API_V1 = without("tests/test_api.py", ("""

def test_search(client, location_id):
    client.post(f"/locations/{location_id}/scans")

    answer = client.get("/search", params={"q": "cold files", "limit": 1}).json()

    assert [hit["file"]["key"] for hit in answer["hits"]] == ["plan.md"]
    assert answer["files_waiting"] == 0
    assert client.get("/search", params={"q": ""}).status_code == 422
""", ""))
L.project("tests/test_api.py", text=TESTS_API_V1, bodies={
    "test_folder_outside_the_allowed_roots": "Try to add the parent of the folder. Which status code do you expect?",
    "test_folder_that_does_not_exist": "Try to add a folder that is allowed (it is inside `folder`), but does not exist.",
    "test_same_folder_twice": "The fixture location_id has already added `folder`. Add it again.",
})
L.hints("Look at the fixture `location_id` at the top of the file: it shows how to add a folder. `client.post(\"/locations\", json={\"name\": \"x\", \"uri\": str(...)})`.")
L.mutants("8.1", "tests/test_api.py", "src/optistore/api/routes/locations.py", {
    "any folder of the server is accepted": ("if not any(folder.is_relative_to(root) for root in allowed):", "if False:"),
    "the text comparison trap": ("folder.is_relative_to(root)", "str(root).startswith(str(folder.parent))"),
    "missing folders are accepted": ("if not folder.is_dir():", "if False:"),
    "a duplicate crashes with a 500": ("except IntegrityError as error:", "except KeyError as error:"),
    "the wrong code when created": ("status_code=status.HTTP_201_CREATED", "status_code=200"),
})
L.tests("8.2", "tests/test_api.py")
L.check("8.3", "secrets stay secret", """
from optistore.api.main import create_app

folder = playground("-safe")
app = create_app(Settings(_env_file=None, api_key="k", database_url="sqlite://", allowed_roots=[folder], embedding_model="hashing"))
open_routes = [
    path for path, methods in app.openapi()["paths"].items()
    for details in methods.values() if not details.get("security")
]
assert open_routes == ["/health"], f"these routes are open to everybody: {open_routes}"
app.state.engine.dispose()
""")

# ------------------------------------------------------------------ 9 real server
L.md("""
---
## 9. For real: a server, a client, and a scan at the same time

We prepare the database with Alembic, then start the real server in another process, exactly like in a terminal.
""")
L.code("""
import subprocess
import sys

lab = playground("-server")
documents = lab / "documents"
documents.mkdir()
for number in range(1500):                                       # half of them are duplicates
    (documents / f"note{number}.txt").write_text(f"Note number {number // 2}. " * 400)

key = secrets.token_urlsafe(32)
os.environ |= {
    "OPTISTORE_API_KEY": key,
    "OPTISTORE_DATABASE_URL": f"sqlite:///{(lab / 'server.db').as_posix()}",
    "OPTISTORE_ALLOWED_ROOTS": json.dumps([str(documents)]),
    "OPTISTORE_EMBEDDING_MODEL": "hashing",
}
terminal("alembic upgrade head")

with socket.create_server(("127.0.0.1", 0)) as probe:            # find a free port
    port = probe.getsockname()[1]
command = [sys.executable, "-m", "uvicorn", "optistore.api.main:create_app", "--factory", "--port", str(port), "--log-level", "warning"]
server = subprocess.Popen(command, cwd=project_dir())

http = httpx2.Client(base_url=f"http://127.0.0.1:{port}", headers={"X-API-Key": key}, timeout=30)
for _ in range(200):
    try:
        print(http.get("/health").json())
        break
    except httpx2.TransportError:                                # not ready yet
        time.sleep(0.1)
print(f"Interactive documentation: http://127.0.0.1:{port}/docs  (open it now!)")
""")
L.md("""
**Open the link in your browser.** Click *Authorize*, paste the key (`print(key)` shows it), and try `GET /files`. This page was generated from your type hints.

Now the important measure. Does the API still answer while a scan is running?
""")
L.code("""
import statistics

def measure(seconds=None, until=lambda: False):
    times = []
    started = time.perf_counter()
    while time.perf_counter() - started < (seconds or 60) and not until():
        before = time.perf_counter()
        http.get("/files", params={"limit": 50}).raise_for_status()
        times.append((time.perf_counter() - before) * 1000)
    return times

location = http.post("/locations", json={"name": "demo", "uri": str(documents)}).json()
quiet = measure(seconds=1)

started = time.perf_counter()
scan = http.post(f"/locations/{location['id']}/scans")
print(f"POST answered {scan.status_code} in {(time.perf_counter() - started) * 1000:.0f} ms, status: {scan.json()['status']}")

scan_url = f"/scans/{scan.json()['id']}"
busy = measure(until=lambda: http.get(scan_url).json()["status"] in ("done", "failed"))
result = http.get(scan_url).json()
print(f"scan {result['status']}: {result['files_seen']} files, {result['files_hashed']} hashed")
print(f"GET /files, nothing running : median {statistics.median(quiet):.1f} ms")
print(f"GET /files, during the scan : median {statistics.median(busy):.1f} ms, worst {max(busy):.0f} ms ({len(busy)} requests)")
""")
L.md("""
The API is slower during the scan, because both share one Python process and Python runs one thread of Python code at a time (this limit is called the **GIL**). But it **keeps answering**. If `scan_in_background` were an `async def`, everything would freeze until the end of the scan.

Write your two numbers down: "how did you handle long tasks?" is a very common interview question, and a measured answer is rare.
""")
L.code("""
duplicates = http.get(f"/locations/{location['id']}/duplicates").json()
print(f"{len(duplicates['groups'])} groups of duplicates, {duplicates['reclaimable_bytes']:,} bytes to reclaim")
print("without the key      :", httpx2.get(f"http://127.0.0.1:{port}/files").status_code)
print("a forbidden folder   :", http.post("/locations", json={"name": "x", "uri": str(lab)}).status_code)
print("limit=1000000        :", http.get("/files", params={"limit": 1_000_000}).status_code)
print("the largest file     :", http.get("/files", params={"order": "largest", "limit": 1}).json()["items"][0]["key"])

http.close()
server.terminate()
server.wait()
for name in ("API_KEY", "DATABASE_URL", "ALLOWED_ROOTS", "EMBEDDING_MODEL"):
    del os.environ[f"OPTISTORE_{name}"]
""")
L.code("""
terminal("ruff check .")
show_tree(project_dir() / "src")
""")
L.tests("9.1", "tests")

# ------------------------------------------------------------------ 10 transfer
L.md("""
---
## 10. Transfer challenge: an API for another subject

Build a small API for your alternance applications. To stay focused on FastAPI, keep the data in a dictionary. Write everything inside a function `create_tracker(api_key)` that returns the application, so that each test starts from zero.

| Route | Behaviour |
|---|---|
| `POST /applications` | Body: `company` (1 to 80 characters), `role` (at least 1 character). Answers **201** with `id`, `company`, `role`, `status` (`"sent"`) |
| `GET /applications` | The list, with an option `status`. An unknown status gives **422** |
| `POST /applications/{id}/status` | Body: `{"status": "interview"}`. Answers the updated application. Unknown id: **404**. An application that is `"rejected"` can't change any more: **409** |

- The statuses are `sent`, `interview`, `offer`, `rejected`.
- Every route requires the header `X-API-Key`, otherwise **401**. Write the check **once**.
""")
L.exercise("""
from enum import StrEnum
from fastapi import Header

# Your models here.

def create_tracker(api_key: str) -> FastAPI:
    raise NotImplementedError("your API here")
""", """
from enum import StrEnum
from fastapi import Header


class Status(StrEnum):
    SENT = "sent"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"


class ApplicationIn(BaseModel):
    company: str = Field(min_length=1, max_length=80)
    role: str = Field(min_length=1)


class ApplicationOut(ApplicationIn):
    id: int
    status: Status


class StatusChange(BaseModel):
    status: Status


def create_tracker(api_key: str) -> FastAPI:
    def check_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
        if x_api_key is None or not secrets.compare_digest(x_api_key.encode(), api_key.encode()):
            raise HTTPException(401, "missing or wrong X-API-Key header")

    app = FastAPI(dependencies=[Depends(check_key)])
    applications: dict[int, ApplicationOut] = {}

    @app.post("/applications", status_code=201)
    def create(body: ApplicationIn) -> ApplicationOut:
        application = ApplicationOut(id=len(applications) + 1, status=Status.SENT, **body.model_dump())
        applications[application.id] = application
        return application

    @app.get("/applications")
    def list_all(status: Status | None = None) -> list[ApplicationOut]:
        return [item for item in applications.values() if status is None or item.status == status]

    @app.post("/applications/{application_id}/status")
    def change_status(application_id: int, body: StatusChange) -> ApplicationOut:
        application = applications.get(application_id)
        if application is None:
            raise HTTPException(404, "unknown application")
        if application.status == Status.REJECTED:
            raise HTTPException(409, "a rejected application cannot change")
        application.status = body.status
        return application

    return app
""")
L.check("10.1", "the tracker API", """
tracker = TestClient(create_tracker("k"), headers={"X-API-Key": "k"})
created = tracker.post("/applications", json={"company": "Cloudy", "role": "AI engineer"})
assert created.status_code == 201, created.text
assert created.json() == {"id": 1, "company": "Cloudy", "role": "AI engineer", "status": "sent"}
tracker.post("/applications", json={"company": "Vectorix", "role": "FDE"})

for headers in ({"X-API-Key": "wrong"}, {"X-API-Key": ""}):
    assert tracker.get("/applications", headers=headers).status_code == 401
assert TestClient(create_tracker("k")).post("/applications", json={}).status_code == 401, "check the key first"
assert tracker.post("/applications", json={"company": "", "role": "x"}).status_code == 422
assert tracker.post("/applications", json={"company": "c" * 81, "role": "x"}).status_code == 422

moved = tracker.post("/applications/2/status", json={"status": "interview"})
assert moved.status_code == 200 and moved.json()["status"] == "interview"
assert [a["id"] for a in tracker.get("/applications", params={"status": "interview"}).json()] == [2]
assert len(tracker.get("/applications").json()) == 2
assert tracker.get("/applications", params={"status": "lost"}).status_code == 422
assert tracker.post("/applications/9/status", json={"status": "offer"}).status_code == 404
tracker.post("/applications/1/status", json={"status": "rejected"})
assert tracker.post("/applications/1/status", json={"status": "offer"}).status_code == 409
assert TestClient(create_tracker("k"), headers={"X-API-Key": "k"}).get("/applications").json() == [], "each app starts empty"
""")
L.md("""
**Go deeper (optional).** Replace the dictionary with the SQLAlchemy models of notebook 3 and a session dependency. If your routes barely change, your design is good.
""")

# ------------------------------------------------------------------ 11 quiz
L.md("""
---
## 11. Quiz
""")
L.quiz([
    {"q": "A route uses a normal SQLAlchemy session. How do you write it?",
     "options": {"A": "`async def`, it is always faster", "B": "`def`, FastAPI runs it in a thread", "C": "It makes no difference"},
     "answer": "B", "why": "A normal session waits in a blocking way. In an async route it would freeze everybody.",
     "wrong": {"A": "Look at the first bar of the chart in section 6.", "C": "Ten requests took ten times longer in one case."}},
    {"q": "A client sends a valid key but asks for a forbidden folder. Which code?",
     "options": {"A": "401", "B": "403", "C": "500"},
     "answer": "B", "why": "401 means \"I don't know who you are\". 403 means \"I know, and it's no\".",
     "wrong": {"A": "The key is right, so we know who it is.", "C": "500 means that our own code crashed."}},
    {"q": "Why have a separate model for the answer (`FileOut`)?",
     "options": {"A": "To avoid sending internal or private fields by accident", "B": "Because FastAPI requires it", "C": "To make the database faster"},
     "answer": "A", "why": "The output model works as a filter: only the declared fields go out.",
     "wrong": {"B": "FastAPI works without it, and then sends everything.", "C": "It doesn't touch the database."}},
    {"q": "What does dependency injection make easier?",
     "options": {"A": "Installing libraries", "B": "Replacing a real database with a test one, without changing the route", "C": "Writing async code"},
     "answer": "B", "why": "The function receives what it needs, so a test can give it something else.",
     "wrong": {"A": "The word *dependency* has two meanings. Here it is what a function needs, not a package.", "C": "Unrelated."}},
    {"q": "Why does starting a scan answer 202 and not 200?",
     "options": {"A": "Because the work is accepted but not finished", "B": "Because something was created", "C": "Because the scan failed"},
     "answer": "A", "why": "The client then asks for the state of the scan until it is done.",
     "wrong": {"B": "That would be 201. A scan was created too, but the important message is \"not finished yet\".", "C": "Failures start with 4 or 5."}},
    {"q": "Two pages of results show the same file twice. The likely cause?",
     "options": {"A": "The sort is not complete: several rows have the same value", "B": "The database is broken", "C": "The limit is too small"},
     "answer": "A", "why": "Add a unique column, like the id, at the end of the ORDER BY.",
     "wrong": {"B": "The database may return equal rows in any order. That's allowed.", "C": "The size of the page doesn't matter."}},
    {"q": "What does CORS protect?",
     "options": {"A": "Your API against scripts and bots", "B": "Users, against other websites using their browser", "C": "The database against injection"},
     "answer": "B", "why": "Only browsers apply it. A script ignores it completely, so you still need a key.",
     "wrong": {"A": "A Python script doesn't look at CORS at all.", "C": "That is the job of parameters in queries."}},
    {"q": "Where should the key check be written?",
     "options": {"A": "In each route, to be explicit", "B": "In the frontend", "C": "Once, on the group of routes, so that new routes are protected by default"},
     "answer": "C", "why": "Security should be the default, not something to remember.",
     "wrong": {"A": "One day somebody forgets one, and nothing warns you.", "B": "Anyone can call the API without your frontend."}},
])

L.md("""
---
## 12. Interview questions
""")
L.fold("What happens when a request arrives at your API?", """
Uvicorn, the server, receives the HTTP text and gives it to FastAPI. FastAPI finds the route, runs its dependencies, such as the key check and the database session, and validates the inputs with Pydantic. If they are wrong, it answers 422 without calling my function. My function calls a service, and its result goes through the output model, which keeps only the public fields. Then the session is closed.
""")
L.fold("When do you use async in Python?", """
When the program spends its time waiting, with libraries made for it: many calls to an LLM or to other services. With blocking libraries, an async route is worse than a normal one, because it freezes the event loop for everybody. I measured it: ten requests of 0.3 seconds took about 3 seconds in a badly written async route, and about 0.3 in a normal one. For heavy computation, async doesn't help: I use a worker or another process.
""")
L.fold("How do you handle a task of ten minutes?", """
The API answers 202 with the id of the job, the work runs in the background, and the client asks for the status. I used FastAPI's BackgroundTasks because I have one server. Its weakness is that the job dies with the process, so at start-up I mark unfinished scans as interrupted. With more load I would use a queue such as Celery with Redis, or SQS.
""")
L.fold("How did you secure your API?", """
A key in a header, compared in constant time, and checked on the whole router so that new routes are protected by default. The API can only read folders from an allowed list, which is empty by default. Inputs are validated, sizes are limited, and sorting uses a closed list. Secrets come from environment variables. For real users I would add accounts with OAuth2, HTTPS, and rate limiting.
""")
L.fold("Why FastAPI and not Django?", """
I needed an API, not a complete website. FastAPI validates inputs from type hints, writes the documentation, and supports streaming, which I need for the chatbot. For a product with accounts, admin pages and many forms, Django would save a lot of time.
""")

L.md("""
---
## 13. Keep this page

**Checklist for a new route**
1. Noun in the path, right method, right success code
2. Input validated, with limits on every size
3. Output model with only the public fields
4. `def`, unless everything inside uses `await`
5. Logic in a service, not in the route
6. Protected by default
7. Tests for the refusals: 401, 403, 404, 409, 422

**Vocabulary**

| English | French | In one line |
|---|---|---|
| request / response | requête / réponse | The two messages of HTTP |
| header | en-tête | Information about the message |
| status code | code de statut | How it went, in three digits |
| endpoint, route | point d'accès, route | A method + a path |
| validation | validation | Refusing wrong data at the border |
| dependency injection | injection de dépendances | Receiving what you need |
| event loop | boucle d'événements | One thread that never waits |
| background task | tâche de fond | Work done after the answer |
| pagination | pagination | Results page by page |
| environment variable | variable d'environnement | A setting given from outside |

### Now, in your terminal
```bash
cd my_project
git switch main && git pull && git switch -c web-api
uv sync && uv run pytest
cp .env.example .env                     # then fill in the key and the allowed folders
uv run alembic upgrade head
uv run uvicorn optistore.api.main:create_app --factory --reload
```
Open http://127.0.0.1:8000/docs, add a folder, scan it, list its duplicates. Then commit, push, and open the pull request. Before `git add`, check that `git status` does **not** show `.env`.

### Official documentation
- FastAPI tutorial: https://fastapi.tiangolo.com/tutorial/ and its page "Concurrency and async / await"
- Pydantic, "Models": https://docs.pydantic.dev
- MDN, HTTP: https://developer.mozilla.org/en-US/docs/Web/HTTP
- OWASP API Security Top 10: https://owasp.org/API-Security/
""")
L.code("""
progress()
""")
L.md("""
**Next: notebook 5.** The door to artificial intelligence. Your API finds files by name and size. Soon it will find them **by meaning**: you type "how much can we spend?" and it finds the page that says "le budget est de 50 000 euros".
""")
