
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


ItemType = Literal["Blanket", "Jacket"]

Priority = Literal[
    "Critical",
    "High",
    "Medium",
    "Low"
]


class ShelterCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    name: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=5, max_length=300)
    contact: str = Field(min_length=2, max_length=100)

    itemType: ItemType

    requestedQuantity: int = Field(
        gt=0,
        le=100000,
        strict=True
    )

    priority: Priority


class ShelterUpdate(ShelterCreate):

    requestedQuantity: int = Field(
        ge=0,
        le=100000,
        strict=True
    )

    version: int = Field(gt=0, strict=True)


class ShelterResponse(BaseModel):

    id: str
    name: str
    address: str
    contact: str

    itemType: ItemType
    priority: Priority

    requestedQuantity: int
    allocatedQuantity: int
    deliveredQuantity: int
    pendingQuantity: int
    excessQuantity: int

    status: str
    version: int

    createdAt: str
    updatedAt: str
