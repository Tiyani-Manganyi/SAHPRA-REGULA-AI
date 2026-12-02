"""Vercel serverless entry point — exposes the FastAPI app as native ASGI."""
import sys
import os

# Ensure the project root is on sys.path so `backend.app` resolves.
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _root not in sys.path:
    sys.path.insert(0, _root)

# Point the data directory to /tmp (writable in serverless).
os.environ.setdefault("DATA_DIR", "/tmp/data")
os.environ.setdefault("ENVIRONMENT", "production")

from backend.app.main import app  # noqa: E402
