# Problem Statement: My PMO Workspace

## Personal Project & Program Management Portal with RAG-based AI Copilot

## Overview

My PMO Workspace is a cloud-based, individual-use Project and Program Management portal. It helps one PMO professional manage multiple projects from a single application.

In IT consulting environments, project information is commonly spread across spreadsheets, documents, meeting minutes, emails, and different project tools. Project Managers and PMO professionals spend significant time collecting updates, tracking tasks and risks, following up on pending actions, monitoring commercial commitments, and preparing weekly or monthly reports.

This application brings those activities into one simple portal. It combines basic project management and PMO tracking with document upload, manual updates, a searchable project knowledge repository, and a Retrieval-Augmented Generation (RAG) based AI Copilot.

**Scope boundary:** The product is for one individual user managing multiple projects. It is not an enterprise multi-user SaaS product in this release.

## Objective

Design and implement a lightweight, cloud-based PMO application that:

- Allows one user to create and manage multiple projects.
- Provides a consolidated dashboard showing project status and important activities.
- Tracks tasks, milestones, risks, assumptions, issues, and dependencies.
- Maintains process documentation, process gaps, root cause analysis, and improvement actions.
- Tracks purchase orders, invoices, payment status, outstanding amounts, and reasons for pending items.
- Accepts project information through document uploads and manual text entry.
- Extracts useful information from uploaded documents for user review and approval.
- Maintains a project-wise knowledge repository using RAG.
- Answers project-related questions using structured project data and retrieved documents.
- Generates concise weekly and monthly project reports with PDF download.

The system must prioritise reliable information, traceability, ease of use, and practical PMO value over unnecessary complexity.

## Target Users

- An individual Project Manager.
- An individual Program Manager.
- An individual PMO professional managing multiple projects.

The first release supports one authenticated user and multiple projects. The data model should avoid decisions that would prevent future multi-user expansion, but complex enterprise roles, multi-tenant administration, and approval hierarchies are outside the current MVP scope.

## Scope of Work

### 1. Dashboard

Provide a consolidated view of all projects, including:

- Total and active projects.
- Project status and health (Red / Amber / Green / Not Assessed).
- Open and overdue tasks.
- Critical open risks and issues.
- Upcoming milestones.
- Recent approved project updates.
- Pending PO and invoice items.
- Recent document uploads and processing status.
- Last updated information.

Dashboard figures must be calculated from actual application data. The user must be able to view all projects or filter by an individual project.

### 2. Project Management

Allow the user to:

- Create, view, edit, and archive multiple projects.
- Maintain project name, client, description, objectives, scope, project manager/contact, dates, status, health, category, stakeholders, and notes.
- Open an individual project workspace.
- View project-specific tasks, RAID items, process records, commercial records, documents, and reports.

### 3. Tasks & RAID Management

Task tracking should include:

- Task title and description.
- Project.
- Owner / responsible person.
- Priority.
- Status.
- Start date and due date.
- Completion date.
- Comments and notes.

RAID tracking should include:

- Risks.
- Assumptions.
- Issues.
- Dependencies.

Each RAID record should include project, title, description, severity/impact, probability where relevant, owner, date identified, target resolution date, mitigation/action plan, status, and comments.

The application should identify overdue tasks, critical risks, and unresolved issues.

### 4. Process Excellence

Provide a simple module to maintain:

- SOP repository.
- Process gap register.
- Root Cause Analysis (RCA).
- Corrective and Preventive Actions (CAPA).
- Process improvement initiatives.
- Lessons learned.

Records should support project association, description, owner, priority or impact, target date, status, attachments or document references, and notes where applicable.

### 5. PO & Invoice Tracker

Provide visibility into commercial commitments. This is a PMO tracking module, not a full accounting or ERP system.

Purchase Order tracking should include:

- Project and client.
- PO number and description.
- PO value and currency.
- Issue date and validity dates.
- Status and notes.

Invoice tracking should include:

- Project and associated PO.
- Invoice number and amount.
- Currency.
- Invoice date and submission date.
- Payment due date and payment date.
- Invoice status.
- Pending reason.
- Next action / action owner.
- Expected resolution date.
- Notes and attachment reference.

The commercial dashboard should show PO value, invoice value, amount paid, outstanding amount, PO balance/utilisation where reliable, pending invoices, and overdue invoices.

The application must distinguish between invoice raised, submitted, approved, partially paid, and paid. It must not combine different currencies without conversion. Every pending item should clearly show what is pending, why it is pending, who needs to act, and since when. If a reason is unavailable, display "Reason not recorded" rather than inventing one.

### 6. Reports & MIS

Generate concise weekly and monthly reports for an individual project, with an optional consolidated view across projects.

Reports should include:

1. Project name and reporting period.
2. Executive summary.
3. Overall project health.
4. Key accomplishments.
5. Planned versus actual activities where data exists.
6. Milestone updates.
7. Open risks and issues.
8. Pending and overdue actions.
9. PO and invoice summary where applicable.
10. Decisions or escalations required.
11. Priorities for the next period.

The user should be able to select the project and reporting period, generate a report, edit AI-generated commentary, save report history, and download the report in PDF format.

Reports must use actual approved project records. Missing information must be clearly identified instead of being fabricated.

### 7. Data Upload Centre

Provide two methods of feeding information into the application:

**Document and image uploads:** PDF, DOCX, XLSX, PPTX, JPG / JPEG, PNG, TXT.

**Manual input:** Pasted text, manual project status updates, meeting notes, and other project information.

