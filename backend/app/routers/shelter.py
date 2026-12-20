
from fastapi import APIRouter, HTTPException

from app.models.shelter import (
    ShelterCreate,
    ShelterUpdate,
    ShelterResponse
)

from app.services.shelter import (
    create_shelter,
    get_shelter,
    get_shelters,
    update_shelter,
    ConflictError
)


router = APIRouter(
    prefix="/api/shelters",
    tags=["Shelter Requests"]
)


@router.post(
    "",
    response_model=ShelterResponse,
    status_code=201
)
def create_request(data: ShelterCreate):

    return create_shelter(data)


@router.get(
    "",
    response_model=list[ShelterResponse]
)
def list_requests():

    return get_shelters()


@router.get(
    "/active",
    response_model=list[ShelterResponse]
)
def active_requests():

    return [
        item for item in get_shelters()
        if (
            item["deliveredQuantity"]
            < item["requestedQuantity"]
            or item["excessQuantity"] > 0
        )
    ]


@router.get(
    "/{shelter_id}",
    response_model=ShelterResponse
)
def get_request(shelter_id: str):

    item = get_shelter(shelter_id)

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Shelter request not found"
        )

    return item


@router.put(
    "/{shelter_id}",
    response_model=ShelterResponse,
    responses={
        400: {"description": "Invalid request"},
        404: {"description": "Shelter request not found"},
        409: {"description": "Version conflict"}
    }
)
def update_request(
    shelter_id: str,
    data: ShelterUpdate
):

    try:

        return update_shelter(
            shelter_id,
            data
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

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error
