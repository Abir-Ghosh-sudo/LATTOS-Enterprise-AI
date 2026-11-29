
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

folders = [
    "app/templates",
    "app/static/css",
    "app/static/js",
    "worker",
    "infra",
    "scripts",
    "docs",
]

files = [
    ".env",
    ".env.example",
    "app/__init__.py",
    "app/main.py",
    "app/config.py",
    "app/db.py",
    "app/storage.py",
    "app/vector.py",
    "app/rag.py",
    "app/memory.py",
    "app/guardrails.py",
    "app/graph.py",
    "app/observability.py",
    "app/templates/index.html",
    "app/static/css/styles.css",
    "app/static/js/app.js",
    "worker/__init__.py",
    "worker/ingest.py",
    "infra/schema.sql",
    "scripts/init_db.py",
    "docs/SETUP.md",
]

def create_structure():
    print("Creating LATTOS project structure...")

    for folder in folders:
        path = BASE_DIR / folder
        path.mkdir(parents=True, exist_ok=True)
        print(f"[DIR]  {folder}")

    for file in files:
        path = BASE_DIR / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)
        print(f"[FILE] {file}")

    print("\nLATTOS project structure created successfully!")
    print(f"Total folders: {len(folders)}")
    print(f"Total files: {len(files)}")

if __name__ == "__main__":
    print("Script started!")
    create_structure()
