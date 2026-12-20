
from fastapi import APIRouter, HTTPException

from app.models.delivery import (
    DeliveryClaim,
    DeliveryResponse,
    DeliveryAction
)

from app.services.delivery import (
    claim_delivery,
    get_deliveries,
    get_delivery,
    confirm_pickup,
    confirm_delivery,
    cancel_delivery,
    ConflictError
)


router = APIRouter(
    prefix="/api/deliveries",
    tags=["Deliveries"]
)


# Claim delivery

@router.post(
    "/claim",
    response_model=DeliveryResponse,
    status_code=201
)
def claim(data: DeliveryClaim):

    try:

        return claim_delivery(data)

    except LookupError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ConflictError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error


# Get all deliveries

@router.get(
    "",
    response_model=list[DeliveryResponse]
)
def list_deliveries():

    return get_deliveries()


# Get active deliveries

@router.get(
    "/active",
    response_model=list[DeliveryResponse]
)
def active_deliveries():

    return [

        delivery

        for delivery in get_deliveries()

        if delivery["status"] in (
            "Claimed",
            "In Transit"
        )

    ]


# Get delivery details

@router.get(
    "/{delivery_id}",
    response_model=DeliveryResponse
)
def delivery_details(delivery_id: str):

    delivery = get_delivery(delivery_id)

    if not delivery:

        raise HTTPException(
            status_code=404,
            detail="Delivery not found."
        )

    return delivery


# Confirm pickup

@router.post(
    "/{delivery_id}/pickup",
    response_model=DeliveryResponse
)
def pickup(
    delivery_id: str,
    data: DeliveryAction
):

    try:

        return confirm_pickup(
            delivery_id,
            data.version
        )

    except LookupError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ConflictError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error


# Confirm delivery

@router.post(
    "/{delivery_id}/complete",
    response_model=DeliveryResponse
)
def complete(
    delivery_id: str,
    data: DeliveryAction
):

    try:

        return confirm_delivery(
            delivery_id,
            data.version
        )

    except LookupError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ConflictError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error


# Cancel delivery claim

@router.post(
    "/{delivery_id}/cancel",
    response_model=DeliveryResponse
)
def cancel(
    delivery_id: str,
    data: DeliveryAction
):

    try:

        return cancel_delivery(
            delivery_id,
            data.version
        )

    except LookupError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except ConflictError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        ) from error
