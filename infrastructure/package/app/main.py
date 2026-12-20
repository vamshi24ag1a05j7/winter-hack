from app.routers.delivery import router as delivery_router
from app.routers.volunteer import router as volunteer_router
from app.routers.shelter import router as shelter_router
from app.routers.inventory import router as inventory_router
from app.routers.collection_point import router as collection_point_router
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum
from botocore.exceptions import BotoCoreError, ClientError
from app.routers.reassignment import router as reassignment_router
from app.routers.smart_match import router as smart_match_router

from app.config import settings
from app.database.dynamodb import dynamodb_client


app = FastAPI(
    title="Blanket Run API",
    description="Winter donation and delivery management",
    version="1.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def root():
    return {
        "application": "Blanket Run",
        "message": "Every Blanket Counts",
        "environment": settings.APP_ENV,
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "blanket-run-api"
    }


@app.get("/health/database")
def database_health():
    try:
        response = dynamodb_client.describe_table(
            TableName=settings.DYNAMODB_TABLE
        )

        return {
            "status": "connected",
            "database": "DynamoDB",
            "table": settings.DYNAMODB_TABLE,
            "tableStatus": response["Table"]["TableStatus"]
        }

    except (BotoCoreError, ClientError) as error:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        ) from error

app.include_router(collection_point_router)
app.include_router(inventory_router)
app.include_router(shelter_router)
app.include_router(volunteer_router)
app.include_router(delivery_router)
app.include_router(reassignment_router)
app.include_router(smart_match_router)
handler = Mangum(app)
