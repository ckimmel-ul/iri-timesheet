[comment]: # (
==============================================================================
File: README.md
Description: Institutional documentation for the IRI Time Entry & Reporting Portal.
Author: Roo Code / Elite Python Architect
Version: 2.0.0
Date: 2026-04-10
Notes: Includes architecture diagrams and development setup instructions.
==============================================================================
)

# IRI Time Entry & Reporting Portal

A professional institutional management system developed for the **Informatics Research Institute (IRI)** at the **University of Louisiana at Lafayette**. This portal streamlines weekly time entry for staff across multiple portfolio entities and automates complex reporting requirements for contract management.

## 🚀 Core Functionality

### For Staff (Timesheet)
*   **Weekly Grid Entry**: Intuitive weekly interface to log hours against projects with detailed work comments.
*   **Hierarchical Selection**: Projects are strictly filtered by Portfolio Entity (Company), ensuring data accuracy.
*   **Assignment-Driven Visibility**: Users only see projects explicitly assigned to them by an administrator.
*   **Monthly Summary**: High-level dashboard to view aggregated hours for the current month.
*   **Lifecycle Management**: Ability to mark a month as "Finished" for review or re-open it for edits.

### For Administrators (Admin Tab)
*   **Staff Project Linkage**: Manage the registry of staff-to-project assignments.
*   **Portfolio Configuration**: Full CRUD management of Entities and Projects, including metadata like **Task Order Numbers** and **Program Offices**.
*   **Operational Monitoring**: Real-time dashboard to monitor staff lifecycle status (OPEN, FINISHED, LOCKED).
*   **Timesheet Finalization**: Ability to "Lock" staff periods to prevent further modifications.
*   **Automated Reporting**: One-click generation of institutional Excel reports:
    *   **Weekly LDH Export**: Narrative sheets and Task Order summaries.
    *   **Monthly LDH Export**: Project status and resource aggregates.
    *   **Internal & Customer Reports**: Billing-ready formats.

---

## 🏗️ Architecture

The system follows a clean, modular architecture separating the institutional data model, the persistence layer, and the API surface.

```mermaid
graph TD
    subgraph Frontend [Portal UI - HTML5/Tailwind]
        A[Staff View] --> B[Weekly Grid]
        A --> C[Monthly Summary]
        D[Admin View] --> E[Staff Linkage Registry]
        D --> F[Portfolio Config]
        D --> G[Report Engine]
    end

    subgraph Backend [FastAPI Application]
        H[API Router] --> I[Entries Service]
        H --> J[Admin Service]
        H --> K[Reporting Service]
        K --> L[Excel Engine - XlsxWriter]
    end

    subgraph Persistence [Data Layer]
        M[Database Layer] --> N{LOCAL_TESTING?}
        N -- Yes --> O[Disk Persistence - JSON]
        N -- No --> P[Google Cloud Firestore]
    end

    B & C & E & F & G --> H
    I & J & K --> M
```

---

## 🔄 Workflow Lifecycle

The following diagram illustrates the institutional workflow from time entry to final reporting.

```mermaid
sequenceDiagram
    participant Staff
    participant Admin
    participant System

    Note over Staff, Admin: Period Initialization
    Admin->>System: Create Staff Linkage (Project Assignment)
    System-->>Staff: Populate Project Dropdowns

    Note over Staff: Weekly Operation
    Staff->>System: Log Hours & Comments
    Staff->>System: Finish Month (Set to FINISHED)

    Note over Admin: Period Finalization
    Admin->>System: Review Monthly Summary
    Admin->>System: Lock Period (Set to LOCKED)
    System-->>Staff: Disable Edit Controls

    Note over Admin: Reporting
    Admin->>System: Generate LDH/Medicaid Exports
    System-->>Admin: Download .xlsx Reports
```

---

## 🛠️ Development Setup

### Prerequisites
*   Python 3.10+
*   FastAPI / Uvicorn
*   Pandas / OpenPyXL / XlsxWriter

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

### Google Cloud Platform (GCP)
The system is designed for seamless deployment to **Cloud Run** with **Firestore** as the primary database.

1.  **IAM Requirements**: The service account requires `roles/datastore.user`.
2.  **Containerization**: Use the provided `Dockerfile`.
3.  **Secrets**: Use GCP Secret Manager for sensitive environment variables.
4.  **Database**: Ensure Firestore is created in Native Mode.

---

## 📋 Standardized Header Requirement
Every system file maintains the following header for institutional tracking:
```python
# ==============================================================================
# File: <filename>
# Description: <description>
# Author: Roo Code / Elite Python Architect
# Version: 2.x.x
# Date: 2026-04-10
# Notes: <Notes>
# ==============================================================================
```
