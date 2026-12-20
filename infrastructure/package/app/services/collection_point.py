
from uuid import uuid4
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr

from app.database.dynamodb import table
from app.models.collection_point import CollectionPointCreate


def create_collection_point(data: CollectionPointCreate):

    point_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()

    item = {
        "PK": f"POINT#{point_id}",
        "SK": "PROFILE",
        "entityType": "COLLECTION_POINT",
        "id": point_id,
        "name": data.name,
        "address": data.address,
        "contact": data.contact,
        "createdAt": now,
        "updatedAt": now,
        "version": 1
    }

    table.put_item(
        Item=item,
        ConditionExpression="attribute_not_exists(PK)"
    )

    return item


def get_collection_points():

    options = {
        "FilterExpression": Attr("entityType").eq(
            "COLLECTION_POINT"
        )
    }

    items = []

    while True:

        response = table.scan(**options)

        items.extend(response.get("Items", []))

        if "LastEvaluatedKey" not in response:
            break

        options["ExclusiveStartKey"] = (
            response["LastEvaluatedKey"]
        )

    return items


def get_collection_point(point_id: str):

    response = table.get_item(
        Key={
            "PK": f"POINT#{point_id}",
            "SK": "PROFILE"
        }
    )

    return response.get("Item")
