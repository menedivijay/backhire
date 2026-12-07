"""Copy resume files from disk into the database (resume_files table).

Use it once when moving to a host without a permanent disk (e.g. Render + Neon):
    1. tar -xzf backups/uploads-XXXX.tgz          (creates ./uploads/resumes/...)
    2. DATABASE_URL="<neon url>" JWT_SECRET=x UPLOAD_DIR=./uploads python -m app.import_resumes
Files already in the database are skipped, so it is safe to run again.
"""

from app import models  # noqa: F401
from app.database import Base, SessionLocal, engine
from app.models import ResumeFile
from app.routes.uploads import CONTENT_TYPES, RESUME_DIR, SAFE_NAME


def main():
    Base.metadata.create_all(bind=engine)
    added = skipped = 0
    with SessionLocal() as db:
        for path in sorted(RESUME_DIR.glob("*")):
            if not path.is_file() or not SAFE_NAME.match(path.name):
                continue
            if db.get(ResumeFile, path.name):
                skipped += 1
                continue
            db.add(ResumeFile(
                name=path.name,
                content=path.read_bytes(),
                content_type=CONTENT_TYPES[path.suffix.lower()],
            ))
            db.commit()
            added += 1
    print(f"Imported {added} resume(s) from {RESUME_DIR}; {skipped} already in the database.")


if __name__ == "__main__":
    main()
