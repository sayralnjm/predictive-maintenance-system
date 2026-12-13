"""
History, statistics, deletion and log endpoints.

    GET    /api/history              all saved predictions (newest first)
    GET    /api/history/{id}         one prediction
    GET    /api/stats                dashboard counters
    DELETE /api/delete/{id}          delete one record
    POST   /api/delete-selected      bulk delete  {"ids": [1, 2, 3]}
    GET    /api/logs                 system event log

Owner: Member 1 — Database & Storage Engineer
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from backend.api.schemas import DeleteResponse, DeleteSelectedRequest, PredictionRecord, StatsResponse
from backend.database import repository

router = APIRouter(prefix="/api", tags=["History & Storage (Member 1)"])


@router.get("/history", response_model=list[PredictionRecord])
def get_history(limit: int | None = Query(None, ge=1, le=10_000)):
    return repository.list_predictions(limit)


@router.get("/history/{prediction_id}", response_model=PredictionRecord)
def get_history_item(prediction_id: int):
    record = repository.get_prediction(prediction_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Record {prediction_id} not found.")
    return record


@router.get("/stats", response_model=StatsResponse)
def get_stats():
    return repository.prediction_stats()


@router.delete("/delete/{prediction_id}", response_model=DeleteResponse)
def delete_record(prediction_id: int):
    if not repository.delete_prediction(prediction_id):
        raise HTTPException(status_code=404, detail=f"Record {prediction_id} not found.")
    repository.log_event("delete", f"Deleted record id={prediction_id}.")
    return {"deleted": 1}


@router.post("/delete-selected", response_model=DeleteResponse)
def delete_selected(payload: DeleteSelectedRequest):
    deleted = repository.delete_predictions(payload.ids)
    repository.log_event("delete", f"Bulk delete: {deleted} of {len(payload.ids)} requested record(s) removed.")
    return {"deleted": deleted}


@router.get("/logs")
def get_logs(limit: int = Query(100, ge=1, le=1000)):
    return repository.list_logs(limit)
