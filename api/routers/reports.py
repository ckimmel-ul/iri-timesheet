# ==============================================================================
# File: api/routers/reports.py
# Description: API endpoints for Excel report generation.
# Author: Roo Code / Elite Python Architect
# Version: 3.0.0
# Date: 2026-04-14
# Notes: Connects the Excel engine to the API router.
# ==============================================================================

from fastapi import APIRouter, HTTPException, Response
from datetime import date
from typing import Optional

from api.core.database import db_instance as db, COLLECTIONS
from excel_engine import (
    generate_internal_summary, 
    generate_customer_billing, 
    generate_weekly_ldh_report, 
    generate_monthly_ldh_report
)

router = APIRouter(prefix="/reports", tags=["Reports"])

@router.get("/internal/{user_id}/{month}/{year}")
async def get_internal_report(user_id: str, month: int, year: int):
    # This is a simplified fetch; real implementation might need more filters
    docs = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id).stream()
    entries = [d.to_dict() for d in docs]
    content = generate_internal_summary(entries, month, year)
    return Response(content=content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=Internal_Summary_{user_id}_{month}_{year}.xlsx"})

@router.get("/customer/{user_id}/{month}/{year}")
async def get_customer_report(user_id: str, month: int, year: int):
    docs = db.collection(COLLECTIONS["entries"]).where("user_id", "==", user_id).stream()
    entries = [d.to_dict() for d in docs]
    content = generate_customer_billing(entries, month, year, user_id)
    return Response(content=content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=Customer_Billing_{user_id}_{month}_{year}.xlsx"})
