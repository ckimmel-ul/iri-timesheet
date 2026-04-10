# ==============================================================================
# File: excel_engine.py
# Description: Excel generation and extraction engine for reports and data import.
# Author: Roo Code / Elite Python Architect
# Version: 2.0.0
# Date: 2026-04-10
# Notes: Uses pandas and xlsxwriter for complex Excel formatting.
# ==============================================================================

import pandas as pd
import xlsxwriter
import io
from datetime import datetime, date
import calendar
import os
from typing import List, Dict, Any, Optional

def generate_internal_summary(entries: List[Dict[str, Any]], month: int, year: int) -> bytes:
    """
    Generate the internal summary Excel report with monthly effort distribution.
    """
    output = io.BytesIO()
    month_short = calendar.month_name[month][:3]
    year_short = str(year)[2:]
    sheet_name = f"{month_short}'{year_short}"
    
    num_days = calendar.monthrange(year, month)[1]
    
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    worksheet = workbook.add_worksheet(sheet_name)
    
    # Precise formats
    header_format = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter', 'font_size': 9, 'bg_color': '#D9D9D9'})
    admin_header_format = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#BDD7EE', 'font_size': 9})
    funded_header_format = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#C6E0B4', 'font_size': 9})
    subtotal_format = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#F2F2F2', 'font_size': 9, 'align': 'center'})
    cell_format = workbook.add_format({'border': 1, 'font_size': 9, 'align': 'center'})
    project_cell_format = workbook.add_format({'border': 1, 'font_size': 9, 'align': 'left'})
    effort_format = workbook.add_format({'border': 1, 'font_size': 9, 'align': 'center', 'num_format': '0.0%'})

    # Row 0 Headers
    worksheet.write(0, 0, "Acct", header_format)
    worksheet.write(0, 1, "Project/Activity", header_format)
    worksheet.write(0, 2, "", header_format) # Column C is empty/hidden
    for d in range(1, 32): # Always 31 days
        worksheet.write(0, 3 + (d-1), f"{month}/{d}", header_format)
    
    worksheet.write(0, 34, "Total", header_format)
    worksheet.write(0, 35, "", header_format) # Spacer
    worksheet.write(0, 36, "Adjust", header_format)
    worksheet.write(0, 37, "#Hrs", header_format)
    worksheet.write(0, 38, "%Effort", header_format)

    df = pd.DataFrame(entries)
    if not df.empty:
        df['day'] = pd.to_datetime(df['date']).dt.day
        total_hours_all = df['hours'].sum()
    else:
        total_hours_all = 0

    groups = [
        {"name": "Administrative", "color": "#BDD7EE", "projects": ["Administrative", "Leave", "Holiday/University Closure"]},
        {"name": "Other/Unfunded Activity", "color": "#BDD7EE", "projects": ["AHeAD"]},
        {"name": "Funded Grants/Projects", "color": "#C6E0B4", "projects": []}
    ]
    
    entries_by_group = {g['name']: [] for g in groups}
    if not df.empty:
        for (acct, proj), group in df.groupby(['account_code', 'project_name']):
            found = False
            for g in groups[:-1]:
                if proj in g['projects'] or acct in g['projects']:
                    entries_by_group[g['name']].append(((acct, proj), group))
                    found = True
                    break
            if not found:
                entries_by_group["Funded Grants/Projects"].append(((acct, proj), group))

    row = 1
    grand_total_days = [0.0] * 31
    
    for g in groups:
        # Group Header
        header_fmt = admin_header_format if g['color'] == "#BDD7EE" else funded_header_format
        worksheet.merge_range(row, 0, row, 38, g['name'], header_fmt)
        row += 1
        
        group_total_days = [0.0] * 31
        group_total_hours = 0.0
        
        for (acct, proj), task_group in entries_by_group[g['name']]:
            worksheet.write(row, 0, acct, cell_format)
            worksheet.write(row, 1, proj, project_cell_format)
            worksheet.write(row, 2, "", cell_format)
            
            task_total = 0.0
            for d in range(1, 32):
                h = 0.0
                if d <= num_days:
                    h = float(task_group[task_group['day'] == d]['hours'].sum())
                worksheet.write(row, 3 + (d-1), h if h > 0 else "", cell_format)
                task_total += h
                group_total_days[d-1] += h
                grand_total_days[d-1] += h
            
            worksheet.write(row, 34, task_total, cell_format)
            row += 1
            group_total_hours += task_total
            
        # Sub Total Row
        worksheet.write(row, 1, "Sub Total", subtotal_format)
        for d in range(31):
            worksheet.write(row, 3 + d, group_total_days[d], subtotal_format)
        worksheet.write(row, 34, group_total_hours, subtotal_format)
        
        # Subtotal side stats
        worksheet.write(row, 37, group_total_hours, subtotal_format)
        effort = (group_total_hours / total_hours_all) if total_hours_all > 0 else 0
        worksheet.write(row, 38, effort, effort_format)
        
        row += 1

    # Total Hours Row
    worksheet.write(row, 1, "Total Hours", header_format)
    for d in range(31):
        worksheet.write(row, 3 + d, grand_total_days[d], header_format)
    worksheet.write(row, 34, total_hours_all, header_format)
    worksheet.write(row, 37, total_hours_all, header_format)
    worksheet.write(row, 38, 1.0, effort_format)
            
    workbook.close()
    output.seek(0)
    return output.getvalue()

