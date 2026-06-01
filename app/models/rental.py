from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class RentalBookingStatus(str, Enum):
    PENDING_PICKUP = "PENDING_PICKUP"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class RentalQuoteRequest(BaseModel):
    bike_id: str
    pickup_at: datetime
    return_at: datetime


class RentalQuoteBreakdown(BaseModel):
    bike_id: str
    bike_name: str
    brand: str
    showroom_name: str | None
    owner_id: str | None
    pickup_at: datetime
    return_at: datetime
    duration_hours: float
    duration_label: str
    rate_label: str
    rental_fee: float
    deposit_amount: float
    total_amount: float
    currency: str = "LKR"


class RentalBookRequest(BaseModel):
    bike_id: str
    pickup_at: datetime
    return_at: datetime
    customer_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=6, max_length=32)
    license_no: str = Field(min_length=3, max_length=64)
    license_image_url: str | None = None


class RentalInvoiceLine(BaseModel):
    label: str
    amount: float


class RentalInvoice(BaseModel):
    booking_id: str
    issued_at: datetime
    customer_name: str
    phone: str
    license_no: str
    bike_name: str
    brand: str
    showroom_name: str | None
    showroom_address: str | None
    pickup_at: datetime
    return_at: datetime
    duration_label: str
    lines: list[RentalInvoiceLine]
    rental_fee: float
    deposit_amount: float
    total_amount: float
    currency: str
    status: RentalBookingStatus
    note: str = "Security deposit is refundable on return subject to showroom terms."


class RentalBookingResponse(BaseModel):
    booking_id: str
    status: RentalBookingStatus
    invoice: RentalInvoice
    qr_payload: dict
    qr_code_base64: str | None = None


class RentalBookingDetail(BaseModel):
    booking_id: str
    user_id: str
    bike_id: str
    owner_id: str
    customer_name: str
    phone: str
    license_no: str
    license_image_url: str | None
    pickup_at: datetime
    return_at: datetime
    duration_hours: float
    duration_label: str
    rate_label: str
    rental_fee: float
    deposit_amount: float
    total_amount: float
    currency: str
    status: RentalBookingStatus
    qr_payload: dict
    bike_name: str | None = None
    brand: str | None = None
    showroom_name: str | None = None
    invoice: RentalInvoice | None = None
