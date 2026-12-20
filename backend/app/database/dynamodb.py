
import boto3
from app.config import settings


def get_dynamodb_resource():
    options = {
        "region_name": settings.AWS_REGION
    }

    if settings.APP_ENV == "local":
        options.update({
            "endpoint_url": (
                settings.DYNAMODB_ENDPOINT_URL
                or "http://localhost:8001"
            ),
            "aws_access_key_id": "local",
            "aws_secret_access_key": "local"
        })

    return boto3.resource("dynamodb", **options)


dynamodb = get_dynamodb_resource()

dynamodb_client = dynamodb.meta.client

table = dynamodb.Table(settings.DYNAMODB_TABLE)
