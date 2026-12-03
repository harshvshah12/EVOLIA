"""ASGI root entrypoint for Vercel FastAPI Services & Uvicorn."""
from evolia.main import app

__all__ = ["app"]
