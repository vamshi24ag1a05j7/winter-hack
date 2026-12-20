
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

if not os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
    load_dotenv(BASE_DIR / ".env")


class Settings:
    APP_NAME = os.getenv("APP_NAME", "Blanket Run")

    APP_ENV = os.getenv("APP_ENV", "local")

    AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

    DYNAMODB_TABLE = os.getenv(
        "DYNAMODB_TABLE", "BlanketRun"
    )

    DYNAMODB_ENDPOINT_URL = os.getenv(
        "DYNAMODB_ENDPOINT_URL"
    )

    FRONTEND_URL = os.getenv(
        "FRONTEND_URL", "http://localhost:4200"
    )


settings = Settings()
