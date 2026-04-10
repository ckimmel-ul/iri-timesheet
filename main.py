# ==============================================================================
# File: main.py
# Description: Modular FastAPI application for IRI Time Entry Portal.
# Author: Roo Code / Elite Python Architect
# Version: 2.0.0
# Date: 2026-04-10
# Notes: Refactored into clean routes and service patterns.
# ==============================================================================

from fastapi import FastAPI, HTTPException, Response, Request, APIRouter
from fastapi.responses import HTMLResponse
from typing import List, Optional, Dict, Any
from datetime import datetime, date
from google.cloud import firestore

from models import (
    TimeEntry, TimeEntryResponse, PROJECT_ACCOUNT_MAP,
    Company, Project, UserAssignment, TimesheetStatus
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
    "status": "timesheet_status"
}

# --- Routers ---
admin_router = APIRouter(prefix="/admin", tags=["Admin"])
entries_router = APIRouter(prefix="/entries", tags=["Entries"])
reports_router = APIRouter(prefix="/reports", tags=["Reports"])

# --- Admin Routes ---

@admin_router.post("/companies", response_model=Company)
async def create_company(company: Company) -> Dict[str, Any]:
    """
    Create a new company record in the database.
    """
    doc_ref = db.collection(COLLECTIONS["companies"]).document()
    company_dict = company.model_dump()
    company_dict['id'] = doc_ref.id
    doc_ref.set(company_dict)
    return company_dict

@admin_router.post("/companies/{company_id}")
async def update_company(company_id: str, company: Company) -> Dict[str, str]:
    """
    Update an existing company record.
    """
    doc_ref = db.collection(COLLECTIONS["companies"]).document(company_id)
    doc_ref.set(company.model_dump())
    return {"status": "updated"}

@admin_router.get("/companies", response_model=List[Company])
async def get_companies() -> List[Dict[str, Any]]:
    """
    Retrieve all companies.
    """
    docs = db.collection(COLLECTIONS["companies"]).stream()
    return [doc.to_dict() for doc in docs]

@admin_router.post("/projects", response_model=Project)
async def create_project(project: Project) -> Dict[str, Any]:
    """
    Create a new project record.
    """
    doc_ref = db.collection(COLLECTIONS["projects"]).document()
    project_dict = project.model_dump()
    project_dict['id'] = doc_ref.id
    doc_ref.set(project_dict)
    return project_dict

@admin_router.post("/projects/{project_id}")
async def update_project(project_id: str, project: Project) -> Dict[str, str]:
    """
    Update an existing project record.
    """
    doc_ref = db.collection(COLLECTIONS["projects"]).document(project_id)
    doc_ref.set(project.model_dump())
    return {"status": "updated"}

