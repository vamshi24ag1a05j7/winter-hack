from typing import Literal

from fastapi import APIRouter, Query

from app.models.smart_match import SmartMatchResult

from app.services.smart_match import get_smart_matches


router = APIRouter(

    prefix="/api/smart-match",

    tags=["Smart Matching"]

)


@router.get(
    "/recommendations",
    response_model=SmartMatchResult
)
def smart_match_recommendations(

    limit: int = Query(
        default=20,
        ge=1,
        le=100
    ),

    itemType: Literal[
        "Blanket",
        "Jacket"
    ] | None = None,

    priority: Literal[
        "Critical",
        "High",
        "Medium",
        "Low"
    ] | None = None

):

    return get_smart_matches(

        limit=limit,

        item_type=itemType,

        priority=priority

    )