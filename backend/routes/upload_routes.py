import json
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from backend.database.operations import (
    clear_user_data,
    get_feedback_by_id,
    insert_dataset_with_records,
    list_datasets,
    list_feedback_records,
)
from backend.routes.auth_routes import get_current_user
from backend.services.csv_processor import build_sample_feedback_records, parse_feedback_csv

router = APIRouter(prefix="/api/feedback", tags=["Feedback & Upload"])


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_feedback_csv(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(default=None),
    current_user: dict = Depends(get_current_user),
):
    allowed_extensions = (".csv", ".xlsx", ".xls")
    if not file.filename or not file.filename.lower().endswith(allowed_extensions):
        raise HTTPException(status_code=400, detail="Only .csv, .xlsx, and .xls files are supported.")

    mapping_dict = None
    if column_mapping:
        try:
            mapping_dict = json.loads(column_mapping)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid column_mapping JSON.")

    file_bytes = await file.read()
    try:
        records, resolved_mapping, skipped = parse_feedback_csv(
            file_bytes=file_bytes,
            filename=file.filename,
            user_mapping=mapping_dict,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    dataset_id = insert_dataset_with_records(
        user_id=current_user["id"],
        filename=file.filename,
        records=records,
        is_sample=False,
    )

    return {
        "dataset_id": dataset_id,
        "filename": file.filename,
        "rows_imported": len(records),
        "rows_skipped": skipped,
        "is_sample": False,
        "mapped_columns": resolved_mapping,
        "message": f"Imported {len(records)} feedback records.",
    }


@router.post("/sample", status_code=status.HTTP_201_CREATED)
def load_sample_dataset(current_user: dict = Depends(get_current_user)):
    records = build_sample_feedback_records()
    dataset_id = insert_dataset_with_records(
        user_id=current_user["id"],
        filename="sample_feedback_demo.csv",
        records=records,
        is_sample=True,
    )
    return {
        "dataset_id": dataset_id,
        "filename": "sample_feedback_demo.csv",
        "rows_imported": len(records),
        "is_sample": True,
        "message": f"Loaded {len(records)} sample feedback records. Run AI Analysis to classify sentiments and issues.",
    }


@router.delete("/clear")
def clear_feedback(
    scope: str = Query(default="all"),
    current_user: dict = Depends(get_current_user),
):
    if scope not in {"all", "sample"}:
        raise HTTPException(status_code=400, detail="scope must be 'all' or 'sample'.")
    clear_user_data(current_user["id"], scope=scope)
    return {"cleared": True, "scope": scope}


@router.get("")
def get_feedback_list(
    dataset_id: Optional[int] = Query(default=None),
    range_key: Optional[str] = Query(default=None, alias="range"),
    source: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    records = list_feedback_records(
        user_id=current_user["id"],
        dataset_id=dataset_id,
        range_key=range_key,
        source=source,
        search=search,
    )
    datasets = list_datasets(current_user["id"])
    return {"records": records, "datasets": datasets, "total": len(records)}


@router.get("/{feedback_id}")
def get_single_feedback(
    feedback_id: int,
    current_user: dict = Depends(get_current_user),
):
    record = get_feedback_by_id(current_user["id"], feedback_id)
    if not record:
        raise HTTPException(status_code=404, detail="Feedback record not found.")
    return record
