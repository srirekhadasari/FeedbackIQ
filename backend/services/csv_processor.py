"""CSV parsing, flexible column mapping, validation, and sample dataset generation."""

import io
import uuid
from datetime import datetime, timedelta
from typing import Any, Optional

import pandas as pd

COLUMN_CANDIDATES = {
    "feedback_text": [
        "feedback_text",
        "feedback",
        "comment",
        "comments",
        "review",
        "review_text",
        "text",
        "message",
        "body",
        "description",
    ],
    "feedback_id": ["feedback_id", "id", "ticket_id", "review_id", "record_id"],
    "customer_id": ["customer_id", "user_id", "client_id", "customer", "email"],
    "date": ["date", "created_at", "timestamp", "submitted_at", "time", "created"],
    "source": ["source", "channel", "platform", "origin"],
    "product": ["product", "feature", "category", "plan", "app", "module"],
}


def resolve_column_mapping(
    df_columns: list[str],
    user_mapping: Optional[dict[str, str]] = None,
) -> dict[str, str]:
    """Map standardized FeedbackIQ fields to actual CSV column names."""
    lower_lookup = {str(col).strip().lower(): str(col) for col in df_columns}
    resolved: dict[str, str] = {}

    if user_mapping:
        for target, src in user_mapping.items():
            if src and src in df_columns:
                resolved[target] = src

    for target, candidates in COLUMN_CANDIDATES.items():
        if target in resolved and resolved[target]:
            continue
        for candidate in candidates:
            if candidate in lower_lookup:
                resolved[target] = lower_lookup[candidate]
                break

    return resolved


def _normalize_date(val: Any, fallback_date: str) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return fallback_date
    text = str(val).strip()
    if not text or text.lower() in {"nan", "nat", "none", "null"}:
        return fallback_date
    parsed = pd.to_datetime(text, errors="coerce")
    if pd.isna(parsed):
        return fallback_date
    return parsed.strftime("%Y-%m-%d")


def parse_feedback_csv(
    file_bytes: bytes,
    filename: str,
    user_mapping: Optional[dict[str, str]] = None,
) -> tuple[list[dict[str, Any]], dict[str, str], int]:
    """Parse and validate uploaded CSV or Excel bytes into normalized feedback dictionaries."""
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    lower_name = (filename or "").lower()
    df = None
    if lower_name.endswith((".xlsx", ".xls")):
        try:
            df = pd.read_excel(io.BytesIO(file_bytes))
        except Exception as exc:
            raise ValueError(f"Could not parse Excel file '{filename}': {exc}")
    else:
        last_error = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
                break
            except Exception as exc:
                last_error = exc

        if df is None:
            raise ValueError(f"Could not parse CSV file '{filename}': {last_error}")

    df.columns = [str(c).strip() for c in df.columns]
    if df.empty or len(df.columns) == 0:
        raise ValueError("Uploaded file contains no data rows.")

    mapping = resolve_column_mapping(list(df.columns), user_mapping)
    text_col = mapping.get("feedback_text")
    if not text_col or text_col not in df.columns:
        raise ValueError(
            "Could not identify a feedback text column. Please map a column to 'feedback_text'."
        )

    today = datetime.utcnow().strftime("%Y-%m-%d")
    records: list[dict[str, Any]] = []
    skipped = 0

    for idx, row in df.iterrows():
        raw_text = row.get(text_col)
        if raw_text is None or (isinstance(raw_text, float) and pd.isna(raw_text)):
            skipped += 1
            continue
        text = str(raw_text).strip()
        if not text or text.lower() in {"nan", "none", "null"}:
            skipped += 1
            continue

        fid_col = mapping.get("feedback_id")
        cid_col = mapping.get("customer_id")
        date_col = mapping.get("date")
        src_col = mapping.get("source")
        prod_col = mapping.get("product")

        fid_val = str(row.get(fid_col)).strip() if fid_col and not pd.isna(row.get(fid_col)) else ""
        if not fid_val:
            fid_val = f"FB-{idx + 1}-{uuid.uuid4().hex[:4].upper()}"

        cid_val = str(row.get(cid_col)).strip() if cid_col and not pd.isna(row.get(cid_col)) else ""
        src_val = str(row.get(src_col)).strip() if src_col and not pd.isna(row.get(src_col)) else "CSV Upload"
        prod_val = str(row.get(prod_col)).strip() if prod_col and not pd.isna(row.get(prod_col)) else "Core"
        date_val = _normalize_date(row.get(date_col) if date_col else None, today)

        records.append(
            {
                "feedback_id": fid_val,
                "customer_id": cid_val,
                "feedback_text": text,
                "date": date_val,
                "source": src_val or "CSV Upload",
                "product": prod_val or "Core",
            }
        )

    if not records:
        raise ValueError("No valid non-empty feedback rows were found in the uploaded CSV.")

    return records, mapping, skipped


