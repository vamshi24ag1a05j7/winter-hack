from uuid import uuid4
from datetime import datetime, timezone

from boto3.dynamodb.conditions import Attr

from app.config import settings
from app.database.dynamodb import table

from app.models.reassignment import ReassignmentCreate

from app.services.shelter import get_shelters

from app.services.delivery import (
    get_deliveries,
    get_record,
    serialize,
    execute_delivery_transaction,
    ConflictError
)
def get_reassignment_alerts():

    shelters = get_shelters()

    deliveries = get_deliveries()

    alerts = []

    for shelter in shelters:

        excess = int(shelter["excessQuantity"])

        if excess <= 0:

            continue

        active_deliveries = [

            delivery

            for delivery in deliveries

            if (

                delivery["shelterRequestId"] == shelter["id"]

                and delivery["status"] in (
                    "Claimed",
                    "In Transit"
                )

            )

        ]

        # Prefer reassigning supplies that have
        # not yet been picked up.

        active_deliveries.sort(
            key=lambda delivery: (
                0 if delivery["status"] == "Claimed" else 1,
                delivery["createdAt"],
                delivery["id"]
            )
        )

        remaining_excess = excess

        affected_deliveries = []

        for delivery in active_deliveries:

            if remaining_excess <= 0:

                break

            quantity = int(delivery["quantity"])

            reassignment_quantity = min(
                quantity,
                remaining_excess
            )

            affected_deliveries.append({

                "deliveryId": delivery["id"],

                "volunteerId": delivery["volunteerId"],

                "volunteerName": delivery["volunteerName"],

                "collectionPointName":
                    delivery["collectionPointName"],

                "itemType": delivery["itemType"],

                "quantity": quantity,

                "status": delivery["status"],

                "suggestedReassignmentQuantity":
                    reassignment_quantity,

                "version": int(delivery["version"])

            })

            remaining_excess -= reassignment_quantity

        alerts.append({

            "shelterRequestId": shelter["id"],

            "shelterName": shelter["name"],

            "itemType": shelter["itemType"],

            "priority": shelter["priority"],

            "requestedQuantity":
                int(shelter["requestedQuantity"]),

            "allocatedQuantity":
                int(shelter["allocatedQuantity"]),

            "deliveredQuantity":
                int(shelter["deliveredQuantity"]),

            "excessQuantity": excess,

            "shelterVersion":
                int(shelter["version"]),

            "affectedDeliveries": affected_deliveries

        })

    return alerts
def get_reassignment_recommendations(
    shelter_id: str
):

    shelters = get_shelters()

    # Find the original shelter

    source = next(
        (
            shelter
            for shelter in shelters
            if shelter["id"] == shelter_id
        ),
        None
    )

    if source is None:

        raise LookupError(
            "Shelter request not found."
        )

    excess = int(source["excessQuantity"])

    remaining_excess = excess

    recommendations = []

    priority_order = {
        "Critical": 0,
        "High": 1,
        "Medium": 2,
        "Low": 3
    }

    # Find shelters that need the same supplies

    candidates = [

        shelter

        for shelter in shelters

        if (

            shelter["id"] != shelter_id

            and shelter["itemType"] == source["itemType"]

            and int(shelter["pendingQuantity"]) > 0

        )

    ]

    # Sort by priority, pending demand and age

    candidates.sort(

        key=lambda shelter: (

            priority_order.get(
                shelter["priority"], 4
            ),

            -int(shelter["pendingQuantity"]),

            shelter["createdAt"],

            shelter["id"]

        )

    )

    # Distribute excess quantity across shelters

    for shelter in candidates:

        if remaining_excess <= 0:

            break

        pending = int(
            shelter["pendingQuantity"]
        )

        recommended_quantity = min(

            pending,

            remaining_excess

        )

        recommendations.append({

            "shelterRequestId":
                shelter["id"],

            "shelterName":
                shelter["name"],

            "address":
                shelter["address"],

            "itemType":
                shelter["itemType"],

            "priority":
                shelter["priority"],

            "pendingQuantity":
                pending,

            "recommendedQuantity":
                recommended_quantity,

            "version":
                int(shelter["version"]),

            "reason": (
                f"{shelter['priority']} priority shelter "
                f"requires {pending} "
                f"{shelter['itemType']}(s)."
            )

        })

        remaining_excess -= recommended_quantity

    return {

        "sourceShelterId":
            source["id"],

        "sourceShelterName":
            source["name"],

        "itemType":
            source["itemType"],

        "excessQuantity":
            excess,

        "totalRecommendedQuantity":
            excess - remaining_excess,

        "remainingExcessQuantity":
            remaining_excess,

        "recommendations":
            recommendations

    }
    from uuid import uuid4
from datetime import datetime, timezone

from app.config import settings

from app.models.reassignment import ReassignmentCreate

