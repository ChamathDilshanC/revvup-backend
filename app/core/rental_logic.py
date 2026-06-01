"""Rental quotation, invoice, and QR payload helpers."""

from __future__ import annotations

import base64
import io
import json
import math
import uuid
from datetime import date, datetime, timezone

from fastapi import HTTPException

from app.models.rental import RentalBookingStatus, RentalInvoice, RentalInvoiceLine, RentalQuoteBreakdown

DEFAULT_RENT_PER_DAY_LKR = 15_000.0
DEFAULT_RENT_PER_HOUR_LKR = 1_500.0
DEFAULT_SECURITY_DEPOSIT_LKR = 5_000.0
HOURLY_THRESHOLD_HOURS = 24.0
ACTIVE_RENTAL_STATUSES = ("PENDING_PICKUP", "ACTIVE")
_RENTAL_STATUS_PRIORITY = {"ACTIVE": 0, "PENDING_PICKUP": 1}


def _parse_dt(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _ensure_bike_uuid(bike_id: str) -> None:
    try:
        uuid.UUID(bike_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Bike not found")


def _bike_rental_rates(bike_row: dict) -> tuple[float, float, float]:
    rent_day = bike_row.get("rent_per_day")
    rent_hour = bike_row.get("rent_per_hour")
    deposit = bike_row.get("security_deposit")

    per_day = float(rent_day) if rent_day is not None else DEFAULT_RENT_PER_DAY_LKR
    per_hour = float(rent_hour) if rent_hour is not None else max(per_day / 24.0, DEFAULT_RENT_PER_HOUR_LKR)
    dep = float(deposit) if deposit is not None else DEFAULT_SECURITY_DEPOSIT_LKR
    return per_day, per_hour, dep


def calculate_quote(
    bike_row: dict,
    *,
    showroom_name: str | None,
    pickup_at: datetime,
    return_at: datetime,
) -> RentalQuoteBreakdown:
    pickup = _parse_dt(pickup_at)
    ret = _parse_dt(return_at)
    if ret <= pickup:
        raise HTTPException(status_code=400, detail="Return date must be after pick-up date")

    if not bike_row.get("is_rentable"):
        raise HTTPException(status_code=400, detail="This bike is not available for rent")

    if bike_row.get("is_available") is False:
        raise HTTPException(status_code=400, detail="This bike is not available for rent right now")

    if bike_row.get("is_rented_out"):
        status = bike_row.get("rental_status") or "ACTIVE"
        if status == RentalBookingStatus.PENDING_PICKUP.value:
            raise HTTPException(
                status_code=400,
                detail="This bike is reserved — pickup is pending at the showroom",
            )
        raise HTTPException(
            status_code=400,
            detail="This bike is currently rented out until the active rental ends",
        )

    per_day, per_hour, deposit = _bike_rental_rates(bike_row)
    duration_hours = (ret - pickup).total_seconds() / 3600.0

    if duration_hours <= HOURLY_THRESHOLD_HOURS:
        units = max(1, math.ceil(duration_hours))
        rental_fee = round(units * per_hour, 2)
        duration_label = f"{units} hour{'s' if units != 1 else ''}"
        rate_label = f"LKR {per_hour:,.0f} / hour"
    else:
        units = max(1, math.ceil(duration_hours / 24.0))
        rental_fee = round(units * per_day, 2)
        duration_label = f"{units} day{'s' if units != 1 else ''}"
        rate_label = f"LKR {per_day:,.0f} / day"

    total = round(rental_fee + deposit, 2)

    return RentalQuoteBreakdown(
        bike_id=str(bike_row["id"]),
        bike_name=bike_row.get("name") or "Bike",
        brand=bike_row.get("brand") or "",
        showroom_name=showroom_name,
        owner_id=str(bike_row["owner_id"]) if bike_row.get("owner_id") else None,
        pickup_at=pickup,
        return_at=ret,
        duration_hours=round(duration_hours, 2),
        duration_label=duration_label,
        rate_label=rate_label,
        rental_fee=rental_fee,
        deposit_amount=deposit,
        total_amount=total,
        currency="LKR",
    )


def _parse_row_dt(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return _parse_dt(value)
    try:
        text = str(value).replace("Z", "+00:00")
        return _parse_dt(datetime.fromisoformat(text))
    except (ValueError, TypeError):
        return None


def compute_rent_timing(row: dict, *, now: datetime | None = None) -> dict:
    """Elapsed / remaining seconds for live rental UI."""
    now = now or datetime.now(timezone.utc)
    status = row.get("status")
    started = _parse_row_dt(row.get("rent_started_at"))
    ended = _parse_row_dt(row.get("rent_ended_at"))
    scheduled_return = _parse_row_dt(row.get("return_at"))

    elapsed_seconds = 0
    is_live = False
    overtime_seconds = 0
    remaining_seconds: int | None = None

    if status == RentalBookingStatus.ACTIVE.value and started:
        is_live = True
        elapsed_seconds = max(0, int((now - started).total_seconds()))
        if scheduled_return:
            remaining_seconds = int((scheduled_return - now).total_seconds())
            if remaining_seconds < 0:
                overtime_seconds = -remaining_seconds
                remaining_seconds = 0
    elif status == RentalBookingStatus.COMPLETED.value and started and ended:
        elapsed_seconds = max(0, int((ended - started).total_seconds()))
    elif status == RentalBookingStatus.PENDING_PICKUP.value:
        elapsed_seconds = 0

    return {
        "rent_started_at": started,
        "rent_ended_at": ended,
        "elapsed_seconds": elapsed_seconds,
        "is_live": is_live,
        "overtime_seconds": overtime_seconds,
        "remaining_seconds": remaining_seconds,
        "scheduled_return_at": scheduled_return,
    }


def build_qr_payload(booking_id: str, status: RentalBookingStatus, bike_id: str, owner_id: str) -> dict:
    return {
        "bookingId": booking_id,
        "status": status.value,
        "bikeId": bike_id,
        "showroomId": owner_id,
        "v": 1,
    }


def qr_payload_to_json(payload: dict) -> str:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def generate_qr_code_base64(payload: dict) -> str | None:
    try:
        import qrcode
    except ImportError:
        return None

    img = qrcode.make(qr_payload_to_json(payload))
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def build_invoice(
    *,
    booking_id: str,
    quote: RentalQuoteBreakdown,
    customer_name: str,
    phone: str,
    license_no: str,
    nic_no: str | None = None,
    date_of_birth: date | None = None,
    showroom_address: str | None,
    status: RentalBookingStatus,
    issued_at: datetime | None = None,
) -> RentalInvoice:
    issued = issued_at or datetime.now(timezone.utc)
    lines = [
        RentalInvoiceLine(label=f"Rental ({quote.duration_label} @ {quote.rate_label})", amount=quote.rental_fee),
        RentalInvoiceLine(label="Security deposit (refundable)", amount=quote.deposit_amount),
    ]
    return RentalInvoice(
        booking_id=booking_id,
        issued_at=issued,
        customer_name=customer_name,
        phone=phone,
        nic_no=nic_no,
        date_of_birth=date_of_birth,
        license_no=license_no,
        bike_name=quote.bike_name,
        brand=quote.brand,
        showroom_name=quote.showroom_name,
        showroom_address=showroom_address,
        pickup_at=quote.pickup_at,
        return_at=quote.return_at,
        duration_label=quote.duration_label,
        lines=lines,
        rental_fee=quote.rental_fee,
        deposit_amount=quote.deposit_amount,
        total_amount=quote.total_amount,
        currency=quote.currency,
        status=status,
    )


def fetch_active_rentals_for_bikes(db, bike_ids: list[str]) -> dict[str, dict]:
    """Map bike_id -> open booking row (PENDING_PICKUP or ACTIVE)."""
    if not bike_ids:
        return {}
    try:
        rows = db.rest_select(
            "rental_bookings",
            columns="bike_id,status,return_at,pickup_at",
            filters={
                "bike_id": f"in.({','.join(bike_ids)})",
                "status": "in.(PENDING_PICKUP,ACTIVE)",
            },
        )
    except Exception:
        return {}

    by_bike: dict[str, dict] = {}
    for row in rows:
        bid = str(row["bike_id"])
        existing = by_bike.get(bid)
        row_status = row.get("status") or ""
        if not existing:
            by_bike[bid] = row
            continue
        existing_status = existing.get("status") or ""
        if _RENTAL_STATUS_PRIORITY.get(row_status, 9) < _RENTAL_STATUS_PRIORITY.get(
            existing_status, 9
        ):
            by_bike[bid] = row
    return by_bike


def apply_active_rental_fields(rows: list[dict], db) -> list[dict]:
    bike_ids = [str(r["id"]) for r in rows if r.get("id")]
    active = fetch_active_rentals_for_bikes(db, bike_ids)
    for row in rows:
        bid = str(row["id"])
        block = active.get(bid)
        row["is_rented_out"] = block is not None
        row["rental_status"] = block.get("status") if block else None
        row["rental_return_at"] = block.get("return_at") if block else None
    return rows