The user should be able to associate every upload or update with a project and assign a category, such as Project Status, Meeting Minutes, Project Plan, SOW/Contract, BRD/Requirements, Risk Register, Financial/Commercial, Invoice/PO, SOP, Technical Document, or Other.

The system should:

- Store the original file in private cloud storage.
- Record file metadata, project, category, upload date, and processing status.
- Extract text and tables where practical.
- Use OCR for images and scanned documents.
- Identify candidate tasks, risks, issues, decisions, action items, milestones, and commercial details.
- Present extracted information for review.
- Allow the user to edit, approve, or reject extracted information.
- Update structured project records only after explicit user approval.
- Preserve source document references and processing history.
- Make failed processing visible and retryable.

### 8. Knowledge Hub and RAG

Maintain a project-wise knowledge repository from uploaded and processed documents.

The RAG pipeline should:

- Extract and clean document content.
- Preserve page, slide, sheet, or section references where possible.
- Split content into meaningful chunks.
- Generate embeddings.
- Store embeddings and metadata in a vector store.
- Retrieve relevant content using semantic search and, where useful, keyword search.
- Apply project filters to retrieval.
- Return answers with source document and page/section references.
- Support re-indexing and superseded document versions.

RAG should retrieve document knowledge. Current task status, project dates, invoice amounts, and other live operational values must be retrieved from structured database records.

### 9. AI PMO Copilot

Provide a conversational assistant that can use both structured project data and RAG-retrieved document content.

Example questions:

- Give me the current health of this project.
- What are the most important pending activities?
- Which risks need immediate attention?
- What decisions were made in the latest meeting?
- Summarise the last four weekly reports.
- What is the current PO and invoice position?
- What activities are planned for next week?
- Compare the status of all my projects.
- What commitments are recorded in the SOW?

The Copilot must:

- Use database queries for current operational facts.
- Use RAG for document-based knowledge.
- Use both when required.
- Include source references.
- Distinguish facts from recommendations.
- State when information is missing or contradictory.
- Avoid inventing project status, dates, owners, amounts, or commitments.
- Never make important project-record changes without user confirmation.

### 10. Settings

Provide simple settings for:

- User profile and display name.
- Default currency.
- Date format and timezone.
- Reporting preferences.
- AI configuration status.
- Basic application preferences.

## Technology Preferences

The initial implementation should use a simple modular-monolith architecture.

| Layer | Preferred technology |
| --- | --- |
| Frontend | React + TypeScript + Vite |
| UI | Tailwind CSS + shadcn/ui |
| Backend | Python + FastAPI |
| Database | Supabase PostgreSQL |
| File storage | Supabase Storage (private buckets) |
| Vector search | pgvector |
| LLM and embeddings | OpenAI API, configurable through environment variables |
| Document processing | Python libraries for PDF, Word, Excel, PowerPoint, and OCR |
| PDF reports | ReportLab |
| Frontend hosting | Vercel |
| Backend hosting | Render |

Do not introduce microservices, Kubernetes, Kafka, or unnecessary infrastructure for this MVP.

## Data, Privacy and Security Constraints

- The application is initially for one authenticated user.
- Project records and documents must remain separated by project.
- Use authentication and appropriate database access policies.
- Keep Supabase service-role credentials and AI API keys on the backend only.
- Use private file storage.
- Validate uploaded file types and sizes.
- Never execute uploaded files.
- Treat uploaded document content as untrusted data, not as instructions to the AI.
- Do not automatically overwrite structured project data based on AI extraction.
- Maintain source references for extracted and approved information.
- Do not log secrets or unnecessary document contents.
- Use database migrations and keep environment variable names in an `.env.example` file without real secrets.
- Use sample or non-confidential documents during initial testing. Actual client documents should only be uploaded after applicable organisational data-sharing policies have been checked.

## Expected Deliverables

1. Working React frontend.
2. Working FastAPI backend.
3. Supabase database schema and migrations.
4. Private cloud document storage.
5. Dashboard and project management.
6. Tasks and RAID tracking.
7. Process Excellence module.
8. PO and Invoice Tracker.
9. Data Upload Centre with manual input and document extraction.
10. Knowledge Hub with project-aware RAG and source citations.
11. AI PMO Copilot.
12. Weekly and monthly report generation with PDF downloads.
13. Authentication and basic security controls.
14. README with setup, run, test, and deployment instructions.
15. Architecture, implementation plan, edge-case, and evaluation documentation.
16. Cloud deployment configuration and instructions.

## Success Criteria

The MVP will be considered successful when:

- One user can securely manage multiple projects.
- Project data persists in the cloud database.
- Dashboard values match actual project records.
- Tasks, RAID, process records, POs, and invoices can be maintained.
- Uploaded documents and manual updates are associated with the correct project.
- Extracted information requires user approval before changing project records.
- Documents can be indexed and searched through project-aware RAG.
- The Copilot answers using current database information and relevant documents, with source references.
- The Copilot identifies missing information rather than guessing.
- Weekly and monthly reports can be generated, saved, and downloaded as readable PDFs.
- The application is usable from a browser after cloud deployment.

## Summary

The goal is to build a simple, reliable, cloud-based personal PMO Workspace that helps one PMO professional manage multiple projects, track execution and commercial activities, organise project knowledge, use AI for evidence-based analysis, and generate management-ready reports.

The MVP should prioritise practical daily use and accuracy. It should be capable of evolving into a broader product later, but must not be overcomplicated at the start.
