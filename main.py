# ==============================================================================
# File: main.py
# Description: Modular FastAPI application for IRI Time Entry Portal.
# Author: Roo Code / Elite Python Architect
# Version: 2.2.0
# Date: 2026-04-10
# Notes: Fixed routing and database batch support for local testing.
# ==============================================================================

from fastapi import FastAPI, HTTPException, Response, Request, APIRouter, Query, Body
from fastapi.responses import HTMLResponse
from typing import List, Optional, Dict, Any
from datetime import datetime, date, timedelta
from google.cloud import firestore

from models import (
    TimeEntry, TimeEntryResponse, PROJECT_ACCOUNT_MAP,
    Company, Project, UserAssignment, TimesheetStatus,
    TimesheetWorkflowStatus, ApprovalStatus, TimesheetHistory
)
from database import db_instance as db
from excel_engine import (
    generate_internal_summary, 
    generate_customer_billing, 
    generate_team_summary,
    generate_weekly_ldh_report,
    generate_monthly_ldh_report
)

app = FastAPI(title="IRI Time Entry & Reporting Portal")

COLLECTIONS: Dict[str, str] = {
    "entries": "time_entries",
    "companies": "companies",
    "projects": "projects",
    "assignments": "user_assignments",
    "status": "timesheet_status",
    "history": "timesheet_history"
}

# --- Routers ---
admin_router = APIRouter(prefix="/admin", tags=["Admin"])
manager_router = APIRouter(prefix="/manager", tags=["Manager"])
entries_router = APIRouter(prefix="/entries", tags=["Entries"])
reports_router = APIRouter(prefix="/reports", tags=["Reports"])

# --- Workflow Helpers ---

async def update_timesheet_rollup(user_id: str, period_start: date):
    """
    Recalculate the overall timesheet status based on individual entry statuses.
    """
    month_start = datetime.combine(period_start, datetime.min.time())
    month_end = (month_start + timedelta(days=32)).replace(day=1)
    
    entries = db.collection(COLLECTIONS["entries"])\
        .where("user_id", "==", user_id)\
        .where("date", ">=", month_start)\
        .where("date", "<", month_end)\
        .stream()
    
    entry_list = [e.to_dict() for e in entries]
    if not entry_list:
        return
    
    doc_id = f"{user_id}_{period_start.isoformat()}"
    status_ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    status_doc = status_ref.get()
    
    current_status = status_doc.to_dict() if status_doc else {"status": TimesheetWorkflowStatus.DRAFT}
    
    # If it's already approved/locked by admin, don't auto-downgrade unless explicitly handled
    if current_status.get("status") == TimesheetWorkflowStatus.APPROVED:
        return

    any_rejected = any(e.get("approval_status") == ApprovalStatus.REJECTED for e in entry_list)
    all_approved = all(e.get("approval_status") == ApprovalStatus.APPROVED for e in entry_list)
    
    new_status = current_status.get("status", TimesheetWorkflowStatus.DRAFT)
    
    if any_rejected:
        new_status = TimesheetWorkflowStatus.REJECTED
    elif all_approved and new_status == TimesheetWorkflowStatus.SUBMITTED:
        new_status = TimesheetWorkflowStatus.APPROVED

    if new_status != current_status.get("status"):
        status_ref.update({
            "status": new_status,
            "updated_at": datetime.now()
        })
        # Log History
        db.collection(COLLECTIONS["history"]).document().set({
            "user_id": user_id,
            "period_start": month_start,
            "old_status": current_status.get("status"),
            "new_status": new_status,
            "changed_by": "system_rollup",
            "timestamp": datetime.now(),
            "comment": "Automatic status rollup based on entry approvals"
        })

# --- Sync Route ---

