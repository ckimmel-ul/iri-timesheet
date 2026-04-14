# ==============================================================================
# File: api/routers/entries.py
# Description: API endpoints for time entries and user status.
# Author: Roo Code / Elite Python Architect
# Version: 3.2.0
# Date: 2026-04-14
# Notes: Explicit Query parameter definitions and improved logging.
# ==============================================================================

import logging
from fastapi import APIRouter, HTTPException, Query, Body, Request
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta

from api.core.database import db_instance as db, COLLECTIONS
from api.models.timesheet import (
    TimeEntry, TimeEntryResponse, ApprovalStatus, 
    TimesheetWorkflowStatus, TimesheetStatus
)
from api.services.timesheet_service import validate_timesheet_hours

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/entries", tags=["Entries"])

@router.get("/status", response_model=Dict[str, Any])
async def get_my_status(
    user_id: str = Query(...), 
    month: int = Query(...), 
    year: int = Query(...)
):
    logger.info(f"Getting status: {user_id} {month}/{year}")
    try: 
        doc_id = f"{user_id}_{date(year, month, 1).isoformat()}"
        doc = db.collection(COLLECTIONS["status"]).document(doc_id).get()
        if doc.exists: return doc.to_dict()
        return {"user_id": user_id, "period_start": date(year, month, 1), "status": TimesheetWorkflowStatus.DRAFT}
    except Exception as e:
        logger.error(f"Error getting status: {e}")
        return {"user_id": user_id, "period_start": date(year, month, 1), "status": TimesheetWorkflowStatus.DRAFT}

@router.get("", response_model=List[TimeEntryResponse])
async def get_entries(
    user_id: str = Query(...), 
    start_date: Optional[date] = Query(None), 
    end_date: Optional[date] = Query(None)
):
    logger.info(f"Fetching entries: {user_id}")
    q = db.collection(COLLECTIONS["entries"])
    if user_id != "all": q = q.where("user_id", "==", user_id)
    if start_date: q = q.where("date", ">=", datetime.combine(start_date, datetime.min.time()))
    if end_date: q = q.where("date", "<=", datetime.combine(end_date, datetime.max.time()))
    
    res = []
    from api.core.database import firestore
    for doc in q.order_by("date", direction=firestore.Query.DESCENDING).stream():
        d = doc.to_dict(); d['id'] = doc.id
        if isinstance(d.get('date'), (datetime, date)): d['date'] = d['date'].isoformat().split('T')[0]
        res.append(d)
    return res

@router.post("", response_model=TimeEntryResponse)
async def create_entry(entry: TimeEntry):
    ref = db.collection(COLLECTIONS["entries"]).document(); d = entry.model_dump(); d['id'] = ref.id
    d['date'] = datetime.combine(entry.date, datetime.min.time()); ref.set(d); return d

@router.post("/submit-timesheet")
async def submit_timesheet(
    user_id: str = Query(...), 
    month: int = Query(...), 
    year: int = Query(...)
):
    logger.info(f"Submit timesheet: {user_id} {month}/{year}")
    await validate_timesheet_hours(user_id, month, year)
    month_start = datetime(year, month, 1); month_end = (month_start + timedelta(days=32)).replace(day=1)
    
    entries = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)\
                .where("date", ">=", month_start).where("date", "<", month_end).stream()
    batch = db.batch()
    for e in entries:
        try:
            p = db.collection(COLLECTIONS["projects"]).document(e.to_dict()['project_id']).get().to_dict()
            batch.update(db.collection(COLLECTIONS["entries"]).document(e.id), {"manager_id": p.get('manager_id'), "approval_status": ApprovalStatus.PENDING})
        except: pass
    batch.commit()
    
    doc_id = f"{user_id}_{month_start.date().isoformat()}"
    status_ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    try: existing = status_ref.get().to_dict()
    except: existing = {"user_id": user_id, "period_start": month_start}
    existing.update({"status": TimesheetWorkflowStatus.SUBMITTED, "updated_at": datetime.now(), "is_finished": True})
    status_ref.set(existing); return {"status": "submitted"}

@router.post("/sync-week")
async def sync_week(
    user_id: str = Query(...), 
    start_date: date = Query(...), 
    entries: List[Dict[str, Any]] = Body(...)
):
    logger.info(f"Sync week: {user_id} {start_date}")
    month_start = date(start_date.year, start_date.month, 1); doc_id = f"{user_id}_{month_start.isoformat()}"
    try:
        status_doc = db.collection(COLLECTIONS["status"]).document(doc_id).get().to_dict()
        if status_doc and (status_doc.get("is_locked") or status_doc.get("status") == TimesheetWorkflowStatus.APPROVED):
            raise HTTPException(status_code=403, detail="Period Locked")
    except HTTPException: raise
    except: pass
    
    batch = db.batch()
    existing = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)\
                 .where("date", ">=", datetime.combine(start_date, datetime.min.time()))\
                 .where("date", "<=", datetime.combine(start_date + timedelta(days=6), datetime.max.time())).stream()
    for doc in existing: batch.delete(db.collection(COLLECTIONS["entries"]).document(doc.id))
    
    for ed in entries:
        ref = db.collection(COLLECTIONS["entries"]).document(); ed['id'] = ref.id
        ed_date = datetime.strptime(ed['date'], '%Y-%m-%d').date() if isinstance(ed['date'], str) else ed['date']
        try:
            p = db.collection(COLLECTIONS["projects"]).document(ed['project_id']).get().to_dict()
            ed['manager_id'] = p.get('manager_id')
        except: pass
        ed['date'] = datetime.combine(ed_date, datetime.min.time()); ed['approval_status'] = ed.get('approval_status', ApprovalStatus.PENDING)
        batch.set(ref, ed)
    batch.commit(); return {"status": "synchronized"}
