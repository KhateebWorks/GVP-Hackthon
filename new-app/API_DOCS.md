# SevaSetu AI — REST API v1 Documentation

Base URL: `/api/v1`

## Public Endpoints
- `GET /api/v1/health` — Service health check.
- `GET /api/v1/categories` — List active service categories.
- `GET /api/v1/services` — List active services with versions & mandatory document summaries.
- `GET /api/v1/services/<service_id>/form` — Fetch dynamic form fields and document requirements for a service.
- `POST /api/v1/assistant` — Ask the multilingual explainable assistant.
  - Body: `{"question": "Why DOB mismatch?", "language": "en", "application_id": 1}`

## Authenticated Endpoints (Session Cookie)
- `GET /api/v1/applications` — List current user's applications.
- `POST /api/v1/applications` — Create a draft application.
  - Body: `{"service_id": 1, "values": {"full_name": "Sree Hasini", ...}}`
- `GET /api/v1/applications/<app_id>` — Fetch application details, readiness score, and latest summary.
- `PATCH /api/v1/applications/<app_id>` — Update draft field values.
- `POST /api/v1/applications/<app_id>/documents` — Upload a document (`multipart/form-data`: `doc_type`, `document`). Returns quality analysis, OCR engine status, and extracted semantic fields.
- `POST /api/v1/applications/<app_id>/validate` — Execute validation, cross-document comparison, and readiness scoring.
- `POST /api/v1/applications/<app_id>/suggestions/<suggestion_id>` — Record applicant decision.
  - Body: `{"decision": "accepted" | "rejected" | "manual_review", "manual_value": "..."}`