@app.post("/sync-week")
async def sync_week(user_id: str, start_date: date, entries: List[Dict[str, Any]] = Body(...)) -> Dict[str, str]:
    """
    Synchronize a week's worth of entries for a user by replacing existing ones.
    Uses database batches for atomic operation.
    """
    end_date = start_date + timedelta(days=6)
    month_start = date(start_date.year, start_date.month, 1)
    doc_id = f"{user_id}_{month_start.isoformat()}"
    
    try:
        status_doc = db.collection(COLLECTIONS["status"]).document(doc_id).get()
        if status_doc:
            data = status_doc.to_dict()
            if data.get("is_locked"):
                raise HTTPException(status_code=403, detail="Period Locked")
            if data.get("is_finished"):
                raise HTTPException(status_code=403, detail="Period Finished")
    except HTTPException as e:
        if e.status_code != 404: raise e
    except: pass

    batch = db.batch()
    existing = db.collection(COLLECTIONS["entries"])\
        .where("user_id", "==", user_id)\
        .where("date", ">=", datetime.combine(start_date, datetime.min.time()))\
        .where("date", "<=", datetime.combine(end_date, datetime.max.time()))\
        .stream()
    
    for doc in existing:
        # For both Firestore and Mock, doc has reference or we can use id
        ref = db.collection(COLLECTIONS["entries"]).document(doc.id)
        batch.delete(ref)
    
    for entry_data in entries:
        ref = db.collection(COLLECTIONS["entries"]).document()
        # Ensure date is correctly formatted for storage
        e_date = entry_data['date']
        if isinstance(e_date, str):
            e_date = datetime.strptime(e_date, '%Y-%m-%d').date()
        
        # Fetch manager_id from project if not provided
        if not entry_data.get('manager_id'):
            p_doc = db.collection(COLLECTIONS["projects"]).document(entry_data['project_id']).get()
            if p_doc:
                entry_data['manager_id'] = p_doc.to_dict().get('manager_id')

        entry_data['id'] = ref.id
        entry_data['date'] = datetime.combine(e_date, datetime.min.time())
        entry_data['approval_status'] = entry_data.get('approval_status', ApprovalStatus.PENDING)
        batch.set(ref, entry_data)
    
    batch.commit()
    return {"status": "synchronized"}

# --- Admin Routes ---

@admin_router.post("/companies", response_model=Company)
async def create_company(company: Company) -> Dict[str, Any]:
    doc_ref = db.collection(COLLECTIONS["companies"]).document()
    company_dict = company.model_dump()
    company_dict['id'] = doc_ref.id
    doc_ref.set(company_dict)
    return company_dict

@admin_router.post("/companies/{company_id}")
async def update_company(company_id: str, company: Company) -> Dict[str, str]:
    doc_ref = db.collection(COLLECTIONS["companies"]).document(company_id)
    doc_ref.set(company.model_dump())
    return {"status": "updated"}

@admin_router.get("/companies", response_model=List[Company])
async def get_companies() -> List[Dict[str, Any]]:
    docs = db.collection(COLLECTIONS["companies"]).stream()
    return [doc.to_dict() for doc in docs]

@admin_router.post("/projects", response_model=Project)
async def create_project(project: Project) -> Dict[str, Any]:
    doc_ref = db.collection(COLLECTIONS["projects"]).document()
    project_dict = project.model_dump()
    project_dict['id'] = doc_ref.id
    doc_ref.set(project_dict)
    return project_dict

@admin_router.post("/projects/{project_id}")
async def update_project(project_id: str, project: Project) -> Dict[str, str]:
    doc_ref = db.collection(COLLECTIONS["projects"]).document(project_id)
    doc_ref.set(project.model_dump())
    return {"status": "updated"}

@admin_router.get("/projects", response_model=List[Project])
async def get_projects(company_id: Optional[str] = None) -> List[Dict[str, Any]]:
    query = db.collection(COLLECTIONS["projects"])
    if company_id:
        query = query.where("company_id", "==", company_id)
    docs = query.stream()
    return [doc.to_dict() for doc in docs]

@admin_router.post("/assignments")
async def assign_user(assignment: UserAssignment) -> Dict[str, str]:
    existing = db.collection(COLLECTIONS["assignments"])\
        .where("user_id", "==", assignment.user_id)\
        .where("project_id", "==", assignment.project_id)\
        .stream()
    if list(existing):
        return {"status": "already_exists"}
    db.collection(COLLECTIONS["assignments"]).document().set(assignment.model_dump())
    return {"status": "success"}

@admin_router.get("/assignments")
async def get_all_assignments() -> List[Dict[str, Any]]:
    docs = db.collection(COLLECTIONS["assignments"]).stream()
    return [doc.to_dict() for doc in docs]

@admin_router.delete("/assignments")
async def remove_assignment(user_id: str, project_id: str) -> Dict[str, str]:
    docs = db.collection(COLLECTIONS["assignments"])\
        .where("user_id", "==", user_id)\
        .where("project_id", "==", project_id)\
        .stream()
    for doc in docs:
        db.collection(COLLECTIONS["assignments"]).document(doc.id).delete()
    return {"status": "success"}

@admin_router.get("/users")
async def get_users() -> List[Dict[str, str]]:
    return [
        {"id": "ckimmel", "name": "Chris Kimmel"},
        {"id": "alicia_guidry", "name": "Alicia Guidry"},
        {"id": "bipin_thomas", "name": "Bipin Thomas"},
        {"id": "cary_rivet", "name": "Cary Rivet"},
        {"id": "colin_baker", "name": "Colin Baker"}
    ]

