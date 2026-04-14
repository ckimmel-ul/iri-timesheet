# ==============================================================================
# File: api/routers/admin.py
# Description: API endpoints for administrator system operations.
# Author: Roo Code / Elite Python Architect
# Version: 3.2.0
# Date: 2026-04-14
# Notes: Fixed is_finished flag in unlock_timesheet to correctly reflect SUBMITTED state.
# ==============================================================================

from fastapi import APIRouter, HTTPException, Query, Body
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta

from api.core.database import db_instance as db, COLLECTIONS
from api.models.timesheet import (
    Company, Project, UserAssignment, ApprovalStatus, 
    TimesheetWorkflowStatus
)

router = APIRouter(prefix="/admin", tags=["Admin"])

@router.get("/companies", response_model=List[Company])
async def get_companies(): return [doc.to_dict() for doc in db.collection(COLLECTIONS["companies"]).stream()]

@router.post("/projects", response_model=Project)
async def create_project(project: Project):
    ref = db.collection(COLLECTIONS["projects"]).document(); d = project.model_dump(); d['id'] = ref.id
    ref.set(d); return d

@router.post("/projects/{project_id}")
async def update_project(project_id: str, project: Project):
    db.collection(COLLECTIONS["projects"]).document(project_id).set(project.model_dump()); return {"status": "updated"}

@router.get("/projects", response_model=List[Project])
async def get_projects(company_id: Optional[str] = None):
    q = db.collection(COLLECTIONS["projects"])
    if company_id: q = q.where("company_id", "==", company_id)
    return [doc.to_dict() for doc in q.stream()]

@router.get("/users")
async def get_users(): return [{"id": "ckimmel", "name": "Chris Kimmel"}, {"id": "alicia_guidry", "name": "Alicia Guidry"}]

@router.get("/status")
async def get_all_statuses(month: int, year: int):
    return [doc.to_dict() for doc in db.collection(COLLECTIONS["status"]).where("period_start", "==", datetime(year, month, 1)).stream()]

@router.post("/lock-timesheet")
async def lock_timesheet(admin_user_id: str, data: Dict[str, Any] = Body(...)):
    u_id = data.get('user_id'); period_start_str = data.get('period_start')
    is_locked = data.get('is_locked', True); is_finished = data.get('is_finished', True)
    doc_id = f"{u_id}_{period_start_str}"; ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    update_data = { "user_id": u_id, "period_start": datetime.fromisoformat(period_start_str), "is_locked": is_locked, "is_finished": is_finished, "updated_at": datetime.now() }
    doc = ref.get()
    if doc.exists: ref.update(update_data)
    else: update_data["status"] = TimesheetWorkflowStatus.APPROVED; ref.set(update_data)
    return {"status": "success"}

@router.post("/unlock-timesheet")
async def unlock_timesheet(admin_user_id: str, user_id: str = Query(...), period_start: str = Query(...)):
    doc_id = f"{user_id}_{period_start}"; status_ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    
    # Reverting to SUBMITTED means it IS finished (ready for review)
    status_ref.update({ 
        "is_locked": False, 
        "is_finished": True, 
        "status": TimesheetWorkflowStatus.SUBMITTED, 
        "updated_at": datetime.now() 
    })
    
    start_date = datetime.fromisoformat(period_start); end_date = (start_date + timedelta(days=32)).replace(day=1)
    entries = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id).where("date", ">=", start_date).where("date", "<", end_date).stream()
    batch = db.batch()
    for e in entries:
        if e.to_dict().get('approval_status') == ApprovalStatus.APPROVED: batch.update(db.collection(COLLECTIONS["entries"]).document(e.id), {"approval_status": ApprovalStatus.PENDING})
    batch.commit(); return {"status": "success"}

@router.post("/assignments")
async def assign_user(assignment: UserAssignment):
    db.collection(COLLECTIONS["assignments"]).document().set(assignment.model_dump()); return {"status": "success"}

@router.get("/assignments")
async def get_all_assignments(): return [doc.to_dict() for doc in db.collection(COLLECTIONS["assignments"]).stream()]
