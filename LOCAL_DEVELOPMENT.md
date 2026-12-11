# Run the resume screening app locally

Start Docker Desktop and the existing `resume-postgres` container. This app expects the migrated PostgreSQL and pgvector schema from the handoff, including the existing authentication tables. Keep the existing container and volume.

In the root `.env`, set the following values. Keep the actual local database password, session encryption key, upload token secret, and Groq API key in that file.

```dotenv
HR_AUTH_PROVIDER=local
RESUME_STORAGE=local
LOCAL_HR_PASSWORD=<your local password>
DB_HOST=127.0.0.1
DB_PORT=5433
DB_NAME=resume_screening
DB_USER=resume_user
FRONTEND_URL=http://localhost:5173
CANDIDATE_PORTAL_URL=http://localhost:5174
SESSION_COOKIE_SECURE=false
SESSION_COOKIE_SAMESITE=lax
CSRF_TRUSTED_ORIGINS=http://localhost:5173
```

From the project root, run the backend:

```powershell
.venv/Scripts/python.exe -m uvicorn backend.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Run `npm run dev -- --port 5173 --strictPort` in `frontend` and `npm run dev -- --port 5174 --strictPort` in `candidate-portal` in separate terminals. Open both portals using `localhost` so the HR session cookie works with the API URL. Use the local HR password at the sign-in page.

Resume extraction and AI evaluation use Groq. Embeddings use the local Sentence Transformers model, which may need to download its weights for the first run. The tests below stub these AI operations and PostgreSQL.

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

The public upload API returns an `upload_ticket` from the upload URL endpoint. Send it with the application upload token, key, and filename when confirming the upload. A failed processing attempt can request a new upload URL while its application upload token remains valid.

Recruiters can browse every application for a job from **Jobs → View applications** and download attached resumes from application details. Files from older HR uploads that lack an application file reference are still accessible to the legacy file-based workflow.