@admin_router.get("/status")
async def get_all_statuses(month: int, year: int) -> List[Dict[str, Any]]:
    start = datetime(year, month, 1)
    docs = db.collection(COLLECTIONS["status"])\
        .where("period_start", "==", start)\
        .stream()
    return [doc.to_dict() for doc in docs]

@admin_router.post("/lock-timesheet")
async def lock_timesheet(status: TimesheetStatus, admin_user_id: str) -> Dict[str, str]:
    doc_id = f"{status.user_id}_{status.period_start.isoformat()}"
    doc_ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    status_dict = status.model_dump()
    status_dict['locked_at'] = datetime.now()
    status_dict['locked_by'] = admin_user_id
    status_dict['period_start'] = datetime.combine(status.period_start, datetime.min.time())
    status_dict['updated_at'] = datetime.now()
    status_dict['status'] = TimesheetWorkflowStatus.APPROVED
    doc_ref.set(status_dict)
    return {"status": "locked"}

# --- Manager Routes ---

@manager_router.get("/pending")
async def get_pending_approvals(manager_id: str) -> List[Dict[str, Any]]:
    """
    Get all entries assigned to a manager that are pending approval.
    """
    entries = db.collection(COLLECTIONS["entries"])\
        .where("manager_id", "==", manager_id)\
        .where("approval_status", "==", ApprovalStatus.PENDING)\
        .stream()
    return [{**e.to_dict(), "id": e.id} for e in entries]

@manager_router.post("/approve-entry/{entry_id}")
async def approve_entry(entry_id: str, manager_id: str) -> Dict[str, str]:
    entry_ref = db.collection(COLLECTIONS["entries"]).document(entry_id)
    entry = entry_ref.get()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    data = entry.to_dict()
    entry_ref.update({
        "approval_status": ApprovalStatus.APPROVED,
        "approved_at": datetime.now(),
        "updated_at": datetime.now()
    })
    
    # Trigger rollup
    e_date = data['date']
    if isinstance(e_date, str): e_date = datetime.fromisoformat(e_date)
    await update_timesheet_rollup(data['user_id'], date(e_date.year, e_date.month, 1))
    
    return {"status": "approved"}

@manager_router.post("/reject-entry/{entry_id}")
async def reject_entry(entry_id: str, manager_id: str, comment: str = Body(..., embed=True)) -> Dict[str, str]:
    entry_ref = db.collection(COLLECTIONS["entries"]).document(entry_id)
    entry = entry_ref.get()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    data = entry.to_dict()
    entry_ref.update({
        "approval_status": ApprovalStatus.REJECTED,
        "manager_comment": comment,
        "updated_at": datetime.now()
    })
    
    # Trigger rollup
    e_date = data['date']
    if isinstance(e_date, str): e_date = datetime.fromisoformat(e_date)
    await update_timesheet_rollup(data['user_id'], date(e_date.year, e_date.month, 1))
    
    return {"status": "rejected"}

# --- Entries Routes ---

@entries_router.get("/status")
async def get_my_status(user_id: str, month: int, year: int) -> Dict[str, Any]:
    start = datetime(year, month, 1)
    doc_id = f"{user_id}_{start.date().isoformat()}"
    try:
        doc = db.collection(COLLECTIONS["status"]).document(doc_id).get()
        if doc: return doc.to_dict()
    except: pass
    return {"user_id": user_id, "period_start": start.date(), "status": TimesheetWorkflowStatus.DRAFT, "is_finished": False, "is_locked": False}

@entries_router.post("/submit")
async def submit_timesheet(user_id: str, month: int, year: int) -> Dict[str, str]:
    start = datetime(year, month, 1)
    doc_id = f"{user_id}_{start.date().isoformat()}"
    doc_ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    
    try:
        doc = doc_ref.get()
        existing = doc.to_dict() if doc else {"user_id": user_id, "period_start": start}
        if existing.get("status") == TimesheetWorkflowStatus.APPROVED:
            raise HTTPException(status_code=403, detail="Period already approved and locked")
    except HTTPException as e: raise e
    except:
        existing = {"user_id": user_id, "period_start": start}
    
    old_status = existing.get("status", TimesheetWorkflowStatus.DRAFT)
    existing.update({
        "status": TimesheetWorkflowStatus.SUBMITTED, 
        "is_finished": True, 
        "updated_at": datetime.now(), 
        "period_start": start
    })
    doc_ref.set(existing)
    
    # Log History
    db.collection(COLLECTIONS["history"]).document().set({
        "user_id": user_id,
        "period_start": start,
        "old_status": old_status,
        "new_status": TimesheetWorkflowStatus.SUBMITTED,
        "changed_by": user_id,
        "timestamp": datetime.now(),
        "comment": "Timesheet submitted for approval"
    })
    
    return {"status": "submitted"}