def generate_customer_billing(entries: List[Dict[str, Any]], month: int, year: int, user_display_name: str) -> bytes:
    """
    Generate the weekly customer billing sheets based on a specific template structure.
    """
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    
    PROJECT_LIST = [
        'ACT 421 Submission Form ', 'Care Connect', 'Data Analysis', 'Decision Support System Module', 
        'DOJ PASRR Tracking', 'EED', 'EHR Support', 'GCP Support', 'General DBA Maintenance', 
        'Health Standard Systems Support (HSS)', 'LAHIDD', 'LDH Admin', 'LDH Fiscal Support', 
        'LDH Fiscal Support - COBOL', 'LDH Training', 'LDH Water Grade Portal', 
        'Medicaid Eligibility Systems Support', 'Medicaid Quality Dashboard', 'OPTS', 
        'OPH Data Modernization Initiative', 'Pharmacy Rebate Maintenance', 'Pinecrest System Support', 
        'PIP', 'PSH Application', 'SAS', 'STARLIMS Support'
    ]

    df = pd.DataFrame(entries)
    if df.empty:
        worksheet = workbook.add_worksheet("No Data")
        workbook.close()
        return output.getvalue()
    
    df['date'] = pd.to_datetime(df['date'])
    
    def get_start_of_week(dt: datetime) -> datetime:
        offset = (dt.weekday() + 2) % 7
        return dt - pd.Timedelta(days=offset)

    df['week_start'] = df['date'].apply(get_start_of_week)
    
    # Formats
    main_header_fmt = workbook.add_format({'bold': True, 'bg_color': '#375623', 'font_color': 'white', 'border': 1, 'font_size': 9, 'align': 'center', 'valign': 'vcenter'})
    day_header_fmt = workbook.add_format({'bold': True, 'bg_color': '#A9D08E', 'border': 1, 'font_size': 8, 'align': 'center'})
    cell_fmt = workbook.add_format({'border': 1, 'font_size': 9})
    hour_cell_fmt = workbook.add_format({'border': 1, 'font_size': 9, 'num_format': '0.00', 'align': 'center'})
    date_header_fmt = workbook.add_format({'border': 1, 'bg_color': '#A9D08E', 'num_format': 'm/d/yyyy', 'font_size': 8, 'align': 'center'})
    total_label_fmt = workbook.add_format({'bold': True, 'align': 'right', 'font_size': 9})
    total_val_fmt = workbook.add_format({'bold': True, 'border': 1, 'num_format': '0.00', 'align': 'center', 'font_size': 9})

    for week_start, week_group in df.groupby('week_start'):
        week_end = week_start + pd.Timedelta(days=6)
        sheet_name = f"{week_start.strftime('%m.%d.%Y')}-{week_end.strftime('%m.%d.%Y')}"
        worksheet = workbook.add_worksheet(sheet_name)
        
        # Set column widths
        worksheet.set_column('A:A', 25)
        worksheet.set_column('B:B', 10)
        worksheet.set_column('C:C', 20)
        worksheet.set_column('D:D', 40)
        worksheet.set_column('E:L', 8)
        worksheet.set_column('M:M', 2)
        worksheet.set_column('N:N', 30)
        worksheet.set_column('O:V', 8)

        # Left Section Headers (A-L)
        worksheet.write(1, 0, "Project (Select from dropdown)", main_header_fmt)
        worksheet.write(1, 1, "Ticket", main_header_fmt)
        worksheet.write(1, 2, "Category (Select from dropdown)", main_header_fmt)
        worksheet.write(1, 3, "Description of Activity", main_header_fmt)
        
        days_of_week = ['Saturday', 'Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        for i, day in enumerate(days_of_week):
            worksheet.write(0, 4 + i, day, day_header_fmt)
            day_date = week_start + pd.Timedelta(days=i)
            worksheet.write(1, 4 + i, day_date, date_header_fmt)
        worksheet.write(1, 11, "Total", main_header_fmt)

        # Right Section Headers (N-V)
        worksheet.write(1, 13, "Project", main_header_fmt)
        for i, day in enumerate(days_of_week):
            worksheet.write(0, 14 + i, day, day_header_fmt)
            day_date = week_start + pd.Timedelta(days=i)
            worksheet.write(1, 14 + i, day_date, date_header_fmt)
        worksheet.write(1, 21, "Total", main_header_fmt)

        # Fill Left Section (Data starts row 2)
        row = 2
        for (proj, tick, cat, desc), task_group in week_group.groupby(['project_name', 'ticket_number', 'category', 'description'], dropna=False):
            worksheet.write(row, 0, proj, cell_fmt)
            worksheet.write(row, 1, tick if pd.notnull(tick) else "", cell_fmt)
            worksheet.write(row, 2, cat, cell_fmt)
            worksheet.write(row, 3, desc, cell_fmt)
            
            for i in range(7):
                day_date = week_start + pd.Timedelta(days=i)
                h = float(task_group[task_group['date'] == day_date]['hours'].sum())
                worksheet.write(row, 4 + i, h if h > 0 else 0.00, hour_cell_fmt)
            
            # Row total formula (E-K)
            worksheet.write_formula(row, 11, f'=SUM(E{row+1}:K{row+1})', total_val_fmt)
            row += 1
        
        # Bottom Hour Totals (Left)
        worksheet.write(26, 3, "Hour Totals", total_label_fmt)
        for i in range(4, 12):
            col_letter = chr(65 + i)
            worksheet.write_formula(26, i, f'=SUM({col_letter}3:{col_letter}26)', total_val_fmt)

        # Right Section: All Projects Summary (N-V)
        for i, proj in enumerate(PROJECT_LIST):
            r = 2 + i
            worksheet.write(r, 13, proj, cell_fmt)
            for j in range(7):
                col_h = chr(65 + 4 + j)
                formula = f'=SUMIF($A$3:$A$26, $N{r+1}, ${col_h}$3:${col_h}$26)'
                worksheet.write_formula(r, 14 + j, formula, hour_cell_fmt)
            
            # Row total for summary (O-U)
            worksheet.write_formula(r, 21, f'=SUM(O{r+1}:U{r+1})', total_val_fmt)
        
        # Bottom Total (Right)
        worksheet.write(28, 13, "Total", total_label_fmt)
        for i in range(14, 22):
            col_letter = 'O' if i == 14 else 'P' if i == 15 else 'Q' if i == 16 else 'R' if i == 17 else 'S' if i == 18 else 'T' if i == 19 else 'U' if i == 20 else 'V'
            worksheet.write_formula(28, i, f'=SUM({col_letter}3:{col_letter}28)', total_val_fmt)

    workbook.close()
    output.seek(0)
    return output.getvalue()

def generate_team_summary(entries: List[Dict[str, Any]], month: int, year: int) -> bytes:
    """
    Generate a summary of hours by project and team member for a given month.
    """
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    month_name = calendar.month_name[month]
    worksheet = workbook.add_worksheet(f"Team Summary {month_name}")
    
    # Formats
    header_fmt = workbook.add_format({'bold': True, 'bg_color': '#4472C4', 'font_color': 'white', 'border': 1, 'align': 'center'})
    cell_fmt = workbook.add_format({'border': 1, 'align': 'center'})
    total_fmt = workbook.add_format({'bold': True, 'bg_color': '#D9D9D9', 'border': 1, 'align': 'center'})
    project_cell_fmt = workbook.add_format({'border': 1, 'align': 'left'})

    df = pd.DataFrame(entries)
    if df.empty:
        worksheet.write(0, 0, "No data found for this period.")
        workbook.close()
        return output.getvalue()

    # Aggregate by Project and User Display Name
    summary = df.groupby(['project_name', 'user_display_name'])['hours'].sum().unstack(fill_value=0)
    summary['Grand Total'] = summary.sum(axis=1)

    # Headers
    worksheet.write(0, 0, "Project Name", header_fmt)
    users = summary.columns.tolist()
    for i, user in enumerate(users):
        worksheet.write(0, i + 1, user, header_fmt)

    # Data
    for row_num, (project, row_data) in enumerate(summary.iterrows()):
        worksheet.write(row_num + 1, 0, project, project_cell_fmt)
        for col_num, val in enumerate(row_data):
            worksheet.write(row_num + 1, col_num + 1, val, cell_fmt)

    # Bottom Total
    last_row = len(summary) + 1
    worksheet.write(last_row, 0, "TOTAL", total_fmt)
    for col_num in range(len(users)):
        col_letter = chr(66 + col_num) if col_num < 25 else "AA"
        worksheet.write_formula(last_row, col_num + 1, f'=SUM({col_letter}2:{col_letter}{last_row})', total_fmt)

    workbook.close()
    output.seek(0)
    return output.getvalue()

def generate_weekly_ldh_report(entries: List[Dict[str, Any]], start_date: date, end_date: date) -> bytes:
    """
    Generate the weekly LDH specific narrative and summary reports.
    """
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    
    # Summary Sheet
    summary_ws = workbook.add_worksheet("Open WO's")
    header_fmt = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#D9D9D9'})
    cell_fmt = workbook.add_format({'border': 1})
    
    headers = ["Task Order #", "Title", "Actual Hours"]
    for i, h in enumerate(headers):
        summary_ws.write(0, i, h, header_fmt)
    
    df = pd.DataFrame(entries)
    if not df.empty:
        summary = df.groupby(['task_order_number', 'project_name'])['hours'].sum().reset_index()
        for i, row in summary.iterrows():
            summary_ws.write(i+1, 0, row['task_order_number'], cell_fmt)
            summary_ws.write(i+1, 1, row['project_name'], cell_fmt)
            summary_ws.write(i+1, 2, row['hours'], cell_fmt)
            
    # Narrative Sheets
    for office in ["Medicaid", "OPH", "OAAS", "OBH", "OS"]:
        ws = workbook.add_worksheet(office)
        row_idx = 0
        office_entries = [e for e in entries if e.get('program_office') == office]
        if office_entries:
            office_df = pd.DataFrame(office_entries)
            for proj, group in office_df.groupby('project_name'):
                ws.write(row_idx, 0, proj, workbook.add_format({'bold': True, 'bg_color': '#BDD7EE'}))
                row_idx += 1
                for cat, cat_group in group.groupby('category'):
                    ws.write(row_idx, 0, cat, workbook.add_format({'italic': True}))
                    row_idx += 1
                    # Combine descriptions
                    desc = " | ".join(cat_group['description'].unique())
                    ws.write(row_idx, 0, desc)
                    row_idx += 2
                    
    workbook.close()
    output.seek(0)
    return output.getvalue()

def generate_monthly_ldh_report(entries: List[Dict[str, Any]], month: int, year: int) -> bytes:
    """
    Generate the monthly LDH project status and resource allocation report.
    """
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    month_name = calendar.month_name[month]
    ws = workbook.add_worksheet(f"{month_name} {year}")
    
    header_fmt = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#4472C4', 'font_color': 'white'})
    cell_fmt = workbook.add_format({'border': 1})
    
    headers = ["Project Name", "Status", "Business Owner", "Resource Name", "Hours Worked"]
    for i, h in enumerate(headers):
        ws.write(4, i, h, header_fmt)
        
    df = pd.DataFrame(entries)
    if not df.empty:
        # Maintenance Section
        summary = df.groupby(['project_name', 'status', 'program_office', 'user_display_name'])['hours'].sum().reset_index()
        for i, row in summary.iterrows():
            ws.write(i+5, 0, row['project_name'], cell_fmt)
            ws.write(i+5, 1, row['status'], cell_fmt)
            ws.write(i+5, 2, row['program_office'], cell_fmt)
            ws.write(i+5, 3, row['user_display_name'], cell_fmt)
            ws.write(i+5, 4, row['hours'], cell_fmt)
            
    workbook.close()
    output.seek(0)
    return output.getvalue()

def extract_entries_from_file(filepath: str) -> List[Dict[str, Any]]:
    """
    Extract time entries from an Excel file based on the standard weekly activity report format.
    """
    xl = pd.ExcelFile(filepath)
    filename = os.path.basename(filepath)
    
    # Improved name extraction from filename
    name_part = os.path.splitext(filename)[0]
    for suffix in ['March', '2026', 'FEPS', '_', 'Activity', 'Report', 'Weekly']:
        name_part = name_part.replace(suffix, ' ')
    
    user_display_name = ' '.join(name_part.split()).title()
    user_id = user_display_name.replace(' ', '').lower()
    
    all_entries = []
    for sheet in xl.sheet_names:
        if sheet == 'Dropdown Menus':
            continue
        try:
            df = pd.read_excel(xl, sheet_name=sheet, header=None)
        except Exception:
            continue
            
        dates = [None] * 7
        for r in range(5):
            for c in range(14, 21):
                if c < df.shape[1] and r < df.shape[0]:
                    val = df.iloc[r, c]
                    if isinstance(val, (datetime, pd.Timestamp)):
                        dates[c-14] = val.to_pydatetime()
                    elif isinstance(val, str) and '/' in val:
                        try:
                            dates[c-14] = datetime.strptime(val, '%m/%d/%Y')
                        except Exception:
                            pass
            if any(dates):
                break
        
        if not any(dates):
            continue

        for _, row in df.iterrows():
            if row.shape[0] < 4:
                continue
            project = row.iloc[0]
            if pd.isna(project) or "Select from" in str(project) or "Project" == str(project):
                continue
            
            category = row.iloc[2]
            ticket = row.iloc[1]
            description = row.iloc[3]
            
            for i in range(7):
                if 4+i < row.shape[0]:
                    hours = row.iloc[4+i]
                    if pd.notnull(hours) and isinstance(hours, (int, float)) and hours > 0:
                        dt = dates[i]
                        if dt:
                            all_entries.append({
                                "user_id": user_id,
                                "user_display_name": user_display_name,
                                "date": dt,
                                "project_name": str(project).strip(),
                                "category": str(category).strip(),
                                "ticket_number": str(ticket).strip() if pd.notnull(ticket) else "",
                                "description": str(description).strip() if pd.notnull(description) else "",
                                "hours": float(hours)
                            })
    return all_entries
