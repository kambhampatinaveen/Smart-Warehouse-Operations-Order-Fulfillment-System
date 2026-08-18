import os
import tempfile
import pytest
from pathlib import Path

# Set the DATABASE_PATH env var early before importing anything else
db_fd, temp_db_path = tempfile.mkstemp()
os.close(db_fd)
os.environ['DATABASE_PATH'] = temp_db_path

import models
# Override the model's DB_PATH directly to ensure it uses the temp db
models.DB_PATH = Path(temp_db_path)

from app import app as flask_app
from models import init_db, get_db

@pytest.fixture(scope='session', autouse=True)
def cleanup_temp_db():
    yield
    try:
        os.unlink(temp_db_path)
    except OSError:
        pass

@pytest.fixture(autouse=True)
def setup_database():
    """Drops all tables and re-initializes/seeds the database for each test to ensure isolation."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall() if not row[0].startswith('sqlite_')]
    
    # Disable foreign key checks for dropping tables
    cursor.execute("PRAGMA foreign_keys = OFF")
    for table in tables:
        cursor.execute(f"DROP TABLE IF EXISTS {table}")
    cursor.execute("PRAGMA foreign_keys = ON")
    conn.commit()
    conn.close()
    
    # Initialize and seed database
    init_db()

    # Clear all seeded entries so tests can insert custom IDs without conflicts
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = OFF")
    for table in tables:
        cursor.execute(f"DELETE FROM {table}")
    cursor.execute("PRAGMA foreign_keys = ON")
    conn.commit()
    conn.close()

@pytest.fixture
def app():
    flask_app.config.update({
        "TESTING": True,
        "DATABASE": temp_db_path,
        "SECRET_KEY": "test-secret-key"
    })
    return flask_app

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def db_conn():
    conn = get_db()
    yield conn
    conn.close()
