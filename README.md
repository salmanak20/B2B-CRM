# B2B CRM

A CRM for sales teams to manage leads, contacts, companies, deals and tasks in one workspace, with role-based access, simple automations and reporting.

**Live app:** https://b2-b-crm.vercel.app

## Screenshots

All names, companies and figures below are made-up sample data.

### Dashboard

![Administrator dashboard with lead, deal, revenue and task totals](docs/screenshots/dashboard.png)

### Deals pipeline

![Deals board with columns for each pipeline stage](docs/screenshots/deals.png)

### Leads

![Leads table with contact, company, source, status and value](docs/screenshots/leads.png)

### Reports

![Sales reports showing deals by stage, revenue by month and team performance](docs/screenshots/reports.png)

<details>
<summary>More screens: company profile, tasks, calendar and mobile</summary>

### Company profile

![Company profile with record details and related contacts and leads](docs/screenshots/company-detail.png)

### Tasks

![Task list with due dates, priority, status and assignee](docs/screenshots/tasks.png)

### Calendar

![Monthly calendar of task deadlines](docs/screenshots/calendar.png)

### Mobile

<img src="docs/screenshots/mobile.png" alt="Dashboard on a phone-sized screen" width="320">

</details>

## Project layout

| Folder | What it holds |
|---|---|
| [`stitch_crm_pro_enterprise_suite`](stitch_crm_pro_enterprise_suite) | Web frontend (HTML and JavaScript modules, built with Vite) |
| [`backend`](backend) | API (FastAPI, SQLAlchemy and Alembic, with PostgreSQL) |

See the [backend guide](backend/README.md) for API setup and endpoints, and [production setup](PRODUCTION_SETUP.md) for deployment.
