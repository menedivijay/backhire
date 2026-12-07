"""Load the sample jobs into PostgreSQL.

Run from the backhire folder:
    python -m app.seed
Jobs that already exist (same title + company) are skipped.
"""

import json
from pathlib import Path

import app.main  # noqa: F401  (creates tables / new columns)
from app.database import SessionLocal
from app.models import Job

SEED_FILE = Path(__file__).with_name("seed_data.json")


def seed() -> None:
    jobs = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    db = SessionLocal()
    added = 0

    try:
        for data in jobs:
            exists = (
                db.query(Job)
                .filter(Job.title == data["title"], Job.company == data["company"])
                .first()
            )
            if exists:
                continue

            db.add(Job(**data))
            added += 1

        db.commit()
    finally:
        db.close()

    print(f"Seed complete: {added} new job(s) added, {len(jobs) - added} already existed.")


if __name__ == "__main__":
    seed()
