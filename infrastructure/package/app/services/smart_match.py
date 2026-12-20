
from datetime import datetime, timezone

from app.services.inventory import get_inventory

from app.services.collection_point import (
    get_collection_points
)

from app.services.shelter import get_shelters

from app.services.volunteer import get_volunteers


PRIORITY_SCORES = {
    "Critical": 40,
    "High": 30,
    "Medium": 20,
    "Low": 10
}


def calculate_match_score(
    priority,
    quantity,
    pending,
    capacity,
    available
):

    priority_score = PRIORITY_SCORES.get(
        priority,
        0
    )

    fulfillment_score = (
        quantity / pending
    ) * 30

    capacity_score = (
        quantity / capacity
    ) * 20

    stock_score = min(
        available / pending,
        1
    ) * 10

    total_score = (
        priority_score
        + fulfillment_score
        + capacity_score
        + stock_score
    )

    return {

        "priorityScore": round(
            priority_score, 2
        ),

        "fulfillmentScore": round(
            fulfillment_score, 2
        ),

        "capacityScore": round(
            capacity_score, 2
        ),

        "stockScore": round(
            stock_score, 2
        ),

        "totalScore": round(
            total_score, 2
        )

    }


def get_smart_matches(
    limit=20,
    item_type=None,
    priority=None
):

    # Load current application data

    inventory = get_inventory()

    shelters = get_shelters()

    volunteers = get_volunteers()

    collection_points = get_collection_points()

    point_map = {

        point["id"]: point

        for point in collection_points

    }

    # Select shelters with pending demand

    active_shelters = [

        shelter

        for shelter in shelters

        if int(shelter["pendingQuantity"]) > 0

        and (
            item_type is None
            or shelter["itemType"] == item_type
        )

        and (
            priority is None
            or shelter["priority"] == priority
        )

    ]

    # Select available inventory

    available_inventory = [

        stock

        for stock in inventory

        if int(stock["availableQuantity"]) > 0

    ]

    # Select available volunteers

    available_volunteers = [

        volunteer

        for volunteer in volunteers

        if volunteer["status"] == "Available"

        and int(volunteer["capacity"]) > 0

    ]

    matches = []

    for shelter in active_shelters:

        pending = int(
            shelter["pendingQuantity"]
        )

        for stock in available_inventory:

            # Match supply type

            if stock["itemType"] != shelter["itemType"]:
                continue

            point = point_map.get(
                stock["collectionPointId"]
            )

            if not point:
                continue

            available = int(
                stock["availableQuantity"]
            )

            for volunteer in available_volunteers:

                capacity = int(
                    volunteer["capacity"]
                )

                quantity = min(
                    pending,
                    available,
                    capacity
                )

                if quantity <= 0:
                    continue

                score = calculate_match_score(
                    shelter["priority"],
                    quantity,
                    pending,
                    capacity,
                    available
                )

                fulfillment_percentage = round(
                    quantity / pending * 100
                )

                capacity_percentage = round(
                    quantity / capacity * 100
                )

                reasons = [

                    f"{shelter['priority']} priority "
                    "shelter request.",

                    f"{point['name']} has "
                    f"{available} matching items available.",

                    f"{volunteer['name']} is available "
                    f"with a capacity of {capacity} items.",

                    f"Can fulfill {fulfillment_percentage}% "
                    "of pending shelter demand.",

                    f"Uses {capacity_percentage}% "
                    "of volunteer carrying capacity."

                ]

                if quantity == pending:

                    reasons.append(
                        "Can completely fulfill "
                        "the remaining shelter demand."
                    )

                match = {

                    "id": (
                        f"{shelter['id']}#"
                        f"{point['id']}#"
                        f"{volunteer['id']}"
                    ),

                    "shelterRequestId": shelter["id"],

                    "shelterName": shelter["name"],

                    "shelterAddress": shelter["address"],

                    "priority": shelter["priority"],

                    "pendingQuantity": pending,

                    "collectionPointId": point["id"],

                    "collectionPointName": point["name"],

                    "collectionPointAddress": point["address"],

                    "availableQuantity": available,

                    "volunteerId": volunteer["id"],

                    "volunteerName": volunteer["name"],

                    "volunteerLocation": volunteer["location"],

                    "vehicleType": volunteer["vehicleType"],

                    "volunteerCapacity": capacity,

                    "itemType": shelter["itemType"],

                    "recommendedQuantity": quantity,

                    "score": score,

                    "reasons": reasons

                }

                matches.append(match)

    # Rank highest scoring combinations first

    matches.sort(

        key=lambda match: (

            -match["score"]["totalScore"],

            -PRIORITY_SCORES.get(
                match["priority"], 0
            ),

            -match["recommendedQuantity"],

            match["id"]

        )

    )

    selected_matches = matches[:limit]

    return {

        "totalMatches": len(matches),

        "returnedMatches": len(selected_matches),

        "generatedAt": datetime.now(
            timezone.utc
        ).isoformat(),

        "matches": selected_matches

    }
