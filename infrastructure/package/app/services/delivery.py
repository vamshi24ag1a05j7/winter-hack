
from uuid import uuid4
from datetime import datetime, timezone

import boto3

from boto3.dynamodb.conditions import Attr
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

from app.config import settings
from app.database.dynamodb import table
from app.models.delivery import DeliveryClaim


class ConflictError(Exception):
    pass


# Create low-level DynamoDB client

client_options = {
    "region_name": settings.AWS_REGION
}

if settings.APP_ENV == "local":
    client_options.update({
        "endpoint_url": settings.DYNAMODB_ENDPOINT_URL,
        "aws_access_key_id": "local",
        "aws_secret_access_key": "local"
    })

transaction_client = boto3.client(
    "dynamodb",
    **client_options
)

serializer = TypeSerializer()


def serialize(data):

    return {
        key: serializer.serialize(value)
        for key, value in data.items()
    }


# Read a record consistently

def get_record(pk, sk="PROFILE"):

    response = table.get_item(
        Key={
            "PK": pk,
            "SK": sk
        },
        ConsistentRead=True
    )

    return response.get("Item")


# Execute atomic DynamoDB transaction

def execute_delivery_transaction(operations):

    try:

        transaction_client.transact_write_items(
            TransactItems=operations
        )

    except ClientError as error:

        code = error.response["Error"]["Code"]

        if code == "TransactionCanceledException":

            reasons = error.response.get(
                "CancellationReasons", []
            )

            if any(
                reason.get("Code") in (
                    "ConditionalCheckFailed",
                    "TransactionConflict"
                )
                for reason in reasons
            ):

                raise ConflictError(
                    "Delivery or related resources have "
                    "changed. Refresh and try again."
                ) from error

        if code == "TransactionConflictException":

            raise ConflictError(
                "Another operation is being processed. "
                "Refresh and try again."
            ) from error

        raise


# Claim delivery

def claim_delivery(data: DeliveryClaim):

    quantity = data.quantity

    volunteer_key = {
        "PK": f"VOLUNTEER#{data.volunteerId}",
        "SK": "PROFILE"
    }

    inventory_key = {
        "PK": f"POINT#{data.collectionPointId}",
        "SK": f"STOCK#{data.itemType}"
    }

    shelter_key = {
        "PK": f"REQUEST#{data.shelterRequestId}",
        "SK": "PROFILE"
    }

    volunteer = get_record(
        volunteer_key["PK"]
    )

    inventory = get_record(
        inventory_key["PK"],
        inventory_key["SK"]
    )

    shelter = get_record(
        shelter_key["PK"]
    )

    collection_point = get_record(
        inventory_key["PK"]
    )

    # Validate records

    if not volunteer:
        raise LookupError("Volunteer not found.")

    if not collection_point:
        raise LookupError("Collection point not found.")

    if not inventory:
        raise LookupError("Inventory not found.")

    if not shelter:
        raise LookupError("Shelter request not found.")

    # Validate volunteer

    if volunteer["status"] != "Available":

        raise ConflictError(
            "Volunteer is no longer available."
        )

    if quantity > int(volunteer["capacity"]):

        raise ValueError(
            "Quantity exceeds volunteer capacity."
        )

    # Validate inventory

    if int(inventory["availableQuantity"]) < quantity:

        raise ConflictError(
            "Insufficient available inventory."
        )

    # Validate shelter demand

    if shelter["itemType"] != data.itemType:

        raise ValueError(
            "Item type does not match shelter request."
        )

    pending = (
        int(shelter["requestedQuantity"])
        - int(shelter["allocatedQuantity"])
        - int(shelter["deliveredQuantity"])
    )

    if quantity > pending:

        raise ConflictError(
            "Quantity exceeds pending shelter demand."
        )

    delivery_id = str(uuid4())

    now = datetime.now(
        timezone.utc
    ).isoformat()

    delivery = {

        "PK": f"DELIVERY#{delivery_id}",

        "SK": "PROFILE",

        "entityType": "DELIVERY",

        "id": delivery_id,

        "volunteerId": data.volunteerId,

        "volunteerName": volunteer["name"],

        "collectionPointId": data.collectionPointId,

        "collectionPointName": collection_point["name"],

        "shelterRequestId": data.shelterRequestId,

        "shelterName": shelter["name"],

        "itemType": data.itemType,

        "quantity": quantity,

        "status": "Claimed",

        "version": 1,

        "createdAt": now,

        "updatedAt": now

    }

    operations = [

        # 1. Reserve inventory

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(inventory_key),

                "UpdateExpression": """
                    SET availableQuantity =
                        availableQuantity - :qty,

                        reservedQuantity =
                        reservedQuantity + :qty,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND availableQuantity >= :qty
                    AND #version = :expected
                """,

                "ExpressionAttributeNames": {
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":qty": quantity,
                    ":one": 1,
                    ":now": now,
                    ":expected": int(
                        inventory["version"]
                    )
                })

            }
        },

        # 2. Allocate shelter supplies

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(shelter_key),

                "UpdateExpression": """
                    SET allocatedQuantity =
                        allocatedQuantity + :qty,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND #version = :expected
                    AND itemType = :type
                """,

                "ExpressionAttributeNames": {
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":qty": quantity,
                    ":one": 1,
                    ":now": now,
                    ":type": data.itemType,
                    ":expected": int(
                        shelter["version"]
                    )
                })

            }
        },

        # 3. Mark volunteer as Busy

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(volunteer_key),

                "UpdateExpression": """
                    SET #status = :busy,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND #status = :available
                    AND #capacity >= :qty
                    AND #version = :expected
                """,

                "ExpressionAttributeNames": {
                    "#status": "status",
                    "#version": "version",
                    "#capacity": "capacity"
                },

                "ExpressionAttributeValues": serialize({
                    ":busy": "Busy",
                    ":available": "Available",
                    ":qty": quantity,
                    ":one": 1,
                    ":now": now,
                    ":expected": int(
                        volunteer["version"]
                    )
                })

            }
        },

        # 4. Create delivery record

        {
            "Put": {

                "TableName": settings.DYNAMODB_TABLE,

                "Item": serialize(delivery),

                "ConditionExpression":
                    "attribute_not_exists(PK)"

            }
        }

    ]

    execute_delivery_transaction(operations)

    return delivery


