import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

# --- Database Connection ---

def get_db_connection():
    """Establishes a connection to the database."""
    try:
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT")
        )
        return conn
    except psycopg2.OperationalError as e:
        print(f"Error: Could not connect to PostgreSQL database.")
        print(f"Please check your .env settings and ensure PostgreSQL is running.")
        print(f"Details: {e}")
        exit()

# --- Table Creation (Run this once) ---

TABLES = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        status TEXT NOT NULL,
        id_image TEXT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS events (
        id SERIAL PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        conducted_by TEXT,
        objective TEXT,
        language TEXT,
        location_text TEXT,
        location_map_link TEXT,
        amount REAL,
        prize REAL,
        contact TEXT,
        provider_username TEXT REFERENCES users(username)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS event_dates (
        id SERIAL PRIMARY KEY,
        event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
        day DATE NOT NULL,
        from_time TIME NOT NULL,
        to_time TIME NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS registrations (
        id SERIAL PRIMARY KEY,
        user_username TEXT REFERENCES users(username),
        event_name TEXT REFERENCES events(name),
        paid REAL,
        contact TEXT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS rejected_users (
        id SERIAL PRIMARY KEY,
        username TEXT,
        email TEXT,
        reason TEXT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS rejected_providers (
        id SERIAL PRIMARY KEY,
        username TEXT,
        email TEXT,
        reason TEXT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS pending_emails (
        id SERIAL PRIMARY KEY,
        func TEXT,
        args_json TEXT,
        kwargs_json TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """
]

def init_db():
    """
    Initializes the database by creating all necessary tables.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                for table_sql in TABLES:
                    cur.execute(table_sql)
        print("Database tables created successfully.")
    except Exception as e:
        print(f"Error creating tables: {e}")

if __name__ == "__main__":
    # Run this file directly to create your tables
    # py codecenter/db.py
    print("Initializing database...")
    init_db()