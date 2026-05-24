"""Property Pydantic schemas."""

import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class PropertyCreate(BaseModel):
    name: str = Field(..., max_length=200)
    brand: str | None = None
    chain_group: str | None = None
    city: str = Field(..., max_length=100)
    state: str = Field(..., max_length=100)
    country: str = "India"
    latitude: float | None = None
    longitude: float | None = None
    tier: str | None = None
    total_rooms: int = Field(..., ge=1)
    room_categories: dict | None = None
    avg_room_rate: float | None = None
    star_rating: int | None = Field(None, ge=1, le=7)
    timezone: str = "Asia/Kolkata"


class PropertyUpdate(BaseModel):
    name: str | None = None
    brand: str | None = None
    chain_group: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    tier: str | None = None
    total_rooms: int | None = None
    room_categories: dict | None = None
    avg_room_rate: float | None = None
    star_rating: int | None = None
    is_active: bool | None = None


class PropertyRead(BaseModel):
    id: uuid.UUID
    name: str
    brand: str | None
    chain_group: str | None
    city: str
    state: str
    country: str
    latitude: float | None
    longitude: float | None
    tier: str | None
    total_rooms: int
    room_categories: dict | None
    avg_room_rate: float | None
    star_rating: int | None
    timezone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
