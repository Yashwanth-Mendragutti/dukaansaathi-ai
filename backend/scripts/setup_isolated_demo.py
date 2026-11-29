"""
Create and seed an isolated demo database at data/demo_isolated.db
without touching data/dukaansaathi.db.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy.orm import sessionmaker
from app.database import Base, build_engine
from scripts.seed_demo import seed_demo_data


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent.parent
    demo_db = repo_root / "data" / "demo_isolated.db"
    if demo_db.exists():
        demo_db.unlink()

    engine = build_engine(f"sqlite:///{demo_db.as_posix()}")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with Session() as db:
        seed_demo_data(db)
    engine.dispose()
    print(f"Isolated demo database ready at: {demo_db}")


if __name__ == "__main__":
    main()
