"""Sri Lankan NIC, driving licence, and DOB cross-check helpers."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

OLD_NIC_RE = re.compile(r"^\d{9}[VX]$")
NEW_NIC_RE = re.compile(r"^\d{12}$")
# DMT-style: category letter(s) + digits, or numeric-only legacy numbers.
LICENSE_RE = re.compile(r"^([A-Z]{1,2}\d{7,9}|\d{8,12})$")


def normalize_nic(value: str) -> str:
    return value.strip().upper().replace(" ", "").replace("-", "")


def normalize_license(value: str) -> str:
    return value.strip().upper().replace(" ", "").replace("-", "")


def validate_nic_format(nic: str) -> tuple[bool, str]:
    n = normalize_nic(nic)
    if not n:
        return False, "NIC number is required"
    if OLD_NIC_RE.match(n):
        return True, ""
    if NEW_NIC_RE.match(n):
        return True, ""
    return (
        False,
        "Enter a valid Sri Lankan NIC (9 digits + V/X, or 12 digits). Example: 123456789V or 199912345678",
    )


def validate_license_format(license_no: str) -> tuple[bool, str]:
    l = normalize_license(license_no)
    if not l:
        return False, "Driving licence number is required"
    if LICENSE_RE.match(l):
        return True, ""
    return (
        False,
        "Enter a valid Sri Lankan driving licence (e.g. B1234567 or 1234567890).",
    )


def _year_from_old_nic(yy: int, today: date | None = None) -> int:
    today = today or date.today()
    year = 1900 + yy
    if year > today.year:
        year -= 100
    return year


def parse_dob_from_nic(nic: str) -> date | None:
    """Extract date of birth encoded in a Sri Lankan NIC."""
    n = normalize_nic(nic)
    try:
        if OLD_NIC_RE.match(n):
            yy = int(n[0:2])
            ddd = int(n[2:5])
            if ddd > 500:
                ddd -= 500
            if ddd < 1 or ddd > 366:
                return None
            year = _year_from_old_nic(yy)
            return date(year, 1, 1) + timedelta(days=ddd - 1)

        if NEW_NIC_RE.match(n):
            year = int(n[0:4])
            ddd = int(n[4:7])
            if ddd > 500:
                ddd -= 500
            if year < 1900 or year > date.today().year:
                return None
            if ddd < 1 or ddd > 366:
                return None
            return date(year, 1, 1) + timedelta(days=ddd - 1)
    except (ValueError, OverflowError):
        return None
    return None


def nic_matches_dob(nic: str, dob: date) -> bool:
    parsed = parse_dob_from_nic(nic)
    if parsed is None:
        return False
    return parsed == dob


def validate_rental_identity(
    nic_no: str,
    license_no: str,
    date_of_birth: date,
    *,
    min_age_years: int = 18,
) -> tuple[bool, str]:
    ok, msg = validate_nic_format(nic_no)
    if not ok:
        return False, msg

    ok, msg = validate_license_format(license_no)
    if not ok:
        return False, msg

    today = date.today()
    if date_of_birth > today:
        return False, "Date of birth cannot be in the future"

    age = today.year - date_of_birth.year
    if (today.month, today.day) < (date_of_birth.month, date_of_birth.day):
        age -= 1
    if age < min_age_years:
        return False, f"You must be at least {min_age_years} years old to rent"

    nic = normalize_nic(nic_no)
    if not nic_matches_dob(nic, date_of_birth):
        return False, "NIC number does not match the date of birth on the card"

    return True, ""