@entries_router.get("", response_model=List[TimeEntryResponse])
async def get_entries(user_id: str, start_date: Optional[date] = None, end_date: Optional[date] = None) -> List[Dict[str, Any]]:
    query = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)
    if start_date:
        query = query.where("date", ">=", datetime.combine(start_date, datetime.min.time()))
    if end_date:
        query = query.where("date", "<=", datetime.combine(end_date, datetime.max.time()))
    docs = query.order_by("date", direction=firestore.Query.DESCENDING).stream()
    res = []
    for doc in docs:
        d = doc.to_dict()
        if isinstance(d.get('date'), (datetime, date)):
            if isinstance(d['date'], str): d['date'] = datetime.fromisoformat(d['date']).date()
            elif isinstance(d['date'], datetime): d['date'] = d['date'].date()
        res.append({**d, "id": doc.id})
    return res

@entries_router.post("", response_model=TimeEntryResponse)
async def create_entry(entry: TimeEntry) -> Dict[str, Any]:
    entry_dict = entry.model_dump()
    entry_dict['date'] = datetime.combine(entry.date, datetime.min.time())
    doc_ref = db.collection(COLLECTIONS["entries"]).document()
    entry_dict['id'] = doc_ref.id
    doc_ref.set(entry_dict)
    return {**entry_dict, "date": entry.date}

# --- Reports Routes ---

@reports_router.get("/internal/{user_id}/{month}/{year}")
async def get_internal_report(user_id: str, month: int, year: int) -> Response:
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    docs = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id).where("date", ">=", start_date).where("date", "<", end_date).stream()
    excel_data = generate_internal_summary([doc.to_dict() for doc in docs], month, year)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=Internal_{user_id}.xlsx"})

@reports_router.get("/weekly-ldh/{month}/{year}")
async def get_weekly_ldh_report_api(month: int, year: int) -> Response:
    start_date = datetime(year, month, 1); end_date = datetime(year+1,1,1) if month==12 else datetime(year,month+1,1)
    docs = db.collection(COLLECTIONS["entries"]).where("date",">=",start_date).where("date","<",end_date).stream()
    excel_data = generate_weekly_ldh_report([doc.to_dict() for doc in docs], start_date.date(), end_date.date())
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=LDH_Weekly.xlsx"})

@reports_router.get("/monthly-ldh/{month}/{year}")
async def get_monthly_ldh_report_api(month: int, year: int) -> Response:
    start_date = datetime(year, month, 1); end_date = datetime(year+1,1,1) if month==12 else datetime(year,month+1,1)
    docs = db.collection(COLLECTIONS["entries"]).where("date",">=",start_date).where("date","<",end_date).stream()
    excel_data = generate_monthly_ldh_report([doc.to_dict() for doc in docs], month, year)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=LDH_Monthly.xlsx"})

@reports_router.get("/customer/{user_id}/{month}/{year}")
async def get_customer_report(user_id: str, month: int, year: int) -> Response:
    start_date = datetime(year, month, 1); end_date = datetime(year+1,1,1) if month==12 else datetime(year,month+1,1)
    docs = db.collection(COLLECTIONS["entries"]).where("user_id","==",user_id).where("date",">=",start_date).where("date","<",end_date).stream()
    excel_data = generate_customer_billing([doc.to_dict() for doc in docs], month, year, user_id)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=Customer_{user_id}.xlsx"})

@reports_router.get("/team/{user_id}/{month}/{year}")
async def get_team_report(user_id: str, month: int, year: int) -> Response:
    start_date = datetime(year, month, 1); end_date = datetime(year+1,1,1) if month==12 else datetime(year,month+1,1)
    docs = db.collection(COLLECTIONS["entries"]).where("date",">=",start_date).where("date","<",end_date).stream()
    excel_data = generate_team_summary([doc.to_dict() for doc in docs], month, year)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=Team_Summary.xlsx"})

# --- Main App ---
app.include_router(admin_router)
app.include_router(manager_router)
app.include_router(entries_router)
app.include_router(reports_router)

@app.get("/", response_class=HTMLResponse)
async def read_index() -> str:
    with open("index.html", "r", encoding="utf-8") as f: return f.read()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
