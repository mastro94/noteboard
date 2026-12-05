import os
import sys
from pathlib import Path

os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ["DB_URL"] = "sqlite://"  # in memoria
os.environ["STATIC_DIR"] = "/nonexistent"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
