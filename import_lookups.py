import pandas as pd
import os
import json

def extract_lookups():
    reports_dir = "reports"
    files = [
        "LDH Weekly Report_February_Week 4_2025 (1).xlsx",
        "Medicaid Weekly Report_February_Week 4_2026 (1).xlsx",
        "LDH Monthly Report_February_2026 (1).xlsx",
        "Kimmel_Chris_March2026.xlsx"
    ]
    
    projects = {} # name -> {to, po, acct}
    companies = set(["LDH", "Medicaid", "IRI"]) # Core ones
    
    # 1. From LDH Weekly Report (Task Orders)
    try:
        path = os.path.join(reports_dir, files[0])
        xl = pd.ExcelFile(path)
        df = pd.read_excel(xl, sheet_name=0, skiprows=1)
        for _, row in df.iterrows():
            to = str(row.iloc[0]).strip()
            name = str(row.iloc[1]).strip()
            if to != "nan" and name != "nan":
                projects[name] = {"task_order": to, "program_office": "LDH", "account_code": ""}
    except Exception as e:
        print(f"Error reading LDH Weekly: {e}")

    # 2. From Monthly Report (Program Offices & Resources)
    try:
        path = os.path.join(reports_dir, files[2])
        xl = pd.ExcelFile(path)
        df = pd.read_excel(xl, sheet_name=0, skiprows=8)
        for _, row in df.iterrows():
            name = str(row.iloc[0]).strip()
            po = str(row.iloc[2]).strip()
            if name != "nan" and po != "nan":
                if name in projects:
                    projects[name]["program_office"] = po
                else:
                    projects[name] = {"task_order": "", "program_office": po, "account_code": ""}
    except Exception as e:
        print(f"Error reading Monthly: {e}")

    # 3. From Chris Kimmel Report (Account Codes)
    try:
        path = os.path.join(reports_dir, files[3])
        xl = pd.ExcelFile(path)
        # Dropdown sheet
        df = pd.read_excel(xl, sheet_name="Dropdown Menus")
        # Inferred mapping from models.py as well
        acct_map = {
            "GCP Support": "2303x",
            "Development": "2305",
            "Data Migration/MDW Query": "23073"
        }
        for name, acct in acct_map.items():
            if name in projects: projects[name]["account_code"] = acct
            else: projects[name] = {"task_order": "", "program_office": "IRI", "account_code": acct}
    except Exception as e:
        print(f"Error reading Kimmel: {e}")

    # Clean up and format
    final_projects = []
    for name, data in projects.items():
        if name in ["Total", "nan", "Support", "Maintenance"]: continue
        final_projects.append({
            "name": name,
            "company": "LDH" if data["program_office"] in ["Medicaid", "OPH", "OAAS", "OBH", "OS"] else "IRI",
            "task_order": data["task_order"],
            "program_office": data["program_office"],
            "account_code": data["account_code"]
        })

    return {
        "companies": [
            {"id": "ldh", "name": "LDH", "description": "Louisiana Department of Health"},
            {"id": "iri", "name": "IRI", "description": "Informatics Research Institute"}
        ],
        "projects": final_projects
    }

if __name__ == "__main__":
    data = extract_lookups()
    with open("imported_lookups.json", "w") as f:
        json.dump(data, f, indent=2)
    print("Extracted lookups to imported_lookups.json")
