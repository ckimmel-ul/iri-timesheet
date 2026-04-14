# ==============================================================================
# File: api/routers/manager.py
# Description: API endpoints for manager approval workflows.
# Author: Roo Code / Elite Python Architect
# Version: 3.2.0
# Date: 2026-04-14
# Notes: Explicit Query parameter definitions to avoid routing ambiguity.
# ==============================================================================

import logging
from fastapi import APIRouter, HTTPException, Query, Body
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta

from api.core.database import db_instance as db, COLLECTIONS
from api.models.timesheet import ApprovalStatus, TimesheetWorkflowStatus
from api.services.timesheet_service import check_and_update_monthly_status

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/manager", tags=["Manager"])

@router.get("/pending")
async def get_pending_timesheets(manager_id: str = Query(...)):
    logger.info(f"Fetching pending for manager: {manager_id}")
    docs = db.collection(COLLECTIONS["entries"])\
        .where("manager_id", "==", manager_id)\
        .where("approval_status", "==", ApprovalStatus.PENDING)\
        .stream()
    
    groups = {}
    for d in docs:
        data = d.to_dict()
        u_id = data['user_id']; u_name = data.get('user_display_name', u_id)
        p_id = data['project_id']; p_name = data.get('project_name', p_id)
        date_obj = data['date']
        if isinstance(date_obj, str): date_obj = datetime.fromisoformat(date_obj)
        m_key = f"{date_obj.year}-{date_obj.month}"
        m_label = date_obj.strftime("%B %Y")
        
        key = f"{u_id}|{m_key}|{p_id}"
        if key not in groups:
            groups[key] = {
                "user_id": u_id, "user_name": u_name, "project_id": p_id, "project_name": p_name,
                "month": date_obj.month, "year": date_obj.year, "period_label": m_label,
                "total_hours": 0, "segment_count": 0
            }
        groups[key]["total_hours"] += data['hours']
        groups[key]["segment_count"] += 1
    return list(groups.values())

@router.get("/timesheet-details")
async def get_timesheet_details(
    user_id: str = Query(...), 
    month: int = Query(...), 
    year: int = Query(...), 
    project_id: Optional[str] = Query(None)
):
    start_date = datetime(year, month, 1); end_date = (start_date + timedelta(days=32)).replace(day=1)
    query = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)\
              .where("date", ">=", start_date).where("date", "<", end_date)
    if project_id: query = query.where("project_id", "==", project_id)
    res = []
    for e in query.stream():
        d = e.to_dict(); d['id'] = e.id
        if isinstance(d.get('date'), (datetime, date)): d['date'] = d['date'].isoformat().split('T')[0]
        res.append(d)
    return res

@router.post("/approve-project-month")
async def approve_project_month(
    user_id: str = Query(...), 
    project_id: str = Query(...), 
    manager_id: str = Query(...), 
    month: Optional[int] = Query(None), 
    year: Optional[int] = Query(None)
):
    logger.info(f"Approve request: user={user_id}, project={project_id}")
    query = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)\
                .where("project_id", "==", project_id)\
                .where("approval_status", "in", [ApprovalStatus.PENDING, ApprovalStatus.REJECTED])
    if month and year:
        start_date = datetime(year, month, 1); end_date = (start_date + timedelta(days=32)).replace(day=1)
        query = query.where("date", ">=", start_date).where("date", "<", end_date)
    
    entries = list(query.stream())
    if not entries: 
        logger.warning(f"No entries found for approval: {user_id} {project_id}")
        return {"status": "no_entries"}
    
    batch = db.batch()
    touched_months = set()
    for e in entries:
        d = e.to_dict()['date']
        if isinstance(d, str): d = datetime.fromisoformat(d)
        touched_months.add((d.year, d.month))
        batch.update(db.collection(COLLECTIONS["entries"]).document(e.id), {"approval_status": ApprovalStatus.APPROVED, "approved_at": datetime.now()})
    batch.commit()
    for y, m in touched_months: await check_and_update_monthly_status(user_id, m, y)
    return {"status": "success"}

@router.post("/reject-project-month")
async def reject_project_month(
    user_id: str = Query(...), 
    project_id: str = Query(...), 
    manager_id: str = Query(...), 
    month: Optional[int] = Query(None), 
    year: Optional[int] = Query(None), 
    comment: str = Body(..., embed=True)
):
    logger.info(f"Reject request: user={user_id}, project={project_id}")
    query = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)\
                .where("project_id", "==", project_id)\
                .where("approval_status", "in", [ApprovalStatus.PENDING, ApprovalStatus.APPROVED])
    if month and year:
        start_date = datetime(year, month, 1); end_date = (start_date + timedelta(days=32)).replace(day=1)
        query = query.where("date", ">=", start_date).where("date", "<", end_date)
    
    entries = list(query.stream())
    if not entries: 
        logger.warning(f"No entries found for rejection: {user_id} {project_id}")
        return {"status": "no_entries"}
    
    batch = db.batch()
    touched_months = set()
    for e in entries:
        d = e.to_dict()['date']
        if isinstance(d, str): d = datetime.fromisoformat(d)
        touched_months.add((d.year, d.month))
        batch.update(db.collection(COLLECTIONS["entries"]).document(e.id), {"approval_status": ApprovalStatus.REJECTED, "manager_comment": comment})
    batch.commit()
    for y, m in touched_months:
        start_date = datetime(y, m, 1)
        db.collection(COLLECTIONS["status"]).document(f"{user_id}_{start_date.date().isoformat()}").update({"status": TimesheetWorkflowStatus.REJECTED, "rejection_comment": f"Project {project_id} rejected: {comment}", "is_finished": False, "updated_at": datetime.now()})
    return {"status": "success"}
