
from uuid import uuid4
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from app.database.dynamodb import table

from app.models.volunteer import (
    VolunteerCreate,
    VolunteerUpdate
)


class ConflictError(Exception):
    pass


# Create volunteer

def create_volunteer(data: VolunteerCreate):

    volunteer_id = str(uuid4())

    now = datetime.now(
        timezone.utc
    ).isoformat()

    item = {
        "PK": f"VOLUNTEER#{volunteer_id}",
        "SK": "PROFILE",
        "entityType": "VOLUNTEER",
        "id": volunteer_id,
        **data.model_dump(),
        "version": 1,
        "createdAt": now,
        "updatedAt": now
    }

    table.put_item(
        Item=item,
        ConditionExpression="attribute_not_exists(PK)"
    )

    return item


# Get all volunteers

def get_volunteers():

    options = {
        "FilterExpression":
            Attr("entityType").eq("VOLUNTEER")
    }

    items = []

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

    return sorted(
        items,
        key=lambda item: item["name"].lower()
    )


# Get volunteer by ID

def get_volunteer(volunteer_id: str):

    response = table.get_item(

        Key={
            "PK": f"VOLUNTEER#{volunteer_id}",
            "SK": "PROFILE"
        },

        ConsistentRead=True
    )

    return response.get("Item")


# Get available volunteers

def get_available_volunteers():

    return [
        volunteer
        for volunteer in get_volunteers()
        if volunteer["status"] == "Available"
    ]


# Update volunteer

def update_volunteer(
    volunteer_id: str,
    data: VolunteerUpdate
):

    current = get_volunteer(volunteer_id)

    if not current:

        raise LookupError(
            "Volunteer not found."
        )

    if int(current["version"]) != data.version:

        raise ConflictError(
            "Volunteer profile has changed. "
            "Refresh and try again."
        )

    if current["status"] == "Busy":

        raise ConflictError(
            "Volunteer has an active delivery "
            "and cannot be edited."
        )

    now = datetime.now(
        timezone.utc
    ).isoformat()

    try:

        response = table.update_item(

            Key={
                "PK": f"VOLUNTEER#{volunteer_id}",
                "SK": "PROFILE"
            },

            UpdateExpression="""
                SET
                    #name = :name,
                    phone = :phone,
                    #location = :location,
                    vehicleType = :vehicle,
                    #capacity = :capacity,
                    #status = :status,
                    #version = #version + :one,
                    updatedAt = :now
            """,

            ConditionExpression="""
                attribute_exists(PK)
                AND #version = :expected
                AND #status <> :busy
            """,

            ExpressionAttributeNames={
                "#name": "name",
                "#location": "location",
                "#capacity": "capacity",
                "#status": "status",
                "#version": "version"
            },

            ExpressionAttributeValues={
                ":name": data.name,
                ":phone": data.phone,
                ":location": data.location,
                ":vehicle": data.vehicleType,
                ":capacity": data.capacity,
                ":status": data.status,
                ":expected": data.version,
                ":busy": "Busy",
                ":one": 1,
                ":now": now
            },

            ReturnValues="ALL_NEW"
        )

        return response["Attributes"]

    except ClientError as error:

        if (
            error.response["Error"]["Code"]
            == "ConditionalCheckFailedException"
        ):

            raise ConflictError(
                "Volunteer profile or availability "
                "has changed. Refresh and try again."
            ) from error

        raise
