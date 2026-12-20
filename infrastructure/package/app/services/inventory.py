
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr, Key

from app.database.dynamodb import table
from app.models.inventory import DonationCreate

from app.services.collection_point import (
    get_collection_point
)


def add_donation(data: DonationCreate):

    point = get_collection_point(
        data.collectionPointId
    )

    if not point:
        raise ValueError(
            "Collection point not found"
        )

    now = datetime.now(timezone.utc).isoformat()

    inventory_id = (
        f"{data.collectionPointId}#{data.itemType}"
    )

    response = table.update_item(

        Key={
            "PK": f"POINT#{data.collectionPointId}",
            "SK": f"STOCK#{data.itemType}"
        },

        UpdateExpression="""
            SET
                #id = if_not_exists(#id, :id),
                entityType = :entity,
                collectionPointId = :point,
                itemType = :type,
                totalQuantity =
                    if_not_exists(totalQuantity, :zero) + :qty,
                availableQuantity =
                    if_not_exists(availableQuantity, :zero) + :qty,
                reservedQuantity =
                    if_not_exists(reservedQuantity, :zero),
                inTransitQuantity =
                    if_not_exists(inTransitQuantity, :zero),
                deliveredQuantity =
                    if_not_exists(deliveredQuantity, :zero),
                #version =
                    if_not_exists(#version, :zero) + :one,
                updatedAt = :now
        """,

        ExpressionAttributeNames={
            "#id": "id",
            "#version": "version"
        },

        ExpressionAttributeValues={
            ":id": inventory_id,
            ":entity": "INVENTORY",
            ":point": data.collectionPointId,
            ":type": data.itemType,
            ":qty": data.quantity,
            ":zero": 0,
            ":one": 1,
            ":now": now
        },

        ReturnValues="ALL_NEW"
    )

    return response["Attributes"]


def get_inventory():

    items = []

    options = {
        "FilterExpression": Attr(
            "entityType"
        ).eq("INVENTORY")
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

    return items


def get_inventory_by_point(point_id: str):

    items = []

    options = {
        "KeyConditionExpression": (
            Key("PK").eq(f"POINT#{point_id}")
            & Key("SK").begins_with("STOCK#")
        )
    }

    while True:

        response = table.query(**options)

        items.extend(
            response.get("Items", [])
        )

        if "LastEvaluatedKey" not in response:
            break

        options["ExclusiveStartKey"] = (
            response["LastEvaluatedKey"]
        )

    return items


def get_inventory_summary():

    items = get_inventory()

    return {

        "totalBlankets": sum(
            item["availableQuantity"]
            for item in items
            if item["itemType"] == "Blanket"
        ),

        "totalJackets": sum(
            item["availableQuantity"]
            for item in items
            if item["itemType"] == "Jacket"
        ),

        "totalQuantity": sum(
            item["totalQuantity"]
            for item in items
        ),

        "totalAvailable": sum(
            item["availableQuantity"]
            for item in items
        ),

        "totalReserved": sum(
            item["reservedQuantity"]
            for item in items
        ),

        "totalInTransit": sum(
            item["inTransitQuantity"]
            for item in items
        ),

        "totalDelivered": sum(
            item["deliveredQuantity"]
            for item in items
        )
    }
