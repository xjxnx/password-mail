import os
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

APP_MASTER_PASSWORD = os.getenv("APP_MASTER_PASSWORD", "change-me")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:////app/data/accounts.db")


def database_path() -> Path:
    if DATABASE_URL.startswith("sqlite:///"):
        return Path(DATABASE_URL.replace("sqlite:///", "", 1))
    return Path("/app/data/accounts.db")


DB_PATH = database_path()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Account Manager", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email_address TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_emails_address ON emails(email_address);

            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email_id INTEGER NOT NULL,
                platform TEXT NOT NULL,
                username TEXT NOT NULL,
                password TEXT NOT NULL,
                totp_secret TEXT,
                recovery_email TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_accounts_email_id ON accounts(email_id);
            CREATE INDEX IF NOT EXISTS idx_accounts_search ON accounts(username, platform);
            CREATE INDEX IF NOT EXISTS idx_accounts_recovery ON accounts(recovery_email);
            """
        )


@app.on_event("startup")
def startup() -> None:
    init_db()


def require_auth(x_app_password: str | None = Header(default=None)) -> None:
    if x_app_password != APP_MASTER_PASSWORD:
        raise HTTPException(status_code=401, detail="Unauthorized")


class LoginRequest(BaseModel):
    password: str


class EmailCreate(BaseModel):
    email_address: str = Field(min_length=3, max_length=255)


class AccountUpsert(BaseModel):
    id: int | None = None
    email_id: int
    platform: str = Field(min_length=1, max_length=80)
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=255)
    totp_secret: str | None = None
    recovery_email: str | None = None


@app.post("/api/login")
def login(payload: LoginRequest) -> dict[str, bool]:
    if payload.password != APP_MASTER_PASSWORD:
        raise HTTPException(status_code=401, detail="Password incorrect")
    return {"ok": True}


@app.get("/api/data/tree", dependencies=[Depends(require_auth)])
def get_tree() -> list[dict[str, Any]]:
    with get_db() as conn:
        emails = [row_to_dict(row) for row in conn.execute("SELECT * FROM emails ORDER BY email_address COLLATE NOCASE")]
        accounts = [row_to_dict(row) for row in conn.execute("SELECT * FROM accounts ORDER BY platform COLLATE NOCASE, username COLLATE NOCASE")]

    grouped: dict[int, list[dict[str, Any]]] = {}
    for account in accounts:
        grouped.setdefault(account["email_id"], []).append(account)

    for email in emails:
        email["accounts"] = grouped.get(email["id"], [])
    return emails


@app.get("/api/search", dependencies=[Depends(require_auth)])
def search(q: str = Query(default="", max_length=255)) -> list[dict[str, Any]]:
    keyword = f"%{q.strip()}%"
    if not q.strip():
        return []
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT
                a.id,
                a.email_id,
                e.email_address,
                a.platform,
                a.username,
                a.password,
                a.totp_secret,
                a.recovery_email,
                a.updated_at
            FROM accounts a
            JOIN emails e ON a.email_id = e.id
            WHERE e.email_address LIKE ?
               OR a.username LIKE ?
               OR a.platform LIKE ?
               OR a.recovery_email LIKE ?
            ORDER BY e.email_address COLLATE NOCASE, a.platform COLLATE NOCASE
            LIMIT 100
            """,
            (keyword, keyword, keyword, keyword),
        ).fetchall()
    return [row_to_dict(row) for row in rows]


@app.post("/api/emails", dependencies=[Depends(require_auth)])
def create_email(payload: EmailCreate) -> dict[str, Any]:
    try:
        with get_db() as conn:
            cursor = conn.execute("INSERT INTO emails(email_address) VALUES (?)", (payload.email_address.strip(),))
            row = conn.execute("SELECT * FROM emails WHERE id = ?", (cursor.lastrowid,)).fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Email already exists") from None
    return row_to_dict(row)


@app.delete("/api/emails/{email_id}", dependencies=[Depends(require_auth)])
def delete_email(email_id: int) -> dict[str, bool]:
    with get_db() as conn:
        cursor = conn.execute("DELETE FROM emails WHERE id = ?", (email_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Email not found")
    return {"ok": True}


@app.post("/api/accounts", dependencies=[Depends(require_auth)])
def upsert_account(payload: AccountUpsert) -> dict[str, Any]:
    with get_db() as conn:
        email = conn.execute("SELECT id FROM emails WHERE id = ?", (payload.email_id,)).fetchone()
        if not email:
            raise HTTPException(status_code=404, detail="Email not found")

        if payload.id:
            conn.execute(
                """
                UPDATE accounts
                SET email_id = ?, platform = ?, username = ?, password = ?, totp_secret = ?, recovery_email = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    payload.email_id,
                    payload.platform.strip(),
                    payload.username.strip(),
                    payload.password,
                    payload.totp_secret,
                    payload.recovery_email,
                    payload.id,
                ),
            )
            account_id = payload.id
        else:
            cursor = conn.execute(
                """
                INSERT INTO accounts(email_id, platform, username, password, totp_secret, recovery_email)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.email_id,
                    payload.platform.strip(),
                    payload.username.strip(),
                    payload.password,
                    payload.totp_secret,
                    payload.recovery_email,
                ),
            )
            account_id = cursor.lastrowid

        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    return row_to_dict(row)


@app.delete("/api/accounts/{account_id}", dependencies=[Depends(require_auth)])
def delete_account(account_id: int) -> dict[str, bool]:
    with get_db() as conn:
        cursor = conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"ok": True}


static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str) -> FileResponse:
        target = static_dir / full_path
        if full_path and target.exists() and target.is_file():
            return FileResponse(target)
        return FileResponse(static_dir / "index.html")
