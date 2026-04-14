[comment]: # (
==============================================================================
File: README.md
Description: Institutional documentation for the IRI Time Entry & Reporting Portal.
Author: Roo Code / Elite Python Architect
Version: 4.0.0
Date: 2026-04-14
Notes: Updated with Scalable Modular Architecture and Admin Auditing workflows.
==============================================================================
)

# IRI Time Entry & Reporting Portal

A professional institutional management system developed for the **Informatics Research Institute (IRI)** at the **University of Louisiana at Lafayette**. This portal streamlines weekly time entry for staff across multiple portfolio entities and automates complex reporting requirements for contract management.

## 🚀 Core Functionality

### For Staff (Timesheet)
*   **Weekly Grid Entry**: Intuitive weekly interface to log hours against projects with detailed work comments.
*   **Locked Day Indicators**: Visual shading for days belonging to locked months in a mixed-month week.
*   **Status Visibility**: Real-time status badges (Draft, Submitted, Approved, Rejected) directly in the Monthly Summary.
*   **Approval Feedback**: Immediate visibility into manager comments for rejected entries.

### For Project Managers (Manager Tab)
*   **Consolidated Project Approvals**: Multi-month blocks for the same project are grouped into single cards for efficient review.
*   **Bulk Approval**: Approve or reject all pending periods for a project with one click.
*   **Detail Drilling**: Expandable monthly detail views with daily breakdowns.

### For Administrators (Admin Tab)
*   **Auditing Mode**: View any staff member's timesheet in a read-only "Audit Mode" to verify entries.
*   **Lifecycle Management**: Direct Lock/Unlock controls for staff periods.
*   **Audit-Return Workflow**: Ability to unlock an approved timesheet and explicitly reject it to return it to the manager/user.
*   **Automated Reporting**: Generation of institutional Excel reports (LDH Weekly/Monthly, Internal, Customer).

---

## 🏗️ Architecture

The system utilizes a scalable, modular architecture with clear separation of concerns.

```mermaid
graph TD
    subgraph Frontend [Portal UI - HTML5/Tailwind]
        A[Staff View] --> B[Weekly Grid]
        A --> C[Monthly Summary]
        M[Manager View] --> N[Grouped Approval Dashboard]
        D[Admin View] --> E[Auditing Mode]
        D --> G[Report Engine]
    end

    subgraph Backend [FastAPI Application - v4.x]
        MAIN[main.py] --> R_ADMIN[api.routers.admin]
        MAIN --> R_MGR[api.routers.manager]
        MAIN --> R_ENT[api.routers.entries]
        MAIN --> R_RPT[api.routers.reports]
        
        R_ADMIN & R_MGR & R_ENT --> SERVICE[api.services.timesheet_service]
        SERVICE --> DB_CORE[api.core.database]
    end

    subgraph Persistence [Data Layer]
        DB_CORE --> N2{LOCAL_TESTING?}
        N2 -- Yes --> O[Disk Persistence - local_db.json]
        N2 -- No --> P[Google Cloud Firestore]
    end

    B & N & G & E --> Backend
```

---

## 🔄 Lifecycle Workflow

The following diagram illustrates the complete timesheet lifecycle, including administrative overrides.

```mermaid
sequenceDiagram
    participant Staff
    participant Manager
    participant Admin
    participant System

    Note over Staff: Active Entry
    Staff->>System: Submit Month (Status: SUBMITTED)
    
    Note over Manager: Review Cycle
    Manager->>System: Approve Project Group (Status: APPROVED)
    
    Note over Admin: Auditing & Finalization
    Admin->>System: Lock Period (Status: LOCKED)
    
    Note over Admin: Reversion Workflow
    Admin->>System: Unlock Period (Status: SUBMITTED, is_locked: false)
    Admin->>System: Audit Reject (Status: REJECTED)
    System-->>Staff: Notify: REJECTED status visible
    Staff->>System: Correct & Resubmit
```

---

## 📂 Directory Structure

```text
/api
  /core
    database.py          # Database connectivity and collection mapping
  /models
    timesheet.py         # Pydantic domain models and Enums
  /routers
    admin.py             # Administrator operations
    manager.py           # Manager approval workflows
    entries.py           # User time entry and sync
    reports.py           # Excel generation endpoints
  /services
    timesheet_service.py # Business logic and validations
main.py                  # FastAPI Entrypoint
index.html               # Single Page Application Frontend
excel_engine.py          # Specialized Excel generation logic
```

---

## 🛠️ Development Setup

### Local Installation
1.  **Clone the repository** and navigate to the project root.
2.  **Create a Virtual Environment**:
    ```bash
    python -m venv venv
    .\venv\Scripts\activate
    ```
3.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```
4.  **Set Environment Variables**:
    *   `LOCAL_TESTING=true`: Enables local JSON database (`local_db.json`).
5.  **Run the Server**:
    ```bash
    uvicorn main:app --reload --port 8080
    ```

---

## 🚢 Deployment
Designed for **Google Cloud Run** with **Cloud Firestore**.
1.  **IAM**: Service account requires `roles/datastore.user`.
2.  **Secrets**: Use GCP Secret Manager for `LOCAL_TESTING=false`.

---

## 📋 Standardized Header Requirement
Every system file maintains the following header for institutional tracking:
```python
# ==============================================================================
# File: <filename>
# Description: <description>
# Author: Roo Code / Elite Python Architect
# Version: 4.x.x
# Date: YYYY-MM-DD
# Notes: <Notes>
# ==============================================================================
```
