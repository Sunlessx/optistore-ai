import pytest
from sqlalchemy.orm import Session

from optistore.db.models import Base, Location
from optistore.db.session import make_engine, make_session_factory


@pytest.fixture
def session_factory(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "test.db"
    engine = make_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture
def session(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture
def folder(tmp_path):
    """A folder with one pair of duplicates, one text and one broken document."""
    (tmp_path / "report.txt").write_text("The budget is 50 000 euros.", encoding="utf-8")
    (tmp_path / "copy").mkdir()
    (tmp_path / "copy" / "report.txt").write_text("The budget is 50 000 euros.", encoding="utf-8")
    (tmp_path / "plan.md").write_text("# Plan\n\nMove cold files.", encoding="utf-8")
    (tmp_path / "broken.pdf").write_bytes(b"not a pdf")
    return tmp_path


@pytest.fixture
def location(session: Session, folder) -> Location:
    location = Location(name="test", kind="local", uri=str(folder))
    session.add(location)
    session.commit()
    return location
