import os
from pathlib import Path

from dotenv import load_dotenv

# Read Backend/.env into environment variables. Real environment variables win,
# so a deployed server can set its own values without a .env file.
load_dotenv(Path(__file__).parent / ".env")


def required(name: str) -> str:
    """Return a setting, or stop at startup with a clear message."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is missing. Add it to Backend/.env (see .env.example).")
    return value


DATABASE_URL = required("DATABASE_URL")

MODEL_BASE_URL = required("MODEL_BASE_URL")
MODEL_API_KEY = required("MODEL_API_KEY")
MODEL_NAME = required("MODEL_NAME")

COGNITO_ISSUER = required("COGNITO_ISSUER")
COGNITO_CLIENT_ID = required("COGNITO_CLIENT_ID")

FRONTEND_ORIGIN = required("FRONTEND_ORIGIN")
