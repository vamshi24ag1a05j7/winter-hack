
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


VehicleType = Literal[
    "Walking",
    "Bicycle",
    "Bike",
    "Car",
    "Van"
]

VolunteerStatus = Literal[
    "Available",
    "Busy",
    "Inactive"
]

EditableStatus = Literal[
    "Available",
    "Inactive"
]


class VolunteerCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    name: str = Field(
        min_length=2,
        max_length=100
    )

    phone: str = Field(
        min_length=10,
        max_length=16,
        pattern=r"^\+?[0-9]{10,15}$"
    )

    location: str = Field(
        min_length=3,
        max_length=300
    )

    vehicleType: VehicleType

    capacity: int = Field(
        gt=0,
        le=10000,
        strict=True
    )

    status: EditableStatus = "Available"


class VolunteerUpdate(VolunteerCreate):

    version: int = Field(
        gt=0,
        strict=True
    )


class VolunteerResponse(BaseModel):

    id: str

    name: str

    phone: str

    location: str

    vehicleType: VehicleType

    capacity: int

    status: VolunteerStatus

    version: int

    createdAt: str

    updatedAt: str
