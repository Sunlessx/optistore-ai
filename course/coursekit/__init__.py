"""The helper behind the OptiStore notebooks.

It saves your cells as real project files, checks your exercises, runs your
tests and remembers your progress. You never need to edit it.
"""

from coursekit.checks import check, check_mutants, run_tests
from coursekit.progress import progress
from coursekit.project import (
    add_dependencies,
    catch_up,
    playground,
    project_dir,
    setup,
    show_tree,
    terminal,
)
from coursekit.quiz import check_quiz

__all__ = [
    "add_dependencies",
    "catch_up",
    "check",
    "check_mutants",
    "check_quiz",
    "playground",
    "progress",
    "project_dir",
    "run_tests",
    "setup",
    "show_tree",
    "terminal",
]
