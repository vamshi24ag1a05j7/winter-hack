
from fastapi import APIRouter, HTTPException

from app.models.collection_point import (
    CollectionPointCreate,
    CollectionPointResponse
)

from app.services.collection_point import (
    create_collection_point,
    get_collection_points,
    get_collection_point
)


router = APIRouter(
    prefix="/api/collection-points",
    tags=["Collection Points"]
)


@router.post(
    "",
    response_model=CollectionPointResponse,
    status_code=201
)
def create_point(data: CollectionPointCreate):

    return create_collection_point(data)


@router.get(
    "",
    response_model=list[CollectionPointResponse]
)
def list_points():

    return get_collection_points()


@router.get(
    "/{point_id}",
    response_model=CollectionPointResponse
)
def get_point(point_id: str):

    point = get_collection_point(point_id)

    if not point:
        raise HTTPException(
            status_code=404,
            detail="Collection point not found"
        )

    return point
