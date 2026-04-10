from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional, List

PROJECT_ACCOUNT_MAP = {
    "GCP Support": "2303x",
    "ACT 421 Submission Form ": "2303x",
    "Care Connect": "2303x",
    "Data Analysis": "2303x",
    "Decision Support System Module": "2303x",
    "DOJ PASRR Tracking": "2303x",
    "EED": "2303x",
    "EHR Support": "2303x",
    "General DBA Maintenance": "2303x",
    "Health Standard Systems Support (HSS)": "2303x",
    "LAHIDD": "2303x",
    "LDH Admin": "2303x",
    "LDH Fiscal Support": "2303x",
    "LDH Fiscal Support - COBOL": "2303x",
    "LDH Training": "2303x",
    "LDH Water Grade Portal": "2303x",
    "Medicaid Eligibility Systems Support": "2303x",
    "Medicaid Quality Dashboard": "2303x",
    "OPTS": "2303x",
    "OPH Data Modernization Initiative": "2303x",
    "Pharmacy Rebate Maintenance": "2303x",
    "Pinecrest System Support": "2303x",
    "PIP": "2303x",
    "PSH Application": "2303x",
    "SAS": "2303x",
    "STARLIMS Support": "2303x",
    "Administrative": "Administrative",
    "Leave": "Annual/Sick Leave",
    "Development": "2305",
    "Data Migration/MDW Query": "23073"
}

class Company(BaseModel):
    id: Optional[str] = None
    name: str
    description: Optional[str] = None

class Project(BaseModel):
    id: Optional[str] = None
    company_id: str
    name: str
    account_code: Optional[str] = None
    task_order_number: Optional[str] = None
    program_office: Optional[str] = None # e.g., OPH, Medicaid, OAAS
    is_active: bool = True

class UserAssignment(BaseModel):
    user_id: str
    project_id: str
    role: str = "member" # member, admin

class TimeEntry(BaseModel):
    id: Optional[str] = None
    user_id: str
    user_display_name: str
    date: date
    project_id: str
    project_name: str
    company_id: str
    company_name: str
    account_code: Optional[str] = None
    task_order_number: Optional[str] = None
    program_office: Optional[str] = None
    category: str
    ticket_number: Optional[str] = None
    description: str = Field(..., max_length=500)
    hours: float
    status: str = "In Progress" # In Progress, Completed
    is_locked: bool = False
    locked_by: Optional[str] = None
    locked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class TimesheetStatus(BaseModel):
    user_id: str
    period_start: date # First day of month
    is_finished: bool = False # Set by staff
    is_locked: bool = False # Set by admin
    locked_by: Optional[str] = None
    locked_at: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=datetime.now)

class TimeEntryResponse(TimeEntry):
    pass
