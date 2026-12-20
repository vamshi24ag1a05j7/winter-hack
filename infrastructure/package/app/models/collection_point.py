
from pydantic import BaseModel, Field, ConfigDict


class CollectionPointCreate(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=5, max_length=300)
    contact: str = Field(min_length=2, max_length=100)


class CollectionPointResponse(CollectionPointCreate):

    id: str
    createdAt: str
    updatedAt: str
