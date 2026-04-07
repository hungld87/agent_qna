from typing import Any
import json

import psycopg

from app.core.config import POSTGRES_DSN


CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS ai_agent (
    id SERIAL PRIMARY KEY,
    google_sub TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT,
    given_name TEXT,
    family_name TEXT,
    picture TEXT,
    email_verified BOOLEAN DEFAULT FALSE,
    last_login_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    -- Personalization fields
    nickname TEXT,
    gender TEXT,
    year_of_birth INTEGER,
    hobbies TEXT,
    education_level TEXT,
    -- Knowledge fields
    knowledge_folders JSONB DEFAULT '[]'::JSONB
);
"""

ALTER_TABLE_SQL = [
    "ALTER TABLE ai_agent ADD COLUMN IF NOT EXISTS nickname TEXT",
    "ALTER TABLE ai_agent ADD COLUMN IF NOT EXISTS gender TEXT",
    "ALTER TABLE ai_agent ADD COLUMN IF NOT EXISTS year_of_birth INTEGER",
    "ALTER TABLE ai_agent ADD COLUMN IF NOT EXISTS hobbies TEXT",
    "ALTER TABLE ai_agent ADD COLUMN IF NOT EXISTS education_level TEXT",
    "ALTER TABLE ai_agent ADD COLUMN IF NOT EXISTS knowledge_folders JSONB DEFAULT '[]'::JSONB",
]

UPSERT_SQL = """
INSERT INTO ai_agent (
    google_sub,
    email,
    full_name,
    given_name,
    family_name,
    picture,
    email_verified,
    last_login_at,
    updated_at
)
VALUES (
    %(google_sub)s,
    %(email)s,
    %(full_name)s,
    %(given_name)s,
    %(family_name)s,
    %(picture)s,
    %(email_verified)s,
    NOW(),
    NOW()
)
ON CONFLICT (google_sub)
DO UPDATE SET
    email = EXCLUDED.email,
    full_name = EXCLUDED.full_name,
    given_name = EXCLUDED.given_name,
    family_name = EXCLUDED.family_name,
    picture = EXCLUDED.picture,
    email_verified = EXCLUDED.email_verified,
    last_login_at = NOW(),
    updated_at = NOW()
RETURNING id, google_sub, email, full_name, picture, email_verified, last_login_at;
"""


def _connect() -> psycopg.Connection:
    return psycopg.connect(POSTGRES_DSN)


def ensure_ai_agent_table() -> None:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLE_SQL)
            for statement in ALTER_TABLE_SQL:
                cur.execute(statement)
        conn.commit()


def upsert_google_user(user_payload: dict[str, Any]) -> dict[str, Any]:
    ensure_ai_agent_table()

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(UPSERT_SQL, user_payload)
            row = cur.fetchone()
        conn.commit()

    if not row:
        raise RuntimeError("Failed to persist user into ai_agent")

    columns = [
        "id",
        "google_sub",
        "email",
        "full_name",
        "picture",
        "email_verified",
        "last_login_at",
    ]
    return dict(zip(columns, row))


def get_personalization(email: str) -> dict[str, Any]:
    """Get personalization data for a user."""
    ensure_ai_agent_table()

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT nickname, gender, year_of_birth, hobbies, education_level
                FROM ai_agent WHERE email = %s
                """,
                (email,),
            )
            row = cur.fetchone()
    
    if not row:
        return {}
    
    columns = ["nickname", "gender", "yearOfBirth", "hobbies", "educationLevel"]
    return dict(zip(columns, row))


def update_personalization(email: str, data: dict[str, Any]) -> dict[str, Any]:
    """Update personalization data for a user."""
    ensure_ai_agent_table()

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ai_agent SET
                    nickname = %s,
                    gender = %s,
                    year_of_birth = %s,
                    hobbies = %s,
                    education_level = %s,
                    updated_at = NOW()
                WHERE email = %s
                RETURNING nickname, gender, year_of_birth, hobbies, education_level
                """,
                (
                    data.get("nickname"),
                    data.get("gender"),
                    data.get("yearOfBirth"),
                    data.get("hobbies"),
                    data.get("educationLevel"),
                    email,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    
    if not row:
        return {}
    
    columns = ["nickname", "gender", "yearOfBirth", "hobbies", "educationLevel"]
    return dict(zip(columns, row))


def get_knowledge_folders(email: str) -> list[dict[str, Any]]:
    """Get knowledge folders for a user."""
    ensure_ai_agent_table()

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT knowledge_folders FROM ai_agent WHERE email = %s",
                (email,),
            )
            row = cur.fetchone()
    
    if not row or not row[0]:
        return []
    
    return json.loads(row[0]) if isinstance(row[0], str) else row[0]


def update_knowledge_folders(email: str, folders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Update knowledge folders for a user."""
    ensure_ai_agent_table()

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE ai_agent SET
                    knowledge_folders = %s,
                    updated_at = NOW()
                WHERE email = %s
                RETURNING knowledge_folders
                """,
                (json.dumps(folders), email),
            )
            row = cur.fetchone()
        conn.commit()
    
    if not row or not row[0]:
        return []
    
    return json.loads(row[0]) if isinstance(row[0], str) else row[0]