def build_sample_feedback_records() -> list[dict[str, Any]]:
    """Generate a realistic multi-period sample feedback dataset clearly flagged as sample data."""
    today = datetime.utcnow().date()

    def days_ago(n: int) -> str:
        return (today - timedelta(days=n)).strftime("%Y-%m-%d")

    entries = [
        # Previous Month (32-55 days ago) - heavier login & slow delivery issues, moderate payment
        ("SMP-101", "C-201", "Slow delivery: package arrived 5 days after the promised date without tracking updates.", days_ago(52), "Support Tickets", "Logistics"),
        ("SMP-102", "C-202", "Login keeps looping back to SSO screen on Safari desktop.", days_ago(50), "Support Tickets", "Auth"),
        ("SMP-103", "C-203", "Love the new analytics export layout, super clean and easy to share with executives.", days_ago(48), "Customer Surveys", "Analytics"),
        ("SMP-104", "C-204", "Poor customer support response time, waited 48 hours for a billing reply.", days_ago(46), "Customer Surveys", "Support"),
        ("SMP-105", "C-205", "Login failed twice after resetting my password on mobile.", days_ago(44), "App Reviews", "Auth"),
        ("SMP-106", "C-206", "Great product quality overall, the reporting tools saved our team hours.", days_ago(42), "App Reviews", "Reporting"),
        ("SMP-107", "C-207", "Delivery courier left the order at the wrong building and tracking never updated.", days_ago(40), "Website Feedback", "Logistics"),
        ("SMP-108", "C-208", "Payment card declined on checkout even though bank approved the transaction.", days_ago(39), "Support Tickets", "Billing"),
        ("SMP-109", "C-209", "App performance feels sluggish when opening large CSV previews.", days_ago(37), "App Reviews", "Performance"),
        ("SMP-110", "C-210", "Login SSO timeout happened three times in one morning.", days_ago(36), "Support Tickets", "Auth"),
        ("SMP-111", "C-211", "Onboarding walkthrough was intuitive and fast.", days_ago(35), "Customer Surveys", "Onboarding"),
        ("SMP-112", "C-212", "Slow delivery again on express shipping tier.", days_ago(34), "Website Feedback", "Logistics"),
        ("SMP-113", "C-213", "Support agent resolved my invoice question politely once connected.", days_ago(33), "Customer Surveys", "Support"),
        ("SMP-114", "C-214", "Neutral about the new sidebar colors, takes a day to get used to.", days_ago(32), "Website Feedback", "UI"),
        ("SMP-115", "C-215", "Product quality of the premium hardware bundle exceeded expectations.", days_ago(31), "App Reviews", "Hardware"),
        # Current Month (1-28 days ago) - login improved, payment problems & app performance rising
        ("SMP-116", "C-216", "Stripe payment timed out twice during annual plan renewal.", days_ago(27), "Support Tickets", "Billing"),
        ("SMP-117", "C-217", "Dashboard takes 9 seconds to load when switching between 90-day filters.", days_ago(25), "App Reviews", "Performance"),
        ("SMP-118", "C-218", "Happy that SSO login on Safari finally works smoothly after the update!", days_ago(24), "Customer Surveys", "Auth"),
        ("SMP-119", "C-219", "Payment failed with 3DS verification error on mobile checkout.", days_ago(22), "Support Tickets", "Billing"),
        ("SMP-120", "C-220", "Slow delivery for regional orders—tracking stayed stuck at warehouse for 3 days.", days_ago(20), "Website Feedback", "Logistics"),
        ("SMP-121", "C-221", "App performance drops noticeably when exporting more than 2,000 rows.", days_ago(18), "App Reviews", "Performance"),
        ("SMP-122", "C-222", "Customer support chat bot couldn't escalate my refund ticket properly.", days_ago(16), "Support Tickets", "Support"),
        ("SMP-123", "C-223", "Best feedback analytics platform we have used this year. Very responsive team.", days_ago(15), "Customer Surveys", "Analytics"),
        ("SMP-124", "C-224", "Invoice payment link spins indefinitely on iOS Safari.", days_ago(13), "Website Feedback", "Billing"),
        ("SMP-125", "C-225", "App froze while scrolling through the issue ranking table on older Android.", days_ago(11), "App Reviews", "Performance"),
        ("SMP-126", "C-226", "Product quality is top-notch and packaging was sturdy.", days_ago(10), "Customer Surveys", "Hardware"),
        ("SMP-127", "C-227", "Payment gateway charged twice and second attempt threw a 502 error.", days_ago(8), "Support Tickets", "Billing"),
        ("SMP-128", "C-228", "Slow delivery notification: SMS alert arrived after the courier already left.", days_ago(6), "Website Feedback", "Logistics"),
        ("SMP-129", "C-229", "Would appreciate dark mode option in exported PDF reports.", days_ago(5), "Customer Surveys", "Reporting"),
        ("SMP-130", "C-230", "Payment failed with Apple Pay on checkout page today.", days_ago(4), "Support Tickets", "Billing"),
        ("SMP-131", "C-231", "App performance is slow on initial dashboard load over hotel Wi-Fi.", days_ago(3), "App Reviews", "Performance"),
        ("SMP-132", "C-232", "Fast response from support today, issue was fixed in 15 minutes!", days_ago(2), "Customer Surveys", "Support"),
        ("SMP-133", "C-233", "Checkout payment retry button is unresponsive after a declined card.", days_ago(1), "Website Feedback", "Billing"),
        ("SMP-134", "C-234", "Overall very satisfied with weekly digest emails and sentiment alerts.", days_ago(1), "Customer Surveys", "Analytics"),
    ]

    return [
        {
            "feedback_id": fid,
            "customer_id": cid,
            "feedback_text": text,
            "date": dt,
            "source": src,
            "product": prod,
        }
        for fid, cid, text, dt, src, prod in entries
    ]
