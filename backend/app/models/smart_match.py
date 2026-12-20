from typing import Literal
from pydantic import BaseModel


ItemType = Literal["Blanket", "Jacket"]

Priority = Literal[
    "Critical",
    "High",
    "Medium",
    "Low"
]


class MatchScore(BaseModel):

    priorityScore: float

    fulfillmentScore: float

    capacityScore: float

    stockScore: float

    totalScore: float


class SmartMatchResponse(BaseModel):

    id: str

    shelterRequestId: str

    shelterName: str

    shelterAddress: str

    priority: Priority

    pendingQuantity: int

    collectionPointId: str

    collectionPointName: str

    collectionPointAddress: str

    availableQuantity: int

    volunteerId: str

    volunteerName: str

    volunteerLocation: str

    vehicleType: str

    volunteerCapacity: int

    itemType: ItemType

    recommendedQuantity: int

    score: MatchScore

    reasons: list[str]


class SmartMatchResult(BaseModel):

    totalMatches: int

    returnedMatches: int

    generatedAt: str

    matches: list[SmartMatchResponse]