from app.services.delivery import (
    get_record,
    serialize,
    execute_delivery_transaction,
    ConflictError
)


def reassign_delivery(data: ReassignmentCreate):

    delivery = get_record(
        f"DELIVERY#{data.deliveryId}"
    )

    if not delivery:
        raise LookupError("Delivery not found.")

    if delivery["status"] not in (
        "Claimed",
        "In Transit"
    ):
        raise ConflictError(
            "Only active deliveries can be reassigned."
        )

    source_id = delivery["shelterRequestId"]

    if source_id == data.targetShelterId:
        raise ValueError(
            "Select a different target shelter."
        )

    source = get_record(
        f"REQUEST#{source_id}"
    )

    target = get_record(
        f"REQUEST#{data.targetShelterId}"
    )

    volunteer = get_record(
        f"VOLUNTEER#{delivery['volunteerId']}"
    )

    if not source or not target or not volunteer:
        raise LookupError(
            "Related delivery resources not found."
        )

    if volunteer["status"] != "Busy":
        raise ConflictError(
            "Volunteer is no longer assigned."
        )

    # Optimistic locking

    if (
        int(delivery["version"])
        != data.deliveryVersion

        or int(source["version"])
        != data.sourceShelterVersion

        or int(target["version"])
        != data.targetShelterVersion
    ):
        raise ConflictError(
            "Data has changed. Refresh and try again."
        )

    if (
        source["itemType"] != delivery["itemType"]

        or target["itemType"] != delivery["itemType"]
    ):
        raise ValueError(
            "Shelter item types must match the delivery."
        )

    quantity = data.quantity

    delivery_quantity = int(
        delivery["quantity"]
    )

    source_excess = max(
        0,
        int(source["allocatedQuantity"])
        + int(source["deliveredQuantity"])
        - int(source["requestedQuantity"])
    )

    target_pending = max(
        0,
        int(target["requestedQuantity"])
        - int(target["allocatedQuantity"])
        - int(target["deliveredQuantity"])
    )

    if quantity > delivery_quantity:
        raise ValueError(
            "Quantity exceeds delivery quantity."
        )

    if quantity > source_excess:
        raise ConflictError(
            "Quantity exceeds current excess supplies."
        )

    if quantity > target_pending:
        raise ConflictError(
            "Target shelter demand is insufficient."
        )

    if quantity > int(source["allocatedQuantity"]):
        raise ConflictError(
            "Source allocation is insufficient."
        )

    remaining = delivery_quantity - quantity

    now = datetime.now(
        timezone.utc
    ).isoformat()

    reassignment_id = str(uuid4())

    is_full = remaining == 0

    reassigned_id = (
        delivery["id"]
        if is_full
        else str(uuid4())
    )

    operations = []

    # 1. Reduce original shelter allocation

    operations.append({

        "Update": {

            "TableName": settings.DYNAMODB_TABLE,

            "Key": serialize({
                "PK": f"REQUEST#{source_id}",
                "SK": "PROFILE"
            }),

            "UpdateExpression": (
                "SET allocatedQuantity = "
                "allocatedQuantity - :qty, "
                "#v = #v + :one, "
                "updatedAt = :now"
            ),

            "ConditionExpression": (
                "attribute_exists(PK) "
                "AND #v = :expected "
                "AND allocatedQuantity >= :qty"
            ),

            "ExpressionAttributeNames": {
                "#v": "version"
            },

            "ExpressionAttributeValues": serialize({
                ":qty": quantity,
                ":one": 1,
                ":now": now,
                ":expected": data.sourceShelterVersion
            })

        }

    })

    # 2. Increase target shelter allocation

    operations.append({

        "Update": {

            "TableName": settings.DYNAMODB_TABLE,

            "Key": serialize({
                "PK": f"REQUEST#{target['id']}",
                "SK": "PROFILE"
            }),

            "UpdateExpression": (
                "SET allocatedQuantity = "
                "allocatedQuantity + :qty, "
                "#v = #v + :one, "
                "updatedAt = :now"
            ),

            "ConditionExpression": (
                "attribute_exists(PK) "
                "AND #v = :expected "
                "AND itemType = :item"
            ),

            "ExpressionAttributeNames": {
                "#v": "version"
            },

            "ExpressionAttributeValues": serialize({
                ":qty": quantity,
                ":one": 1,
                ":now": now,
                ":expected": data.targetShelterVersion,
                ":item": delivery["itemType"]
            })

        }

    })

    # 3. Update volunteer version
    # This coordinates concurrent delivery actions.

    operations.append({

        "Update": {

            "TableName": settings.DYNAMODB_TABLE,

            "Key": serialize({
                "PK": f"VOLUNTEER#{volunteer['id']}",
                "SK": "PROFILE"
            }),

            "UpdateExpression": (
                "SET #v = #v + :one, "
                "updatedAt = :now"
            ),

            "ConditionExpression": (
                "attribute_exists(PK) "
                "AND #v = :expected "
                "AND #s = :busy"
            ),

            "ExpressionAttributeNames": {
                "#v": "version",
                "#s": "status"
            },

            "ExpressionAttributeValues": serialize({
                ":one": 1,
                ":now": now,
                ":expected": int(volunteer["version"]),
                ":busy": "Busy"
            })

        }

    })

    # 4. Full reassignment

    if is_full:

        operations.append({

            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize({
                    "PK": f"DELIVERY#{delivery['id']}",
                    "SK": "PROFILE"
                }),

                "UpdateExpression": (
                    "SET shelterRequestId = :target, "
                    "shelterName = :targetName, "
                    "#v = #v + :one, "
                    "updatedAt = :now"
                ),

                "ConditionExpression": (
                    "attribute_exists(PK) "
                    "AND #v = :expected "
                    "AND #s = :status"
                ),

                "ExpressionAttributeNames": {
                    "#v": "version",
                    "#s": "status"
                },

                "ExpressionAttributeValues": serialize({
                    ":target": target["id"],
                    ":targetName": target["name"],
                    ":one": 1,
                    ":now": now,
                    ":expected": data.deliveryVersion,
                    ":status": delivery["status"]
                })

            }

        })

    # 5. Partial reassignment

    else:

        operations.append({

            "Update": {

                "TableName": settings.DYNAMODB_TABLE,

                "Key": serialize({
                    "PK": f"DELIVERY#{delivery['id']}",
                    "SK": "PROFILE"
                }),

                "UpdateExpression": (
                    "SET quantity = :remaining, "
                    "#v = #v + :one, "
                    "updatedAt = :now"
                ),

                "ConditionExpression": (
                    "attribute_exists(PK) "
                    "AND #v = :expected "
                    "AND #s = :status"
                ),

                "ExpressionAttributeNames": {
                    "#v": "version",
                    "#s": "status"
                },

                "ExpressionAttributeValues": serialize({
                    ":remaining": remaining,
                    ":one": 1,
                    ":now": now,
                    ":expected": data.deliveryVersion,
                    ":status": delivery["status"]
                })

            }

        })

        new_delivery = {

            **delivery,

            "PK": f"DELIVERY#{reassigned_id}",

            "id": reassigned_id,

            "shelterRequestId": target["id"],

            "shelterName": target["name"],

            "quantity": quantity,

            "parentDeliveryId": delivery["id"],

            "version": 1,

            "createdAt": now,

            "updatedAt": now

        }

        operations.append({

            "Put": {

                "TableName": settings.DYNAMODB_TABLE,

                "Item": serialize(new_delivery),

                "ConditionExpression":
                    "attribute_not_exists(PK)"

            }

        })

    # 6. Save reassignment history

    history = {

        "PK": f"REASSIGNMENT#{reassignment_id}",

        "SK": "PROFILE",

        "entityType": "REASSIGNMENT",

        "id": reassignment_id,

        "originalDeliveryId": delivery["id"],

        "reassignedDeliveryId": reassigned_id,

        "sourceShelterId": source_id,

        "sourceShelterName": source["name"],

        "targetShelterId": target["id"],

        "targetShelterName": target["name"],

        "volunteerId": volunteer["id"],

        "itemType": delivery["itemType"],

        "quantity": quantity,

        "remainingQuantity": remaining,

        "reassignmentType": (
            "Full" if is_full else "Partial"
        ),

        "createdAt": now

    }

    operations.append({

        "Put": {

            "TableName": settings.DYNAMODB_TABLE,

            "Item": serialize(history),

            "ConditionExpression":
                "attribute_not_exists(PK)"

        }

    })

    # Execute all operations atomically

    execute_delivery_transaction(operations)

    return {

        "reassignmentId": reassignment_id,

        "originalDeliveryId": delivery["id"],

        "reassignedDeliveryId": reassigned_id,

        "sourceShelterId": source_id,

        "targetShelterId": target["id"],

        "quantity": quantity,

        "remainingQuantity": remaining,

        "reassignmentType": (
            "Full" if is_full else "Partial"
        ),

        "createdAt": now,

        "message": "Supplies reassigned successfully."

    }
    from boto3.dynamodb.conditions import Attr

from app.database.dynamodb import table


def get_reassignment_history():

    options = {
        "FilterExpression": Attr("entityType").eq(
            "REASSIGNMENT"
        )
    }

    history = []

    while True:

        response = table.scan(**options)

        history.extend(
            response.get("Items", [])
        )

        last_key = response.get("LastEvaluatedKey")

        if not last_key:
            break

        options["ExclusiveStartKey"] = last_key

    return sorted(
        history,
        key=lambda item: item.get("createdAt", ""),
        reverse=True
    )   