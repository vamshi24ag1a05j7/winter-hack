
from typing import Literal

from pydantic import BaseModel, Field


ItemType = Literal["Blanket", "Jacket"]


class DonationCreate(BaseModel):

    collectionPointId: str = Field(min_length=1)

    itemType: ItemType

    quantity: int = Field(
        gt=0,
        le=100000,
        strict=True
    )


class InventoryResponse(BaseModel):

    id: str
    collectionPointId: str
    itemType: ItemType

    totalQuantity: int
    availableQuantity: int
    reservedQuantity: int
    inTransitQuantity: int
    deliveredQuantity: int

    version: int
    updatedAt: str


class InventorySummary(BaseModel):

    totalBlankets: int
    totalJackets: int

    totalQuantity: int
    totalAvailable: int
    totalReserved: int
    totalInTransit: int
    totalDelivered: int
