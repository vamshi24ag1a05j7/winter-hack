
from typing import Literal
from pydantic import BaseModel, Field


ItemType = Literal["Blanket", "Jacket"]

DeliveryStatus = Literal[
    "Claimed",
    "In Transit",
    "Delivered",
    "Cancelled"
]


class DeliveryClaim(BaseModel):

    volunteerId: str = Field(min_length=1)

    collectionPointId: str = Field(min_length=1)

    shelterRequestId: str = Field(min_length=1)

    itemType: ItemType

    quantity: int = Field(
        gt=0,
        le=100000,
        strict=True
    )


class DeliveryAction(BaseModel):

    version: int = Field(
        gt=0,
        strict=True
    )


class DeliveryResponse(BaseModel):

    id: str

    volunteerId: str

    volunteerName: str

    collectionPointId: str

    collectionPointName: str

    shelterRequestId: str

    shelterName: str

    itemType: ItemType

    quantity: int

    status: DeliveryStatus

    version: int

    createdAt: str

    updatedAt: str

    pickedUpAt: str | None = None

    deliveredAt: str | None = None

    cancelledAt: str | None = None
    parentDeliveryId: str | None = None
