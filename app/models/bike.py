from datetime import datetime

from pydantic import BaseModel


class BikeSummary(BaseModel):
    id: str
    name: str
    brand: str
    price: float
    image_url: str | None = None
    top_speed_mph: int | None = None
    weight_lbs: int | None = None
    engine_cc: int | None = None
    owner_id: str | None = None
    showroom_name: str | None = None
    showroom_address: str | None = None
    showroom_phone: str | None = None
    showroom_latitude: float | None = None
    showroom_longitude: float | None = None
    showroom_province: str | None = None
    is_available: bool = True
    is_rentable: bool = False
    rent_per_day: float | None = None
    rent_per_hour: float | None = None
    security_deposit: float | None = None
    is_rented_out: bool = False
    rental_status: str | None = None
    rental_return_at: datetime | None = None


class BikeDetail(BikeSummary):
    horsepower: int | None = None
    year: int | None = None


class BikeCreate(BaseModel):
    """Payload for creating a new bike (image handled separately on upload)."""

    name: str
    brand: str
    price: float
    image_url: str | None = None
    top_speed_mph: int | None = None
    weight_lbs: int | None = None
    engine_cc: int | None = None
    horsepower: int | None = None
    year: int | None = None
    is_available: bool = True
    is_rentable: bool = False
    rent_per_day: float | None = None
    rent_per_hour: float | None = None
    security_deposit: float | None = None


class BikeUpdate(BaseModel):
    """Partial update payload — every field is optional."""

    name: str | None = None
    brand: str | None = None
    price: float | None = None
    image_url: str | None = None
    top_speed_mph: int | None = None
    weight_lbs: int | None = None
    engine_cc: int | None = None
    horsepower: int | None = None
    year: int | None = None
    is_available: bool | None = None
    is_rentable: bool | None = None
    rent_per_day: float | None = None
    rent_per_hour: float | None = None
    security_deposit: float | None = None
