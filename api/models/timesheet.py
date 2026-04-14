# ==============================================================================
# File: api/models/timesheet.py
# Description: Refactored Pydantic models for the Time Entry System.
# Author: Roo Code / Elite Python Architect
# Version: 3.0.0
# Date: 2026-04-14
# Notes: Domain models for companies, projects, and entries.
# ==============================================================================

from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional, List, Dict, Any
from enum import Enum

PROJECT_ACCOUNT_MAP: Dict[str, str] = {
    "Administrative": "Administrative",
    "Leave": "Annual/Sick Leave",
    "Development": "2305",
    "Data Migration/MDW Query": "23073"
}

class TimesheetWorkflowStatus(str, Enum):
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    APPROVED = "Approved"
    REJECTED = "Rejected"

class ApprovalStatus(str, Enum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"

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
    program_office: Optional[str] = None
    manager_id: Optional[str] = None
    is_active: bool = True

class UserAssignment(BaseModel):
    user_id: str
    project_id: str
    role: str = "member"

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
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    manager_id: Optional[str] = None
    manager_comment: Optional[str] = None
    is_locked: bool = False
    approved_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class TimesheetStatus(BaseModel):
    user_id: str
    period_start: date
    status: TimesheetWorkflowStatus = TimesheetWorkflowStatus.DRAFT
    rejection_comment: Optional[str] = None
    is_finished: bool = False
    is_locked: bool = False
    updated_at: datetime = Field(default_factory=datetime.now)

class UserBalance(BaseModel):
    user_id: str
    pto_hours: float = 0.0
    sick_hours: float = 0.0
    updated_at: datetime = Field(default_factory=datetime.now)

class TimeEntryResponse(TimeEntry): pass