# Get all deliveries

def get_deliveries():

    options = {

        "FilterExpression":
            Attr("entityType").eq("DELIVERY")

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

        key=lambda item: item["createdAt"],

        reverse=True

    )


# Get delivery by ID

def get_delivery(delivery_id: str):

    return get_record(
        f"DELIVERY#{delivery_id}"
    )


# Validate delivery status and version

def validate_delivery(
    delivery_id,
    expected_version,
    expected_status
):

    delivery = get_delivery(delivery_id)

    if not delivery:

        raise LookupError(
            "Delivery not found."
        )

    if int(delivery["version"]) != expected_version:

        raise ConflictError(
            "Delivery has changed. "
            "Refresh and try again."
        )

    if delivery["status"] != expected_status:

        raise ConflictError(
            f"Delivery must be in "
            f"'{expected_status}' status."
        )

    return delivery


# ==========================================
# PHASE 18: VOLUNTEER RELEASE HELPERS
# ==========================================

# Find other active deliveries assigned
# to the same volunteer.

def get_other_active_deliveries(
    volunteer_id: str,
    current_delivery_id: str
):

    options = {

        "FilterExpression": (

            Attr("entityType").eq("DELIVERY")

            & Attr("volunteerId").eq(volunteer_id)

            & Attr("status").is_in([
                "Claimed",
                "In Transit"
            ])

        ),

        "ConsistentRead": True

    }

    deliveries = []

    while True:

        response = table.scan(**options)

        deliveries.extend(
            response.get("Items", [])
        )

        if "LastEvaluatedKey" not in response:
            break

        options["ExclusiveStartKey"] = (
            response["LastEvaluatedKey"]
        )

    return [

        delivery

        for delivery in deliveries

        if delivery["id"] != current_delivery_id

    ]


# Build volunteer update transaction operation

