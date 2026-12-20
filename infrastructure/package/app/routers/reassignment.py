from fastapi import APIRouter, HTTPException

from app.models.reassignment import (
    ReassignmentAlert,
    ReassignmentRecommendations,
    ReassignmentCreate,
    ReassignmentResult
)

from app.services.reassignment import (
    get_reassignment_alerts,
    get_reassignment_recommendations,
    reassign_delivery,
    get_reassignment_history
)

from app.services.delivery import ConflictError


router = APIRouter(

    prefix="/api/reassignments",

    tags=["Reassignments"]

)


@router.get(
    "/alerts",
    response_model=list[ReassignmentAlert]
)
def reassignment_alerts():

    return get_reassignment_alerts()


@router.get(
    "/recommendations/{shelter_id}",
    response_model=ReassignmentRecommendations
)
def reassignment_recommendations(
    shelter_id: str
):

    try:

        return get_reassignment_recommendations(
            shelter_id
        )

    except LookupError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error


@router.post(
    "",
    response_model=ReassignmentResult,
    status_code=201
)
def create_reassignment(
    data: ReassignmentCreate
):

    try:

        return reassign_delivery(data)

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


@router.get("/history")
def reassignment_history():

    return get_reassignment_history()