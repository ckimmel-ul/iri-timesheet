# ==============================================================================
# File: api/services/timesheet_service.py
# Description: Business logic for timesheet validation and status updates.
# Author: Roo Code / Elite Python Architect
# Version: 3.0.0
# Date: 2026-04-14
# Notes: Separates business rules from API routing logic.
# ==============================================================================

from datetime import datetime, date, timedelta
from fastapi import HTTPException
from typing import List, Dict, Any, Optional

from api.core.database import db_instance as db, COLLECTIONS
from api.models.timesheet import ApprovalStatus, TimesheetWorkflowStatus

async def validate_timesheet_hours(user_id: str, month: int, year: int):
    month_start = datetime(year, month, 1)
    month_end = (month_start + timedelta(days=32)).replace(day=1)
    search_start = month_start - timedelta(days=month_start.weekday())
    search_end = month_end + timedelta(days=(6 - month_end.weekday()))
    
    docs = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id)\
             .where("date", ">=", search_start).where("date", "<=", search_end).stream()
    entries = [d.to_dict() for d in docs]
    
    curr = month_start
    total_leave_requested = 0.0
    while curr < month_end:
        if curr.weekday() < 5:
            day_entries = [e for e in entries if (isinstance(e['date'], (datetime, date)) and 
                           (e['date'].date() if hasattr(e['date'], 'date') else e['date']) == curr.date())
                           or (isinstance(e['date'], str) and e['date'].startswith(curr.date().isoformat()))]
            h = sum(e.get('hours', 0) for e in day_entries)
            for e in day_entries:
                if e.get('hours', 0) > 0 and (not e.get('description') or len(e.get('description', '').strip()) < 3):
                    raise HTTPException(status_code=400, detail=f"Missing work comments on {curr.date().isoformat()}.")
            if h < 8:
                leave_on_day = sum(e['hours'] for e in day_entries if e['category'] in ['Leave', 'Sick', 'Annual/Sick Leave', 'PTO'])
                if h < 8 and leave_on_day == 0:
                    raise HTTPException(status_code=400, detail=f"Insufficient hours on {curr.date().isoformat()}. Expected 8h.")
                total_leave_requested += leave_on_day
        curr += timedelta(days=1)

    weekly_sums = {}
    for e in entries:
        d = e['date']
        if isinstance(d, str): d = datetime.fromisoformat(d)
        elif isinstance(d, date) and not isinstance(d, datetime): d = datetime.combine(d, datetime.min.time())
        w_start = (d - timedelta(days=d.weekday())).date()
        weekly_sums[w_start] = weekly_sums.get(w_start, 0) + e.get('hours', 0)
    for w_start, total in weekly_sums.items():
        w_end = w_start + timedelta(days=6)
        if w_start < month_end.date() and w_end >= month_start.date() and total < 40:
            raise HTTPException(status_code=400, detail=f"Week of {w_start} only has {total}h. Every week must total 40h.")

    if total_leave_requested > 0:
        try:
            bal = db.collection(COLLECTIONS["balances"]).document(user_id).get().to_dict()
            if total_leave_requested > (bal.get('pto_hours', 0.0) + bal.get('sick_hours', 0.0)):
                raise HTTPException(status_code=400, detail="Insufficient leave balance.")
        except: raise HTTPException(status_code=400, detail="PTO balance record not found.")

async def check_and_update_monthly_status(user_id: str, month: int, year: int):
    start = datetime(year, month, 1); end = (start + timedelta(days=32)).replace(day=1)
    entries = [e.to_dict() for e in db.collection(COLLECTIONS["entries"])\
               .where("user_id", "==", user_id).where("date", ">=", start).where("date", "<", end).stream()]
    if not entries: return
    if all(e.get('approval_status') == ApprovalStatus.APPROVED for e in entries):
        doc_id = f"{user_id}_{start.date().isoformat()}"
        db.collection(COLLECTIONS["status"]).document(doc_id).update({"status": TimesheetWorkflowStatus.APPROVED, "updated_at": datetime.now()})
