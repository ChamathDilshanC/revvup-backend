from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.core.sri_lanka_id import normalize_license, normalize_nic, validate_rental_identity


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
    nic_no: str = Field(min_length=10, max_length=14)
    date_of_birth: date
    license_no: str = Field(min_length=5, max_length=16)
    license_image_url: str | None = None

    @model_validator(mode="after")
    def validate_sri_lankan_identity(self) -> "RentalBookRequest":
        ok, msg = validate_rental_identity(
            self.nic_no,
            self.license_no,
            self.date_of_birth,
        )
        if not ok:
            raise ValueError(msg)
        self.nic_no = normalize_nic(self.nic_no)
        self.license_no = normalize_license(self.license_no)
        return self


class RentalInvoiceLine(BaseModel):
    label: str
    amount: float


class RentalInvoice(BaseModel):
    booking_id: str
    issued_at: datetime
    customer_name: str
    phone: str
    nic_no: str | None = None
    date_of_birth: date | None = None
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


class RentalBookingListItem(BaseModel):
    booking_id: str
    bike_id: str
    bike_name: str | None = None
    brand: str | None = None
    customer_name: str
    phone: str
    pickup_at: datetime
    return_at: datetime
    status: RentalBookingStatus
    total_amount: float
    currency: str
    rent_started_at: datetime | None = None
    elapsed_seconds: int = 0
    is_live: bool = False


class RentalBookingDetail(BaseModel):
    booking_id: str
    user_id: str
    bike_id: str
    owner_id: str
    customer_name: str
    phone: str
    nic_no: str | None = None
    date_of_birth: date | None = None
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
    rent_started_at: datetime | None = None
    rent_ended_at: datetime | None = None
    elapsed_seconds: int = 0
    is_live: bool = False
    overtime_seconds: int = 0
    remaining_seconds: int | None = None
    created_at: datetime | None = None
    qr_code_base64: str | None = None
