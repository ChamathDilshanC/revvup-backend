import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.api.bikes import _attach_showroom_info, _ensure_bike_uuid
from app.core.rental_logic import (
    apply_active_rental_fields,
    build_invoice,
    build_qr_payload,
    calculate_quote,
    compute_rent_timing,
    generate_qr_code_base64,
    qr_payload_to_json,
)
from app.core.security import require_active_owner
from app.models.rental import RentalBookingStatus
from app.core.security import get_current_profile
from app.core.supabase_client import get_supabase, get_supabase_for_writes
from app.core.supabase_http import SupabaseHTTPError, SupabaseRest
from app.models.rental import (
    RentalBookRequest,
    RentalBookingDetail,
    RentalBookingListItem,
    RentalBookingResponse,
    RentalQuoteRequest,
    RentalQuoteBreakdown,
)

router = APIRouter(prefix="/rentals", tags=["rentals"])
logger = logging.getLogger("revvup.rentals")

TABLE = "rental_bookings"
BIKES = "bikes"


def _fetch_bike(bike_id: str) -> dict:
    _ensure_bike_uuid(bike_id)
    db = get_supabase()
    rows = db.rest_select(BIKES, filters={"id": f"eq.{bike_id}"}, limit=1)
    if not rows:
        raise HTTPException(status_code=404, detail="Bike not found")
    bike = _attach_showroom_info(rows)[0]
    return apply_active_rental_fields([bike], db)[0]


def _row_to_detail(row: dict, bike_row: dict | None = None) -> RentalBookingDetail:
    try:
        qr_payload = json.loads(row["qr_payload"])
    except (json.JSONDecodeError, TypeError, KeyError):
        qr_payload = {"bookingId": row.get("id"), "status": row.get("status")}

    quote = RentalQuoteBreakdown(
        bike_id=str(row["bike_id"]),
        bike_name=(bike_row or {}).get("name") or "Bike",
        brand=(bike_row or {}).get("brand") or "",
        showroom_name=(bike_row or {}).get("showroom_name"),
        owner_id=str(row["owner_id"]),
        pickup_at=row["pickup_at"],
        return_at=row["return_at"],
        duration_hours=float(row["duration_hours"]),
        duration_label=row["duration_label"],
        rate_label=row["rate_label"],
        rental_fee=float(row["rental_fee"]),
        deposit_amount=float(row["deposit_amount"]),
        total_amount=float(row["total_amount"]),
        currency=row.get("currency") or "LKR",
    )

    invoice = build_invoice(
        booking_id=str(row["id"]),
        quote=quote,
        customer_name=row["customer_name"],
        phone=row["phone"],
        license_no=row["license_no"],
        nic_no=row.get("nic_no"),
        date_of_birth=row.get("date_of_birth"),
        showroom_address=(bike_row or {}).get("showroom_address"),
        status=RentalBookingStatus(row["status"]),
        issued_at=row.get("created_at"),
    )

    timing = compute_rent_timing(row)

    return RentalBookingDetail(
        booking_id=str(row["id"]),
        user_id=str(row["user_id"]),
        bike_id=str(row["bike_id"]),
        owner_id=str(row["owner_id"]),
        customer_name=row["customer_name"],
        phone=row["phone"],
        nic_no=row.get("nic_no"),
        date_of_birth=row.get("date_of_birth"),
        license_no=row["license_no"],
        license_image_url=row.get("license_image_url"),
        pickup_at=row["pickup_at"],
        return_at=row["return_at"],
        duration_hours=float(row["duration_hours"]),
        duration_label=row["duration_label"],
        rate_label=row["rate_label"],
        rental_fee=float(row["rental_fee"]),
        deposit_amount=float(row["deposit_amount"]),
        total_amount=float(row["total_amount"]),
        currency=row.get("currency") or "LKR",
        status=RentalBookingStatus(row["status"]),
        qr_payload=qr_payload,
        bike_name=(bike_row or {}).get("name"),
        brand=(bike_row or {}).get("brand"),
        showroom_name=(bike_row or {}).get("showroom_name"),
        invoice=invoice,
        rent_started_at=timing["rent_started_at"],
        rent_ended_at=timing["rent_ended_at"],
        elapsed_seconds=timing["elapsed_seconds"],
        is_live=timing["is_live"],
        overtime_seconds=timing["overtime_seconds"],
        remaining_seconds=timing["remaining_seconds"],
        created_at=row.get("created_at"),
        qr_code_base64=(
            generate_qr_code_base64(qr_payload)
            if RentalBookingStatus(row["status"]) == RentalBookingStatus.PENDING_PICKUP
            else None
        ),
    )