@admin_router.get("/projects", response_model=List[Project])
async def get_projects(company_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieve all projects, optionally filtered by company.
    """
    query = db.collection(COLLECTIONS["projects"])
    if company_id:
        query = query.where("company_id", "==", company_id)
    docs = query.stream()
    return [doc.to_dict() for doc in docs]

@admin_router.post("/assignments")
async def assign_user(assignment: UserAssignment) -> Dict[str, str]:
    """
    Assign a user to a specific project.
    """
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
    """
    Retrieve all user-to-project assignments.
    """
    docs = db.collection(COLLECTIONS["assignments"]).stream()
    return [doc.to_dict() for doc in docs]

@admin_router.delete("/assignments")
async def remove_assignment(user_id: str, project_id: str) -> Dict[str, str]:
    """
    Remove a user assignment from a project.
    """
    docs = db.collection(COLLECTIONS["assignments"])\
        .where("user_id", "==", user_id)\
        .where("project_id", "==", project_id)\
        .stream()
    for doc in docs:
        db.collection(COLLECTIONS["assignments"]).document(doc.id).delete()
    return {"status": "success"}

@admin_router.get("/users")
async def get_users() -> List[Dict[str, str]]:
    """
    Retrieve a list of system users.
    """
    return [
        {"id": "ckimmel", "name": "Chris Kimmel"},
        {"id": "alicia_guidry", "name": "Alicia Guidry"},
        {"id": "bipin_thomas", "name": "Bipin Thomas"},
        {"id": "cary_rivet", "name": "Cary Rivet"},
        {"id": "colin_baker", "name": "Colin Baker"}
    ]

@admin_router.get("/status")
async def get_all_statuses(month: int, year: int) -> List[Dict[str, Any]]:
    """
    Retrieve timesheet completion status for all users for a given month.
    """
    start = datetime(year, month, 1)
    docs = db.collection(COLLECTIONS["status"])\
        .where("period_start", "==", start)\
        .stream()
    return [doc.to_dict() for doc in docs]

@admin_router.post("/lock-timesheet")
async def lock_timesheet(status: TimesheetStatus, admin_user_id: str) -> Dict[str, str]:
    """
    Administratively lock a timesheet period for a user.
    """
    doc_id = f"{status.user_id}_{status.period_start.isoformat()}"
    doc_ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    
    status_dict = status.model_dump()
    status_dict['locked_at'] = datetime.now()
    status_dict['locked_by'] = admin_user_id
    status_dict['period_start'] = datetime.combine(status.period_start, datetime.min.time())
    status_dict['updated_at'] = datetime.now()
    
    doc_ref.set(status_dict)
    return {"status": "locked"}

# --- Entries Routes ---

@entries_router.get("/status")
async def get_my_status(user_id: str, month: int, year: int) -> Dict[str, Any]:
    """
    Get the status of the current user's timesheet for the specified period.
    """
    start = datetime(year, month, 1)
    doc_id = f"{user_id}_{start.date().isoformat()}"
    try:
        doc = db.collection(COLLECTIONS["status"]).document(doc_id).get()
        return doc.to_dict()
    except Exception:
        return {"user_id": user_id, "period_start": start.date(), "is_finished": False, "is_locked": False}

@entries_router.post("/finish")
async def finish_timesheet(user_id: str, month: int, year: int, finished: bool) -> Dict[str, str]:
    """
    Mark a user's timesheet as finished and ready for review.
    """
    start = datetime(year, month, 1)
    doc_id = f"{user_id}_{start.date().isoformat()}"
    doc_ref = db.collection(COLLECTIONS["status"]).document(doc_id)
    
    try:
        existing = doc_ref.get().to_dict()
        if existing.get("is_locked"):
            raise HTTPException(status_code=403, detail="Period Locked by Admin")
    except Exception:
        existing = {"user_id": user_id, "period_start": start}

    existing.update({
        "is_finished": finished,
        "updated_at": datetime.now(),
        "period_start": start
    })
    doc_ref.set(existing)
    return {"status": "updated"}

@entries_router.post("", response_model=TimeEntryResponse)
async def create_entry(entry: TimeEntry) -> Dict[str, Any]:
    """
    Log a new time entry for a user.
    """
    month_start = date(entry.date.year, entry.date.month, 1)
    lock_query = db.collection(COLLECTIONS["status"])\
        .where("user_id", "==", entry.user_id)\
        .where("period_start", "==", datetime.combine(month_start, datetime.min.time()))\
        .stream()
    for doc in lock_query:
        data = doc.to_dict()
        if data.get("is_locked"):
            raise HTTPException(status_code=403, detail="Period Locked by Admin")
        if data.get("is_finished"):
            raise HTTPException(status_code=403, detail="Period marked as Finished. Un-finish to edit.")

    entry_dict = entry.model_dump()
    entry_dict['date'] = datetime.combine(entry.date, datetime.min.time())
    doc_ref = db.collection(COLLECTIONS["entries"]).document()
    entry_dict['id'] = doc_ref.id
    doc_ref.set(entry_dict)
    return {**entry_dict, "date": entry.date}

@entries_router.get("", response_model=List[TimeEntryResponse])
async def get_entries(user_id: str, start_date: Optional[date] = None, end_date: Optional[date] = None) -> List[Dict[str, Any]]:
    """
    Retrieve time entries for a user within a date range.
    """
    query = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)
    if start_date:
        query = query.where("date", ">=", datetime.combine(start_date, datetime.min.time()))
    if end_date:
        query = query.where("date", "<=", datetime.combine(end_date, datetime.max.time()))
    docs = query.order_by("date", direction=firestore.Query.DESCENDING).stream()
    
    entries = []
    for doc in docs:
        d = doc.to_dict()
        if isinstance(d['date'], datetime):
            d['date'] = d['date'].date()
        entries.append({**d, "id": doc.id})
    return entries

# --- Reports Routes ---

@reports_router.get("/internal/{user_id}/{month}/{year}")
async def get_internal_report(user_id: str, month: int, year: int) -> Response:
    """
    Download the internal summary report for a user.
    """
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    docs = db.collection(COLLECTIONS["entries"])\
        .where("user_id", "==", user_id)\
        .where("date", ">=", start_date)\
        .where("date", "<", end_date)\
        .stream()
    entries = [doc.to_dict() for doc in docs]
    excel_data = generate_internal_summary(entries, month, year)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=Internal_{user_id}.xlsx"})

@reports_router.get("/weekly-ldh/{month}/{year}")
async def get_weekly_ldh_report_api(month: int, year: int) -> Response:
    """
    Download the LDH-specific weekly narrative report.
    """
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    docs = db.collection(COLLECTIONS["entries"]).where("date", ">=", start_date).where("date", "<", end_date).stream()
    excel_data = generate_weekly_ldh_report([doc.to_dict() for doc in docs], start_date.date(), end_date.date())
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=LDH_Weekly.xlsx"})

@reports_router.get("/monthly-ldh/{month}/{year}")
async def get_monthly_ldh_report_api(month: int, year: int) -> Response:
    """
    Download the LDH-specific monthly status report.
    """
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    docs = db.collection(COLLECTIONS["entries"]).where("date", ">=", start_date).where("date", "<", end_date).stream()
    excel_data = generate_monthly_ldh_report([doc.to_dict() for doc in docs], month, year)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=LDH_Monthly.xlsx"})

@reports_router.get("/customer/{user_id}/{month}/{year}")
async def get_customer_report(user_id: str, month: int, year: int) -> Response:
    """
    Download the customer billing report for a specific user.
    """
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    docs = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id).where("date", ">=", start_date).where("date", "<", end_date).stream()
    entries = [doc.to_dict() for doc in docs]
    excel_data = generate_customer_billing(entries, month, year, user_id)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=Customer_{user_id}.xlsx"})

@reports_router.get("/team/{user_id}/{month}/{year}")
async def get_team_report(user_id: str, month: int, year: int) -> Response:
    """
    Download the team-wide summary report.
    """
    start_date = datetime(year, month, 1)
    end_date = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    docs = db.collection(COLLECTIONS["entries"]).where("date", ">=", start_date).where("date", "<", end_date).stream()
    excel_data = generate_team_summary([doc.to_dict() for doc in docs], month, year)
    return Response(content=excel_data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=Team_Summary.xlsx"})

# --- Main App ---

app.include_router(admin_router)
app.include_router(entries_router)
app.include_router(reports_router)

@app.get("/", response_class=HTMLResponse)
async def read_index() -> str:
    """
    Serve the frontend SPA.
    """
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
