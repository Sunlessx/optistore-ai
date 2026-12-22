"""Remember which exercises are done."""

from coursekit import state

FILE = state.STATE / "progress.json"


def record(exercise: str, passed: bool) -> None:
    done = state.read_json(FILE, {})
    notebook = done.setdefault(state.current["notebook"], {})
    notebook[exercise] = passed or notebook.get(exercise, False)
    state.write_json(FILE, done)


def progress() -> None:
    """Show what is done in every notebook."""
    done = state.read_json(FILE, {})
    for path in sorted(state.DATA.glob("*.json")):
        lesson = state.read_json(path, {})
        results = done.get(path.stem, {})
        exercises = lesson["exercises"]
        count = sum(bool(results.get(exercise)) for exercise in exercises)
        filled = round(20 * count / len(exercises)) if exercises else 0
        bar = "█" * filled + "░" * (20 - filled)
        print(f"{path.stem}  {bar}  {count:>2}/{len(exercises)}  {lesson['title']}")
        if path.stem == state.current["notebook"] and count < len(exercises):
            missing = [exercise for exercise in exercises if not results.get(exercise)]
            print(f"    still to do: {', '.join(missing)}")
