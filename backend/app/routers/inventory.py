
from fastapi import APIRouter, HTTPException

from app.models.inventory import (
    DonationCreate,
    InventoryResponse,
    InventorySummary
)

from app.services.inventory import (
    add_donation,
    get_inventory,
    get_inventory_by_point,
    get_inventory_summary
)

from app.services.collection_point import (
    get_collection_point
)


router = APIRouter(
    prefix="/api/inventory",
    tags=["Inventory"]
)


@router.post(
    "/donations",
    response_model=InventoryResponse,
    status_code=201
)
def register_donation(data: DonationCreate):

    try:
        return add_donation(data)

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error


@router.get(
    "",
    response_model=list[InventoryResponse]
)
def list_inventory():

    return get_inventory()


@router.get(
    "/summary",
    response_model=InventorySummary
)
def inventory_summary():

    return get_inventory_summary()


@router.get(
    "/{point_id}",
    response_model=list[InventoryResponse]
)
def inventory_by_point(point_id: str):

    if not get_collection_point(point_id):

        raise HTTPException(
            status_code=404,
            detail="Collection point not found"
        )

    return get_inventory_by_point(point_id)
