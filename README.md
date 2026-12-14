# Gram Seva — Gram Panchayat Grievance Portal

A runnable, mobile-friendly MVP for citizen grievance registration, public status tracking, and an authenticated official dashboard.

## Included
- Complaint categories: water, roads/drainage, streetlights, sanitation, certificates/documents, Panchayat funds/schemes, other.
- Village and ward details, description, citizen contact, preferred language, optional image evidence.
- Server-generated tracking IDs (`GP-YEAR-00001`).
- Public tracking with a timestamped event timeline; citizen phone/name are not exposed on the public tracking endpoint.
- Admin login, complaint filters, assignment, status changes, mandatory official remarks, and audit-style append-only event history.
- Browser speech-to-text where supported, with Kannada, Hindi, Telugu, Tamil, Marathi and English locale selection.
- SQLite persistence and responsive layout.

## Run locally
Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## Development admin login
- Username: `admin`
- Password: `ChangeMe123!`

Set credentials before first run to create a different admin:
```bash
export ADMIN_USERNAME="your-admin"
export ADMIN_PASSWORD="use-a-long-unique-password"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python app.py
```
On Windows PowerShell, use `$env:ADMIN_USERNAME="your-admin"` etc.

The SQLite database is created as `gram_seva.db` on first start. The upload folder is `uploads/`.

## Important before real Panchayat deployment
This is a functional starter/MVP, not a certified government production system. Before public deployment:
1. Put it behind HTTPS and a production WSGI server (e.g. Gunicorn); set a strong random `SECRET_KEY` and unique admin credentials.
2. Replace the single development admin account with managed users, role-based permissions (PDO, Secretary, department officer, BDO, district), account recovery, MFA/OTP as appropriate, and session timeout.
3. Add CSRF protection, login rate limiting, security headers, audit-log integrity controls, backups, monitoring, and vulnerability testing.
4. Make evidence private by default. The demo upload route is public; production should use authorization-checked file access, malware scanning, retention rules, and encrypted object storage.
5. Add SMS gateway integration, delivery receipts, citizen consent, and notification templates.
6. Add true translation/localized interface strings and accessible voice/audio upload/transcription. Browser speech recognition availability and language coverage vary by device/browser and usually require HTTPS.
7. Configure official SLA deadlines, escalation rules, public holidays, jurisdiction mapping, and grievance appeal/reopen policies with the Panchayat and relevant authorities.
8. Review privacy, data retention, accessibility, and applicable Indian government procurement/security requirements with the responsible authority.
9. Configure backups and a data migration plan; SQLite is suitable for a local pilot, while a multi-Panchayat deployment should use managed PostgreSQL.

## API outline
- `POST /api/complaints` — multipart complaint registration (`photo` optional).
- `GET /api/complaints/<tracking_id>` — public tracking and event history.
- `POST /api/admin/login` — admin session login.
- `GET /api/admin/complaints?status=All` — authenticated complaint register.
- `PATCH /api/admin/complaints/<tracking_id>` — authenticated status/assignment/remark update.
- `POST /api/admin/logout` — sign out.

No real SMS, government identity integration, deployment, or official Panchayat connection is included.
