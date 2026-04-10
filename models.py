# ==============================================================================
# File: models.py
# Description: Pydantic data models and constants for the Time Entry System.
# Author: Roo Code / Elite Python Architect
# Version: 3.0.0
# Date: 2026-04-10
# Notes: Enhanced for project-specific approvals, workflow states, and audit trails.
# ==============================================================================

from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional, List, Dict, Any
from enum import Enum

PROJECT_ACCOUNT_MAP: Dict[str, str] = {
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

class TimesheetWorkflowStatus(str, Enum):
    """
    Lifecycle states for a monthly timesheet.
    """
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    APPROVED = "Approved"
    REJECTED = "Rejected"

class ApprovalStatus(str, Enum):
    """
    Approval states for individual project-specific time entries.
    """
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"

class Company(BaseModel):
    """
    Represents a client company or organization.
    """
    id: Optional[str] = None
    name: str
    description: Optional[str] = None

class Project(BaseModel):
    """
    Represents a project or task order associated with a company.
    """
    id: Optional[str] = None
    company_id: str
    name: str
    account_code: Optional[str] = None
    task_order_number: Optional[str] = None
    program_office: Optional[str] = None # e.g., OPH, Medicaid, OAAS
    manager_id: Optional[str] = None # User ID of the project manager
    is_active: bool = True

class UserAssignment(BaseModel):
    """
    Represents the mapping of a user to a specific project.
    """
    user_id: str
    project_id: str
    role: str = "member" # member, admin, manager

class TimeEntry(BaseModel):
    """
    Represents a single billable or administrative time entry.
    """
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
    status: str = "In Progress" # Deprecated for workflow: use approval_status
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    manager_id: Optional[str] = None
    manager_comment: Optional[str] = None
    is_locked: bool = False
    locked_by: Optional[str] = None
    locked_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class TimesheetStatus(BaseModel):
    """
    Represents the lifecycle status of a user's monthly timesheet.
    """
    user_id: str
    period_start: date # First day of month
    status: TimesheetWorkflowStatus = TimesheetWorkflowStatus.DRAFT
    rejection_comment: Optional[str] = None
    is_finished: bool = False # Legacy support
    is_locked: bool = False # Legacy support
    locked_by: Optional[str] = None
    locked_at: Optional[datetime] = None
    updated_at: datetime = Field(default_factory=datetime.now)

class TimesheetHistory(BaseModel):
    """
    Audit log for timesheet status changes.
    """
    id: Optional[str] = None
    user_id: str
    period_start: date
    old_status: str
    new_status: str
    changed_by: str
    comment: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)

class TimeEntryResponse(TimeEntry):
    """
    Response model for time entry data.
    """
    pass