def _row_to_list_item(row: dict, bike_row: dict | None = None) -> RentalBookingListItem:
    timing = compute_rent_timing(row)
    return RentalBookingListItem(
        booking_id=str(row["id"]),
        bike_id=str(row["bike_id"]),
        bike_name=(bike_row or {}).get("name"),
        brand=(bike_row or {}).get("brand"),
        customer_name=row["customer_name"],
        phone=row["phone"],
        pickup_at=row["pickup_at"],
        return_at=row["return_at"],
        status=RentalBookingStatus(row["status"]),
        total_amount=float(row["total_amount"]),
        currency=row.get("currency") or "LKR",
        rent_started_at=timing["rent_started_at"],
        elapsed_seconds=timing["elapsed_seconds"],
        is_live=timing["is_live"],
    )


def _fetch_booking_row(booking_id: str) -> dict:
    try:
        uuid.UUID(booking_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Booking not found")
    db = get_supabase()
    rows = db.rest_select(TABLE, filters={"id": f"eq.{booking_id}"}, limit=1)
    if not rows:
        raise HTTPException(status_code=404, detail="Booking not found")
    return rows[0]


def _assert_owner_of_booking(row: dict, profile: dict) -> None:
    if profile.get("role") == "admin":
        return
    if str(row.get("owner_id")) != str(profile.get("id")):
        raise HTTPException(status_code=403, detail="Not your showroom booking")
    if profile.get("role") not in ("showroom_owner", "admin"):
        raise HTTPException(status_code=403, detail="Showroom owner access required")


def _enrich_booking_rows(rows: list[dict]) -> list[tuple[dict, dict | None]]:
    if not rows:
        return []
    bike_ids = list({str(r["bike_id"]) for r in rows})
    db = get_supabase()
    in_filter = f"in.({','.join(bike_ids)})"
    bike_rows = db.rest_select(BIKES, filters={"id": in_filter})
    bikes_by_id = {str(b["id"]): _attach_showroom_info([b])[0] for b in bike_rows}
    return [(r, bikes_by_id.get(str(r["bike_id"]))) for r in rows]


def _assert_can_view_booking(row: dict, profile: dict) -> None:
    uid = profile.get("id")
    role = profile.get("role")
    if str(row.get("user_id")) == str(uid):
        return
    if str(row.get("owner_id")) == str(uid) and role in ("showroom_owner", "admin"):
        return
    if role == "admin":
        return
    raise HTTPException(status_code=403, detail="Not allowed to view this booking")


@router.post("/quote", response_model=RentalQuoteBreakdown)
async def create_rental_quote(body: RentalQuoteRequest):
    """Calculate rental fee + deposit from bike rates and rental period."""
    bike = _fetch_bike(body.bike_id)
    return calculate_quote(
        bike,
        showroom_name=bike.get("showroom_name"),
        pickup_at=body.pickup_at,
        return_at=body.return_at,
    )


@router.post("/book", response_model=RentalBookingResponse, status_code=201)
async def book_rental(
    body: RentalBookRequest,
    profile: dict = Depends(get_current_profile),
    db: SupabaseRest = Depends(get_supabase_for_writes),
):
    """Confirm rental — saves booking as PENDING_PICKUP with invoice + QR data."""
    if profile.get("status") != "active":
        raise HTTPException(status_code=403, detail="Account must be active to book a rental")

    bike = _fetch_bike(body.bike_id)
    owner_id = bike.get("owner_id")
    if not owner_id:
        raise HTTPException(status_code=400, detail="Bike has no showroom owner")

    quote = calculate_quote(
        bike,
        showroom_name=bike.get("showroom_name"),
        pickup_at=body.pickup_at,
        return_at=body.return_at,
    )

    booking_id = str(uuid.uuid4())
    status = RentalBookingStatus.PENDING_PICKUP
    qr_data = build_qr_payload(booking_id, status, quote.bike_id, str(owner_id))
    qr_json = qr_payload_to_json(qr_data)

    now = datetime.now(timezone.utc).isoformat()
    row = {
        "id": booking_id,
        "user_id": profile["id"],
        "bike_id": quote.bike_id,
        "owner_id": str(owner_id),
        "customer_name": body.customer_name.strip(),
        "phone": body.phone.strip(),
        "nic_no": body.nic_no,
        "date_of_birth": body.date_of_birth.isoformat(),
        "license_no": body.license_no,
        "license_image_url": body.license_image_url,
        "pickup_at": quote.pickup_at.isoformat(),
        "return_at": quote.return_at.isoformat(),
        "duration_hours": quote.duration_hours,
        "duration_label": quote.duration_label,
        "rate_label": quote.rate_label,
        "rental_fee": quote.rental_fee,
        "deposit_amount": quote.deposit_amount,
        "total_amount": quote.total_amount,
        "currency": quote.currency,
        "status": status.value,
        "qr_payload": qr_json,
        "created_at": now,
        "updated_at": now,
    }

    try:
        inserted = db.rest_insert(TABLE, row)
    except SupabaseHTTPError as exc:
        logger.exception("Rental booking insert failed")
        if "rental_bookings" in exc.body and "does not exist" in exc.body.lower():
            raise HTTPException(
                status_code=500,
                detail="Run supabase_migrations/create_rental_bookings.sql in Supabase",
            ) from exc
        raise HTTPException(status_code=500, detail=f"Could not save booking: {exc.body}") from exc

    if not inserted:
        raise HTTPException(status_code=500, detail="Could not save booking")

    invoice = build_invoice(
        booking_id=booking_id,
        quote=quote,
        customer_name=body.customer_name.strip(),
        phone=body.phone.strip(),
        license_no=body.license_no,
        nic_no=body.nic_no,
        date_of_birth=body.date_of_birth,
        showroom_address=bike.get("showroom_address"),
        status=status,
    )

    return RentalBookingResponse(
        booking_id=booking_id,
        status=status,
        invoice=invoice,
        qr_payload=qr_data,
        qr_code_base64=generate_qr_code_base64(qr_data),
    )


@router.get("/mine", response_model=list[RentalBookingListItem])
async def list_my_rental_bookings(profile: dict = Depends(get_current_profile)):
    """Client: all bookings for the signed-in user."""
    db = get_supabase()
    rows = db.rest_select(
        TABLE,
        filters={"user_id": f"eq.{profile['id']}"},
        order="created_at.desc",
    )
    return [_row_to_list_item(r, bike) for r, bike in _enrich_booking_rows(rows)]


@router.get("/showroom", response_model=list[RentalBookingListItem])
async def list_showroom_rental_bookings(owner: dict = Depends(require_active_owner)):
    """Showroom owner: pending pickup + active + recent bookings."""
    db = get_supabase()
    filters = {"owner_id": f"eq.{owner['id']}"}
    if owner.get("role") != "admin":
        pass
    rows = db.rest_select(TABLE, filters=filters, order="created_at.desc", limit=100)
    return [_row_to_list_item(r, bike) for r, bike in _enrich_booking_rows(rows)]


@router.post("/{booking_id}/confirm-pickup", response_model=RentalBookingDetail)
async def confirm_rental_pickup(
    booking_id: str,
    owner: dict = Depends(require_active_owner),
    db: SupabaseRest = Depends(get_supabase_for_writes),
):
    """Owner confirms client arrived — starts live rental timer."""
    row = _fetch_booking_row(booking_id)
    _assert_owner_of_booking(row, owner)
    if row["status"] != RentalBookingStatus.PENDING_PICKUP.value:
        raise HTTPException(status_code=400, detail="Booking is not awaiting pickup confirmation")

    now = datetime.now(timezone.utc)
    qr_data = build_qr_payload(
        booking_id,
        RentalBookingStatus.ACTIVE,
        str(row["bike_id"]),
        str(row["owner_id"]),
    )
    payload = {
        "status": RentalBookingStatus.ACTIVE.value,
        "rent_started_at": now.isoformat(),
        "qr_payload": qr_payload_to_json(qr_data),
        "updated_at": now.isoformat(),
    }
    updated = db.rest_update(TABLE, {"id": f"eq.{booking_id}"}, payload)
    if not updated:
        raise HTTPException(status_code=500, detail="Could not update booking")
    return _row_to_detail(updated[0], _fetch_bike(str(row["bike_id"])))


@router.post("/{booking_id}/confirm-return", response_model=RentalBookingDetail)
async def confirm_rental_return(
    booking_id: str,
    owner: dict = Depends(require_active_owner),
    db: SupabaseRest = Depends(get_supabase_for_writes),
):
    """Owner confirms bike returned — ends live timer."""
    row = _fetch_booking_row(booking_id)
    _assert_owner_of_booking(row, owner)
    if row["status"] != RentalBookingStatus.ACTIVE.value:
        raise HTTPException(status_code=400, detail="Booking is not an active rental")

    now = datetime.now(timezone.utc)
    qr_data = build_qr_payload(
        booking_id,
        RentalBookingStatus.COMPLETED,
        str(row["bike_id"]),
        str(row["owner_id"]),
    )
    payload = {
        "status": RentalBookingStatus.COMPLETED.value,
        "rent_ended_at": now.isoformat(),
        "qr_payload": qr_payload_to_json(qr_data),
        "updated_at": now.isoformat(),
    }
    updated = db.rest_update(TABLE, {"id": f"eq.{booking_id}"}, payload)
    if not updated:
        raise HTTPException(status_code=500, detail="Could not update booking")
    return _row_to_detail(updated[0], _fetch_bike(str(row["bike_id"])))


@router.get("/{booking_id}", response_model=RentalBookingDetail)
async def get_rental_booking(
    booking_id: str,
    profile: dict = Depends(get_current_profile),
):
    """Booking details for customer, showroom owner, or admin (QR verification)."""
    row = _fetch_booking_row(booking_id)
    _assert_can_view_booking(row, profile)

    bike_row = None
    try:
        bike_row = _fetch_bike(str(row["bike_id"]))
    except HTTPException:
        pass

    return _row_to_detail(row, bike_row)