def build_volunteer_release_operation(delivery):

    volunteer_id = delivery["volunteerId"]

    volunteer = get_record(
        f"VOLUNTEER#{volunteer_id}"
    )

    if not volunteer:

        raise LookupError(
            "Volunteer not found."
        )

    if volunteer["status"] != "Busy":

        raise ConflictError(
            "Volunteer assignment has changed."
        )

    other_deliveries = get_other_active_deliveries(
        volunteer_id,
        delivery["id"]
    )

    # Keep volunteer Busy when other active
    # deliveries still exist.

    next_status = (
        "Busy"
        if other_deliveries
        else "Available"
    )

    now = datetime.now(
        timezone.utc
    ).isoformat()

    return {

        "Update": {

            "TableName": settings.DYNAMODB_TABLE,

            "Key": serialize({

                "PK": f"VOLUNTEER#{volunteer_id}",

                "SK": "PROFILE"

            }),

            "UpdateExpression": (
                "SET #status = :nextStatus, "
                "#version = #version + :one, "
                "updatedAt = :now"
            ),

            "ConditionExpression": (
                "attribute_exists(PK) "
                "AND #status = :busy "
                "AND #version = :expected"
            ),

            "ExpressionAttributeNames": {
                "#status": "status",
                "#version": "version"
            },

            "ExpressionAttributeValues": serialize({

                ":nextStatus": next_status,

                ":busy": "Busy",

                ":expected": int(
                    volunteer["version"]
                ),

                ":one": 1,

                ":now": now

            })

        }

    }


# ==========================================
# CONFIRM PICKUP
# ==========================================

def confirm_pickup(delivery_id, version):

    delivery = validate_delivery(
        delivery_id,
        version,
        "Claimed"
    )

    quantity = int(delivery["quantity"])

    now = datetime.now(
        timezone.utc
    ).isoformat()

    inventory_key = {

        "PK": f"POINT#{delivery['collectionPointId']}",

        "SK": f"STOCK#{delivery['itemType']}"

    }

    delivery_key = {

        "PK": f"DELIVERY#{delivery_id}",

        "SK": "PROFILE"

    }

    operations = [

        # Move reserved inventory to in-transit

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(inventory_key),

                "UpdateExpression": """
                    SET reservedQuantity =
                        reservedQuantity - :qty,

                        inTransitQuantity =
                        inTransitQuantity + :qty,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND reservedQuantity >= :qty
                """,

                "ExpressionAttributeNames": {
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":qty": quantity,
                    ":one": 1,
                    ":now": now
                })

            }
        },

        # Update delivery status

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(delivery_key),

                "UpdateExpression": """
                    SET #status = :newStatus,

                        #version = #version + :one,

                        pickedUpAt = :now,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND #status = :oldStatus
                    AND #version = :expected
                """,

                "ExpressionAttributeNames": {
                    "#status": "status",
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":newStatus": "In Transit",
                    ":oldStatus": "Claimed",
                    ":expected": version,
                    ":one": 1,
                    ":now": now
                })

            }
        }

    ]

    execute_delivery_transaction(operations)

    return get_delivery(delivery_id)


# ==========================================
# CONFIRM DELIVERY
# ==========================================

