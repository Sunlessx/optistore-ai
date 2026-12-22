# OptiStore

OptiStore understands your files, finds waste, and proposes safe storage savings.
It works on a local folder first. Cloud storage (AWS S3, Azure Blob) comes later.

## Quick start

```bash
uv sync
uv run optistore stats path/to/folder
```

## Development

```bash
uv run pytest
uv run ruff check .
uv run ruff format .
```

## Safety rules

1. Reading is the default. Nothing changes a file without an explicit action.
2. Nothing is ever deleted. Duplicates move to a quarantine folder and can be restored.
