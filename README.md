# Community Story Hub

A full-stack story archive for preserving and sharing stories from Kenyan communities. The FastAPI backend uses MongoDB via PyMongo's async API, Argon2id password hashing, revocable refresh sessions, and local image storage behind a small storage interface. A custom, dependency-free browser frontend is served by the same FastAPI application.

## Technology and structure

- Python 3.14.4
- FastAPI / Pydantic v2
- MongoDB / PyMongo Async
- JWT access and refresh tokens; Argon2id password hashes
- Pillow image verification and re-encoding
- Pytest with a fresh in-memory Mongo-compatible database per test
- Semantic HTML, hand-authored CSS, and browser-native JavaScript (no frontend package manager or component library required)

`frontend/` contains the web interface. `app/core` contains configuration, database lifecycle, security and dependencies. `app/models` defines document shapes and indexes; `app/schemas` validates and serializes API data; `app/routers` defines HTTP endpoints; `app/services` contains business logic, email and storage adapters; and `app/data/tribes.py` contains owner-reviewed seed entries. `tests/` is isolated from any configured production database.

## Prerequisites and setup

Install Python 3.11 or newer and run MongoDB locally or use a MongoDB connection string. No Node.js installation is needed. From this directory:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env  # PowerShell; use `cp` on macOS/Linux
```

Generate a private secret and replace `SECRET_KEY` in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set `MONGODB_URI` and `MONGODB_DB_NAME` for the instance/database to use. The app creates unique and TTL indexes when its lifespan starts. `EMAIL_BACKEND=console` prints verification links for development; production should use configured SMTP or a separately implemented provider. `REQUIRE_EMAIL_VERIFICATION=true` prevents login until verified. Do not commit `.env` or production secrets.

## Run the full application

```bash
python -m uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/` for the frontend. The API and local media are same-origin at `/api/v1` and `/media`. Development OpenAPI docs are at `http://127.0.0.1:8000/docs`; ReDoc is at `/redoc`. These docs are disabled when `ENVIRONMENT=production`. `GET /health` provides a basic liveness response.

On Windows, the equivalent command when using the repository's existing virtual environment is:

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

The frontend is plain static HTML, CSS and JavaScript; there is no separate development server or production compilation step. FastAPI serves it at `/`, alongside the API. For production, set `ENVIRONMENT=production`, a strong `SECRET_KEY`, the SMTP settings, a production MongoDB URI, and durable image storage before deployment. Put the application behind HTTPS and a production ASGI server/reverse proxy.

## Tests

```bash
pytest -v
```

The test suite injects a fresh mock database and temporary upload directory. It never reads `MONGODB_URI` for database operations. Do not point test fixtures at production data.

## API (`/api/v1`)

| Method | Path | Auth | Purpose |
|---|---|---:|---|
| POST | `/auth/register` | No | Register with email, username and password |
| POST | `/auth/login` | No | Login with email or username; returns access and refresh tokens |
| POST | `/auth/refresh` | No | Rotate a refresh token and receive a new token pair |
| POST | `/auth/logout` | Bearer | Revoke the current refresh session/access token |
| POST | `/auth/verify-email` | No | Consume a one-time verification token |
| POST | `/auth/resend-verification` | No | Send a verification email without revealing account existence |
| GET | `/users/me` | Bearer | Retrieve the current profile |
| PATCH | `/users/me` | Bearer | Update profile username |
| PATCH | `/users/me/username` | Bearer | Change username (compatibility route) |
| DELETE | `/users/me` | Bearer | Confirm with current password and permanently delete the account, stories and media |
| POST | `/stories` | Bearer | Create a published story (author is always the authenticated user) |
| GET | `/stories` | No | Paginated, newest-first published stories; filters: `tribe`, `author_id` |
| GET | `/stories/{story_id}` | No | Retrieve a published story |
| PATCH | `/stories/{story_id}` | Bearer/owner | Update title, content, summary or approved community |
| DELETE | `/stories/{story_id}` | Bearer/owner | Delete own story and media |
| GET | `/tribes` | No | List active approved community entries |
| GET | `/tribes/{tribe_id}` | No | Retrieve one approved entry |
| GET | `/tribes/{tribe_id}/stories` | No | Paginated stories for an approved entry |
| PUT | `/images/{story_id}` | Bearer/owner | Upload or replace a story image (`multipart/form-data`, `file`) |
| DELETE | `/images/{story_id}` | Bearer/owner | Remove a story image |

Send access tokens in `Authorization: Bearer <access_token>`. Keep refresh tokens private; only their hashes are stored. Refresh tokens rotate on each use, invalidating the prior token. Sensitive auth endpoints have a per-process rate limit; deployments with multiple workers should also enforce a shared gateway limit.

## Security, deletion and community-data decisions

- Email is lowercased and usernames have a lowercase unique key. Database unique indexes also protect concurrent registration/update races.
- New passwords are hashed with Argon2id. Existing bcrypt hashes are accepted only for login and upgraded to Argon2id immediately after successful verification. Access JWTs are checked against active database sessions; refresh and verification tokens are one-time or rotating and stored only as hashes.
- Story writes derive author identity from the bearer token. Public story responses do not return private account fields.
- Uploads are bounded by `MAX_IMAGE_BYTES`, checked by declared MIME type, file signatures and Pillow, re-encoded to strip metadata, and saved under server-generated names. JPEG, PNG and WebP are accepted.
- Account deletion is a user-requested, password-confirmed **permanent erasure** policy: revoke sessions, remove the user's stories and uploaded media, then remove the account. There is no anonymization or retention of identifiable story copies in this initial policy; change the service and obtain owner/legal review before changing retention behavior.
- Tribe/community entries are not a complete or authoritative catalog. The initial seed file must be reviewed by project owners and cultural advisors before production use. The public API cannot create or modify official entries.
- `LocalImageStorage` is the development adapter; replace it with object storage behind the same save/delete operations for a hosted deployment.

## Troubleshooting

- Mongo connection errors: verify MongoDB is running and `MONGODB_URI` is reachable from the app process.
- Startup secret errors: set a random `SECRET_KEY` of at least 32 characters; production rejects the example placeholder.
- SMTP validation errors: set `SMTP_HOST` when `EMAIL_BACKEND=smtp`, along with the required credentials.
- Upload rejected: check the actual file format and `MAX_IMAGE_BYTES`; a filename extension or browser MIME value alone is not trusted.
- Production deployment: use HTTPS, restrict `CORS_ORIGINS`, apply shared auth rate limits and request-body limits at the gateway, and use durable private object storage.