def confirm_delivery(delivery_id, version):

    delivery = validate_delivery(
        delivery_id,
        version,
        "In Transit"
    )

    quantity = int(delivery["quantity"])

    now = datetime.now(
        timezone.utc
    ).isoformat()

    inventory_key = {

        "PK": f"POINT#{delivery['collectionPointId']}",

        "SK": f"STOCK#{delivery['itemType']}"

    }

    shelter_key = {

        "PK": f"REQUEST#{delivery['shelterRequestId']}",

        "SK": "PROFILE"

    }

    delivery_key = {

        "PK": f"DELIVERY#{delivery_id}",

        "SK": "PROFILE"

    }

    shelter = get_record(
        shelter_key["PK"]
    )

    if not shelter:

        raise LookupError(
            "Shelter request not found."
        )

    requested = int(
        shelter["requestedQuantity"]
    )

    delivered = int(
        shelter["deliveredQuantity"]
    )

    if delivered + quantity > requested:

        raise ConflictError(
            "Shelter demand has decreased. "
            "Delivery requires reassignment."
        )

    operations = [

        # 1. Move in-transit inventory to delivered

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(inventory_key),

                "UpdateExpression": """
                    SET inTransitQuantity =
                        inTransitQuantity - :qty,

                        deliveredQuantity =
                        deliveredQuantity + :qty,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND inTransitQuantity >= :qty
                """,

                "ExpressionAttributeNames": {
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":qty": quantity,
                    ":one": 1,
                    ":now": now
                })

            }
        },

        # 2. Update shelter allocation
        # and received stock

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(shelter_key),

                "UpdateExpression": """
                    SET allocatedQuantity =
                        allocatedQuantity - :qty,

                        deliveredQuantity =
                        deliveredQuantity + :qty,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND allocatedQuantity >= :qty
                    AND #version = :shelterVersion
                    AND itemType = :itemType
                """,

                "ExpressionAttributeNames": {
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({

                    ":qty": quantity,

                    ":one": 1,

                    ":now": now,

                    ":shelterVersion": int(
                        shelter["version"]
                    ),

                    ":itemType": delivery["itemType"]

                })

            }
        },

        # 3. UPDATED FOR PHASE 18
        # Keep volunteer Busy if other
        # active deliveries exist.

        build_volunteer_release_operation(delivery),

        # 4. Mark delivery completed

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(delivery_key),

                "UpdateExpression": """
                    SET #status = :newStatus,

                        #version = #version + :one,

                        deliveredAt = :now,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND #status = :oldStatus
                    AND #version = :expected
                """,

                "ExpressionAttributeNames": {
                    "#status": "status",
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":newStatus": "Delivered",
                    ":oldStatus": "In Transit",
                    ":expected": version,
                    ":one": 1,
                    ":now": now
                })

            }
        }

    ]

    execute_delivery_transaction(operations)

    return get_delivery(delivery_id)


# ==========================================
# CANCEL DELIVERY
# ==========================================

def cancel_delivery(delivery_id, version):

    delivery = validate_delivery(
        delivery_id,
        version,
        "Claimed"
    )

    quantity = int(delivery["quantity"])

    now = datetime.now(
        timezone.utc
    ).isoformat()

    inventory_key = {

        "PK": f"POINT#{delivery['collectionPointId']}",

        "SK": f"STOCK#{delivery['itemType']}"

    }

    shelter_key = {

        "PK": f"REQUEST#{delivery['shelterRequestId']}",

        "SK": "PROFILE"

    }

    delivery_key = {

        "PK": f"DELIVERY#{delivery_id}",

        "SK": "PROFILE"

    }

    operations = [

        # 1. Release reserved inventory

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(inventory_key),

                "UpdateExpression": """
                    SET reservedQuantity =
                        reservedQuantity - :qty,

                        availableQuantity =
                        availableQuantity + :qty,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND reservedQuantity >= :qty
                """,

                "ExpressionAttributeNames": {
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":qty": quantity,
                    ":one": 1,
                    ":now": now
                })

            }
        },

        # 2. Release shelter allocation

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(shelter_key),

                "UpdateExpression": """
                    SET allocatedQuantity =
                        allocatedQuantity - :qty,

                        #version = #version + :one,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND allocatedQuantity >= :qty
                """,

                "ExpressionAttributeNames": {
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":qty": quantity,
                    ":one": 1,
                    ":now": now
                })

            }
        },

        # 3. UPDATED FOR PHASE 18
        # Release volunteer only when no
        # other active deliveries exist.

        build_volunteer_release_operation(delivery),

        # 4. Mark delivery cancelled

        {
            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize(delivery_key),

                "UpdateExpression": """
                    SET #status = :newStatus,

                        #version = #version + :one,

                        cancelledAt = :now,

                        updatedAt = :now
                """,

                "ConditionExpression": """
                    attribute_exists(PK)
                    AND #status = :oldStatus
                    AND #version = :expected
                """,

                "ExpressionAttributeNames": {
                    "#status": "status",
                    "#version": "version"
                },

                "ExpressionAttributeValues": serialize({
                    ":newStatus": "Cancelled",
                    ":oldStatus": "Claimed",
                    ":expected": version,
                    ":one": 1,
                    ":now": now
                })

            }
        }

    ]

    execute_delivery_transaction(operations)

    return get_delivery(delivery_id)
