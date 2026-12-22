"""Multiple-choice questions, with an explanation for every answer."""

from coursekit import state
from coursekit.display import box
from coursekit.progress import record


def check_quiz(answers: dict[str, str]) -> None:
    """Compare your letters with the right ones and explain each answer."""
    questions = state.lesson_data(state.current["notebook"])["quiz"]
    score = 0
    for name, question in questions.items():
        given = str(answers.get(name, "")).strip().upper()
        if given == "":
            box("todo", f"{name}: no answer yet")
        elif given == question["answer"]:
            score += 1
            box("good", f"{name}: {given} is right", question["why"])
        else:
            hint = question["wrong"].get(given, "Choose one of the letters above.")
            box("bad", f"{name}: {given} is not the best answer", hint)
    record("quiz", score == len(questions))
    print(f"Score: {score}/{len(questions)}")
