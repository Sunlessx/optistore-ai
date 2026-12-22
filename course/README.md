# OptiStore: the course

Build a complete AI project from an empty folder, one notebook at a time. Each notebook explains the ideas, makes you write the code, checks it, and saves it into **your real project** in `my_project/`.

| Notebook | You learn | OptiStore can... |
|---|---|---|
| [1. Foundations](notebooks/01_foundations.ipynb) | Professional Python, Git, tests, CI | measure a folder from the terminal |
| [2. Storage and duplicates](notebooks/02_storage_and_duplicates.ipynb) | Interfaces, hashing, streams, safe deletion, text extraction | find exact duplicates, on any storage |
| [3. Database](notebooks/03_database.ipynb) | SQL, indexes, transactions, SQLAlchemy, Alembic | remember everything, and only read what changed |
| [4. FastAPI](notebooks/04_fastapi.ipynb) | HTTP, Pydantic, dependency injection, async, security | be used by any other program |
| [5. Semantic search](notebooks/05_semantic_search.ipynb) | Embeddings, evaluation, chunking, vector indexes | find a file by its meaning, in French or English |

Plan about 3 hours per notebook, in two or three sittings.

## Install (once)

You need [VS Code](https://code.visualstudio.com) with its **Python** and **Jupyter** extensions, [Git](https://git-scm.com), and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
cd course
uv sync
```

This creates a `.venv` folder with everything you need. Then open the `course` folder in VS Code, open `notebooks/01_foundations.ipynb`, click **Select Kernel** at the top right, and choose the Python of `.venv`.

You prefer the browser? `uv run jupyter lab`

## How to work

1. Run the cells **in order**, from the top. The first cell checks that everything is ready.
2. When you read **Predict**, stop and say your answer before running the cell. This is where you learn the most.
3. In exercises, replace each `____`. Then run the check below it.
4. Stuck? Open hint 1, then hint 2. Try for 15 minutes before opening the solution in `solutions/`.
5. If you opened the solution, close it and write the code again from memory.
6. At the end, do the "in your terminal" part: that is your real project, with Git and pull requests.

Do the interview questions out loud. If you can explain it, you know it.

## Good to know

- `my_project/` is your project, a normal folder with its own Git repository. Your GitHub will show this one, not the course.
- **Stopped in the middle?** Run the cells again from the top. Your files are safe.
- **Want to jump to a later notebook?** Its first cell tells you how to get the finished files of the previous ones (`catch_up()`).
- **A cell never ends?** There is probably an endless loop. Press the ■ button.
- **Something strange happens?** *Restart Kernel*, then *Run All Above*.
- **Windows and `cp`:** use PowerShell or Git Bash. Both know the commands of the course.

## For the curious

| Folder | Content |
|---|---|
| `coursekit/` | The small tool behind the notebooks: checks, progress, saved files |
| `reference/` | The finished project after notebook 5. **Spoilers!** |
| `authoring/` | The source of the notebooks. `python authoring/verify.py` rebuilds the project from an empty folder and proves that every exercise can be solved |
| `extras/compare_models.py` | The exam used to choose the embedding model |
