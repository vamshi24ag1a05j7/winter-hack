
from fastapi import APIRouter, HTTPException

from app.models.volunteer import (
    VolunteerCreate,
    VolunteerUpdate,
    VolunteerResponse
)

from app.services.volunteer import (
    create_volunteer,
    get_volunteers,
    get_volunteer,
    get_available_volunteers,
    update_volunteer,
    ConflictError
)


router = APIRouter(

    prefix="/api/volunteers",

    tags=["Volunteers"]
)


# Register volunteer

@router.post(
    "",
    response_model=VolunteerResponse,
    status_code=201
)
def create(data: VolunteerCreate):

    return create_volunteer(data)


# Get all volunteers

@router.get(
    "",
    response_model=list[VolunteerResponse]
)
def list_volunteers():

    return get_volunteers()


# Get available volunteers

@router.get(
    "/available",
    response_model=list[VolunteerResponse]
)
def available_volunteers():

    return get_available_volunteers()


# Get volunteer by ID

@router.get(
    "/{volunteer_id}",
    response_model=VolunteerResponse
)
def get_by_id(volunteer_id: str):

    volunteer = get_volunteer(volunteer_id)

    if not volunteer:

        raise HTTPException(
            status_code=404,
            detail="Volunteer not found."
        )

    return volunteer


# Update volunteer

@router.put(
    "/{volunteer_id}",
    response_model=VolunteerResponse,
    responses={
        404: {
            "description": "Volunteer not found"
        },
        409: {
            "description": "Volunteer conflict"
        }
    }
)
def update(
    volunteer_id: str,
    data: VolunteerUpdate
):

    try:

        return update_volunteer(
            volunteer_id,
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
