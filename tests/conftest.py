import os
import sys
from pathlib import Path

os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ["DB_URL"] = "sqlite://"  # in memoria
os.environ["STATIC_DIR"] = "/nonexistent"
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "api"), str(ROOT)]
