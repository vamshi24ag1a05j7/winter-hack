
from uuid import uuid4
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from app.database.dynamodb import table
from app.models.shelter import (
    ShelterCreate,
    ShelterUpdate
)


class ConflictError(Exception):
    pass


def format_shelter(item):

    requested = int(item["requestedQuantity"])
    allocated = int(item["allocatedQuantity"])
    delivered = int(item["deliveredQuantity"])

    pending = max(
        0,
        requested - allocated - delivered
    )

    excess = max(
        0,
        allocated + delivered - requested
    )

    if excess > 0:
        status = "Reassignment Required"

    elif delivered >= requested:
        status = "Fulfilled"

    elif allocated > 0:
        status = "Allocated"

    elif delivered > 0:
        status = "Partially Fulfilled"

    else:
        status = "Pending"

    return {
        **item,
        "pendingQuantity": pending,
        "excessQuantity": excess,
        "status": status
    }


def create_shelter(data: ShelterCreate):

    shelter_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()

    item = {
        "PK": f"REQUEST#{shelter_id}",
        "SK": "PROFILE",
        "entityType": "SHELTER_REQUEST",

        "id": shelter_id,
        **data.model_dump(),

        "allocatedQuantity": 0,
        "deliveredQuantity": 0,

        "version": 1,
        "createdAt": now,
        "updatedAt": now
    }

    table.put_item(
        Item=item,
        ConditionExpression="attribute_not_exists(PK)"
    )

    return format_shelter(item)


def get_shelter(shelter_id: str):

    response = table.get_item(
        Key={
            "PK": f"REQUEST#{shelter_id}",
            "SK": "PROFILE"
        },
        ConsistentRead=True
    )

    item = response.get("Item")

    if not item:
        return None

    return format_shelter(item)


def get_shelters():

    items = []

    options = {
        "FilterExpression": Attr(
            "entityType"
        ).eq("SHELTER_REQUEST")
    }

    while True:

        response = table.scan(**options)

        items.extend(
            response.get("Items", [])
        )

        if "LastEvaluatedKey" not in response:
            break

        options["ExclusiveStartKey"] = (
            response["LastEvaluatedKey"]
        )

    priority_order = {
        "Critical": 0,
        "High": 1,
        "Medium": 2,
        "Low": 3
    }

    results = [
        format_shelter(item)
        for item in items
    ]

    return sorted(
        results,
        key=lambda item: (
            priority_order[item["priority"]],
            item["createdAt"]
        )
    )


def update_shelter(
    shelter_id: str,
    data: ShelterUpdate
):

    current = get_shelter(shelter_id)

    if not current:
        raise LookupError(
            "Shelter request not found"
        )

    if current["version"] != data.version:
        raise ConflictError(
            "Request has changed. Refresh and try again."
        )

    if data.requestedQuantity < current["deliveredQuantity"]:
        raise ValueError(
            "Requested quantity cannot be less than delivered quantity"
        )

    if data.itemType != current["itemType"]:

        if (
            current["allocatedQuantity"] > 0
            or current["deliveredQuantity"] > 0
        ):
            raise ValueError(
                "Cannot change item type after allocation or delivery"
            )

    now = datetime.now(timezone.utc).isoformat()

    try:

        response = table.update_item(

            Key={
                "PK": f"REQUEST#{shelter_id}",
                "SK": "PROFILE"
            },

            UpdateExpression="""
                SET
                    #name = :name,
                    #address = :address,
                    contact = :contact,
                    itemType = :type,
                    requestedQuantity = :quantity,
                    priority = :priority,
                    #version = #version + :one,
                    updatedAt = :now
            """,

            ConditionExpression="""
                attribute_exists(PK)
                AND #version = :expected
            """,

            ExpressionAttributeNames={
                "#name": "name",
                "#address": "address",
                "#version": "version"
            },

            ExpressionAttributeValues={
                ":name": data.name,
                ":address": data.address,
                ":contact": data.contact,
                ":type": data.itemType,
                ":quantity": data.requestedQuantity,
                ":priority": data.priority,
                ":expected": data.version,
                ":one": 1,
                ":now": now
            },

            ReturnValues="ALL_NEW"
        )

    except ClientError as error:

        if (
            error.response["Error"]["Code"]
            == "ConditionalCheckFailedException"
        ):
            raise ConflictError(
                "Request has changed. Refresh and try again."
            ) from error

        raise

    return format_shelter(
        response["Attributes"]
    )
