from typing import Optional

import jwt
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import models  # noqa: F401  (registers models with Base)
from app.config import CORS_ORIGINS, JWT_ALGORITHM, JWT_SECRET
from app.database import Base, engine
from app.realtime import manager
from app.routes import applications, auth, jobs, talent, uploads

# Create tables that don't exist yet (users, applications, talent_posts, ...)
Base.metadata.create_all(bind=engine)

# create_all() never adds columns to an existing table, so add newer
# job columns here (safe to run on every start).
NEW_JOB_COLUMNS = {
    "experience": "VARCHAR(100)",
    "employment_type": "VARCHAR(50)",
    "skills": "JSON",
    "responsibilities": "JSON",
    "requirements": "JSON",
    "benefits": "JSON",
    "about_company": "TEXT",
    "vacancies": "INTEGER",
    "logo_color": "VARCHAR(20)",
    "created_at": "TIMESTAMPTZ DEFAULT NOW()",
    "recruiter_id": "INTEGER REFERENCES users(id) ON DELETE SET NULL",
    "state": "VARCHAR(80)",
    "district": "VARCHAR(80)",
    "city": "VARCHAR(80)",
}

NEW_COLUMNS = {
    "jobs": NEW_JOB_COLUMNS,
    "users": {"state": "VARCHAR(80)", "district": "VARCHAR(80)", "city": "VARCHAR(80)"},
    "talent_posts": {
        "state": "VARCHAR(80)",
        "district": "VARCHAR(80)",
        "city": "VARCHAR(80)",
        "phone": "VARCHAR(30)",
        "email": "VARCHAR(255)",
        "resume_url": "VARCHAR(300)",
    },
}

with engine.begin() as connection:
    for table, columns in NEW_COLUMNS.items():
        for column, column_type in columns.items():
            connection.execute(
                text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {column_type}")
            )
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_jobs_recruiter_id ON jobs (recruiter_id)"))

    # Older rows have NULL in list columns; store empty lists instead
    for table, column in (
        ("jobs", "skills"),
        ("jobs", "responsibilities"),
        ("jobs", "requirements"),
        ("jobs", "benefits"),
        ("talent_posts", "skills"),
    ):
        connection.execute(text(f"UPDATE {table} SET {column} = '[]'::json WHERE {column} IS NULL"))

app = FastAPI(
    title="Hire Backend API",
    description="Backend API for the Hire job app (students & recruiters)",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(applications.router)
app.include_router(talent.router)
app.include_router(uploads.router)

# Serve uploaded resumes, e.g. /uploads/resumes/12-ab34.pdf
app.mount("/uploads", StaticFiles(directory=str(uploads.UPLOAD_ROOT)), name="uploads")


# Real-time channel. Pass ?token=<login token> to get private updates too.
@app.websocket("/ws/jobs")
async def jobs_websocket(websocket: WebSocket, token: Optional[str] = Query(None)):
    user_id = None
    if token:
        try:
            user_id = int(jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])["sub"])
        except (jwt.PyJWTError, KeyError, ValueError):
            user_id = None

    await manager.connect(websocket, user_id)
    try:
        while True:
            # Clients may send "ping" to keep the connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.get("/")
def home():
    return {"message": "Welcome to Hire Backend API", "status": "running"}


@app.get("/health")
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"server": "running", "database": "connected"}
