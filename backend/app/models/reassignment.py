
from typing import Literal
from pydantic import BaseModel, Field


ItemType = Literal["Blanket", "Jacket"]

DeliveryStatus = Literal["Claimed", "In Transit"]

Priority = Literal["Critical", "High", "Medium", "Low"]


class AffectedDelivery(BaseModel):

    deliveryId: str

    volunteerId: str

    volunteerName: str

    collectionPointName: str

    itemType: ItemType

    quantity: int

    status: DeliveryStatus

    suggestedReassignmentQuantity: int

    version: int


class ReassignmentAlert(BaseModel):

    shelterRequestId: str

    shelterName: str

    itemType: ItemType

    priority: Priority

    requestedQuantity: int

    allocatedQuantity: int

    deliveredQuantity: int

    excessQuantity: int

    shelterVersion: int

    affectedDeliveries: list[AffectedDelivery]
class ShelterRecommendation(BaseModel):

    shelterRequestId: str

    shelterName: str

    address: str

    itemType: ItemType

    priority: Priority

    pendingQuantity: int

    recommendedQuantity: int

    version: int

    reason: str


class ReassignmentRecommendations(BaseModel):

    sourceShelterId: str

    sourceShelterName: str

    itemType: ItemType

    excessQuantity: int

    totalRecommendedQuantity: int

    remainingExcessQuantity: int

    recommendations: list[ShelterRecommendation]
    from pydantic import Field


class ReassignmentCreate(BaseModel):

    deliveryId: str = Field(min_length=1)

    targetShelterId: str = Field(min_length=1)

    quantity: int = Field(
        gt=0,
        le=100000,
        strict=True
    )

    deliveryVersion: int = Field(
        gt=0,
        strict=True
    )

    sourceShelterVersion: int = Field(
        gt=0,
        strict=True
    )

    targetShelterVersion: int = Field(
        gt=0,
        strict=True
    )


class ReassignmentResult(BaseModel):

    reassignmentId: str

    originalDeliveryId: str

    reassignedDeliveryId: str

    sourceShelterId: str

    targetShelterId: str

    quantity: int

    remainingQuantity: int

    reassignmentType: Literal["Full", "Partial"]

    createdAt: str

    message: str