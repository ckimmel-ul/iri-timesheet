[comment]: # (
==============================================================================
File: README.md
Description: Institutional documentation for the IRI Time Entry & Reporting Portal.
Author: Roo Code / Elite Python Architect
Version: 3.0.0
Date: 2026-04-10
Notes: Enhanced with Manager Approvals and Workflow states.
==============================================================================
)

# IRI Time Entry & Reporting Portal

A professional institutional management system developed for the **Informatics Research Institute (IRI)** at the **University of Louisiana at Lafayette**. This portal streamlines weekly time entry for staff across multiple portfolio entities and automates complex reporting requirements for contract management.

## 🚀 Core Functionality

### For Staff (Timesheet)
*   **Weekly Grid Entry**: Intuitive weekly interface to log hours against projects with detailed work comments.
*   **Approval Feedback**: Real-time visibility into entry status (Approved/Rejected) with manager comments directly in the grid.
*   **Workflow States**: Transition through `Draft`, `Submitted`, `Approved`, and `Rejected` states.
*   **Monthly Summary**: High-level dashboard to view aggregated hours for the current month.

### For Project Managers (Manager Tab)
*   **Granular Approvals**: Review and approve/reject individual time entries for assigned projects.
*   **Feedback Loop**: Provide specific rejection reasons that are immediately visible to staff.
*   **Consolidated Dashboard**: Single view to manage all pending time obligations across multiple staff members.

### For Administrators (Admin Tab)
*   **Portfolio Configuration**: Full management of Entities and Projects, including **Manager Assignments** for approval routing.
*   **System Operations**: Monitor overall staff lifecycle status and perform final monthly locks.
*   **Automated Reporting**: One-click generation of institutional Excel reports (LDH Weekly/Monthly, Internal, Customer).

---

## 🏗️ Architecture

The system follows a clean, modular architecture with project-specific approval routing.

```mermaid
graph TD
    subgraph Frontend [Portal UI - HTML5/Tailwind]
        A[Staff View] --> B[Weekly Grid]
        M[Manager View] --> N[Approval Dashboard]
        D[Admin View] --> G[Report Engine]
    end

    subgraph Backend [FastAPI Application]
        H[API Router] --> I[Entries Router]
        H --> J[Manager Router]
        H --> K[Admin Router]
        L[Workflow Engine] --> I & J
    end

    subgraph Persistence [Data Layer]
        M2[Database Layer] --> N2{LOCAL_TESTING?}
        N2 -- Yes --> O[Disk Persistence - JSON]
        N2 -- No --> P[Google Cloud Firestore]
    end

    B & N & G --> H
    I & J & K --> M2
```

---

## 🔄 Approval Workflow

The following diagram illustrates the project-specific approval cycle.

```mermaid
sequenceDiagram
    participant Staff
    participant Manager
    participant Admin
    participant System

    Note over Staff: Weekly Entry
    Staff->>System: Submit Month (Status: SUBMITTED)
    
    Note over Manager: Review Cycle
    Manager->>System: Approve Project A Entry
    Manager->>System: Reject Project B Entry (Feedback: "Fix description")
    
    System-->>Staff: Notify: REJECTED status in Grid
    Staff->>System: Correct & Resubmit
    
    Note over System: Automated Rollup
    System->>System: Check: All entries Approved?
    System-->>Admin: Mark Month as APPROVED
    
    Note over Admin: Finalization
    Admin->>System: Lock Period & Generate Reports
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
2.  **Secrets**: Use GCP Secret Manager for env vars.

---

## 📋 Standardized Header Requirement
Every system file maintains the following header for institutional tracking:
```python
# ==============================================================================
# File: <filename>
# Description: <description>
# Author: Roo Code / Elite Python Architect
# Version: 3.0.0
# Date: 2026-04-10
# Notes: <Notes>
# ==============================================================================
```
