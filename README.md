# Employee and Department Microservices

A single-repository full-stack project with **exactly two FastAPI business
microservices**, connected using **httpx**, a **FastAPI API gateway**, and a
**React + TypeScript** management UI. Each business service owns a separate
SQLite database. Open **http://127.0.0.1:3000** for the React UI or
**http://127.0.0.1:8000/docs** for the unified API documentation.

## Architecture

```text
React Browser / Swagger UI / curl
              |
      API Gateway :8000
         |
         +--> Employee Service :8001 --> employees.db
         |          |
         |          +--- httpx ---> Department Service :8002
         |                                  |
         +----------------------------------+
                                            |
                                      departments.db
```

- **Department:** create, list, read, replace, and delete departments.
- **Employee:** create, list, read, replace, and delete employees.
- **Gateway:** forwards both APIs using async httpx clients and provides one
  Swagger page. Backend status codes, JSON errors, and empty deletes are preserved.
- **Frontend:** provides department and employee CRUD screens. Its `/api` requests
  go only to the gateway; the browser never addresses a business service directly.
- Employee creation/replacement checks the department over HTTP before saving.
- Employee details fetch live department data over HTTP.
- Neither service imports the other service's code or reads its database.
- Data persists across restarts. Tables are created automatically.

## Project structure

```text
api_gateway/
  __init__.py
  main.py                # Single Swagger UI and HTTP routing to both services
employee_service/
  __init__.py
  main.py                # Routes and httpx department client
  models.py              # Database table and request/response schemas
  database.py            # Employee SQLite engine and sessions
department_service/
  __init__.py
  main.py                # Department routes
  models.py              # Database table and request/response schemas
  database.py            # Department SQLite engine and sessions
frontend/
  src/                   # React UI and typed gateway client
  nginx.conf             # Production `/api` proxy to the gateway
  Dockerfile             # Multi-stage frontend build
tests/                   # Isolated SQLite tests; httpx.MockTransport
.github/workflows/       # Backend and frontend CI
.env.example
compose.yaml
Dockerfile
requirements.txt
requirements-dev.txt
pytest.ini
```

## Option 1: Run locally

Requires **Python 3.10+**. Open a terminal in this project's root directory.
Use `python3` instead of `python` if that is your system's command.

```bash
python -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1

# Windows Command Prompt
.venv\Scripts\activate.bat
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the Department service in terminal 1:

```bash
python -m uvicorn department_service.main:app --reload --port 8002
```

Start the Employee service in terminal 2, from the same project root and with
the virtual environment activated:

```bash
python -m uvicorn employee_service.main:app --reload --port 8001
```

Start the gateway in terminal 3, with the same environment activated:

```bash
python -m uvicorn api_gateway.main:app --reload --port 8000
```

Start the React frontend in terminal 4:

```bash
cd frontend
npm install
npm run dev
```

Open **http://127.0.0.1:5173** for the React UI. The Vite server forwards
`/api/*` to the gateway, so frontend users do not contact ports 8001 or 8002.
Open **http://127.0.0.1:8000/docs** for the unified API documentation.
The gateway root URL also redirects to that page.
The backend URLs are available locally for debugging only:

| Service | Interactive Swagger client | Health |
|---|---|---|
| Gateway (client entry point) | http://127.0.0.1:8000/docs | http://127.0.0.1:8000/health |
| Employee | http://127.0.0.1:8001/docs | http://127.0.0.1:8001/health |
| Department | http://127.0.0.1:8002/docs | http://127.0.0.1:8002/health |

Use **Try it out** in Swagger to send requests. Create a department before
creating an employee, and use the returned department ID.

Local defaults require no configuration. To change the Department URL:

```bash
# macOS / Linux, before starting the Employee service
export DEPARTMENT_SERVICE_URL=http://127.0.0.1:8002

# Windows PowerShell
$env:DEPARTMENT_SERVICE_URL = "http://127.0.0.1:8002"
```

Local Uvicorn commands do **not** load `.env` automatically. Set variables in
your terminal. The gateway also accepts `EMPLOYEE_SERVICE_URL` (default
`http://127.0.0.1:8001`) and `DEPARTMENT_SERVICE_URL` (default
`http://127.0.0.1:8002`); set these before launching it when using different
backend ports. Optional database path variables are `EMPLOYEE_DATABASE_PATH`
and `DEPARTMENT_DATABASE_PATH`; defaults are `data/employees.db` and
`data/departments.db`, relative to your working directory.

## Option 2: Run with Docker Compose

Requires Docker with the Compose plugin.

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f
```

Open **http://127.0.0.1:3000** for the React UI and
**http://127.0.0.1:8000/docs** for API documentation. Nginx forwards the UI's
`/api/*` requests to the gateway. Employee and Department remain accessible only
on the Docker network. The gateway uses `http://employee:8000` and
`http://department:8000`; Employee calls `http://department:8000` directly.
Compose waits for Department before Employee, then both the gateway and frontend.
All published ports bind to localhost for local development.

To customize host ports, copy `.env.example` to `.env` and edit
`FRONTEND_PORT` or `GATEWAY_PORT`. Docker Compose reads `.env`
automatically; internal service URLs are set in `compose.yaml`.

Stop containers while keeping data:

```bash
docker compose down
```

SQLite files are kept in two separate named Docker volumes. Removing those
volumes deletes the corresponding data.

## Example requests

These are Bash examples; on Windows, use Swagger UI to avoid shell quoting
differences. IDs below assume empty databases; otherwise use IDs returned by
your POST requests.

### 1. Create a department

```bash
curl -X POST http://127.0.0.1:8000/departments \
  -H "Content-Type: application/json" \
  -d '{"name":"Engineering","description":"Builds products"}'
```

Response: HTTP **201**

```json
{
  "name": "Engineering",
  "description": "Builds products",
  "id": 1
}
```

### 2. Create an employee

```bash
curl -X POST http://127.0.0.1:8000/employees \
  -H "Content-Type: application/json" \
  -d '{"name":"Alice Smith","email":"alice@example.com","job_title":"Software Engineer","department_id":1}'
```

The Employee service calls `GET /departments/1` using an httpx client, then
saves the employee only if the Department service returns valid department
data. The response is HTTP **201** with the employee and its generated `id`.

### 3. Fetch employee with department data

```bash
curl http://127.0.0.1:8000/employees/1/details
```

Response: HTTP **200**

```json
{
  "name": "Alice Smith",
  "email": "alice@example.com",
  "job_title": "Software Engineer",
  "department_id": 1,
  "id": 1,
  "department": {
    "id": 1,
    "name": "Engineering",
    "description": "Builds products"
  }
}
```

## API reference

All department and employee paths below are exposed through the gateway at
**http://127.0.0.1:8000** without an extra prefix. For example, use
`GET http://127.0.0.1:8000/employees`, not separate backend URLs.
The gateway `/health` endpoint reports gateway liveness.
Its `/docs` and `/openapi.json` describe both APIs. POST/PUT include editable
example bodies; detailed business field validation stays in the backend services.

### Department service (port 8002)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Process liveness |
| POST | `/departments` | Create department |
| GET | `/departments` | List departments |
| GET | `/departments/{id}` | Read department |
| PUT | `/departments/{id}` | Replace department |
| DELETE | `/departments/{id}` | Delete department |

### Employee service (port 8001)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Process liveness |
| POST | `/employees` | Validate department, then create employee |
| GET | `/employees` | List employees without remote calls |
| GET | `/employees/{id}` | Read employee without remote calls |
| GET | `/employees/{id}/details` | Read employee plus live department |
| PUT | `/employees/{id}` | Validate department, then replace employee |
| DELETE | `/employees/{id}` | Delete employee |

Both list endpoints accept `?offset=0&limit=100`, with a maximum limit of 100.
PUT uses the same body as POST, not a partial update. Successful deletion
returns **204** with no body. Names and job titles cannot be blank; emails
are validated. Department IDs must be positive.

### Error behavior

| Status | Meaning |
|---|---|
| 404 | Requested local employee or department does not exist |
| 422 | Invalid input, or employee POST/PUT references a missing department |
| 409 | Employee details reference a department that was deleted |
| 503 | Department request fails, times out, or returns invalid/unexpected data |
| 503 | Gateway cannot connect to an upstream service |
| 504 | Gateway request to an upstream service times out |

The httpx client is reused through application lifespan, has a five-second
timeout for network operations, and is closed during shutdown. Remote errors
are logged and surfaced, not hidden behind fake department data.
The gateway uses separate reusable async httpx clients with ten-second
network-operation timeouts, closed during shutdown. It forwards query strings
and JSON bodies to fixed upstreams, not arbitrary client-supplied URLs.
This is a JSON API gateway, not a general-purpose streaming or authentication proxy.

Deleting a department does not cascade to employees: the services deliberately
do not share a database or foreign key. Reassign or delete its employees first.
A department can also disappear between validation and saving an employee;
this learning project does not implement distributed transactions.
Basic employee reads, lists, and deletes still work when Department is down.
Health endpoints check process liveness, not database or dependency readiness.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Tests use temporary SQLite databases and mocked httpx transport: no running
servers or real HTTP requests are needed. They cover CRUD, input validation,
pagination, missing records, combined details, unavailable departments,
malformed responses, and ensuring failed validation does not save changes.
Gateway tests cover all eleven business routes, forwarding of methods, query
strings and JSON bodies, backend error preservation, timeouts, unavailable
upstreams, empty delete responses, and the unified documentation.
GitHub Actions runs the suite on Python 3.10 and 3.12.

## Upload to GitHub

First create an **empty** repository named `fastapi-employee-department` on
GitHub. Do not initialize that remote repository with a README or other files.
Open a terminal in this project folder, replace `YOUR_USERNAME`, and run:

```bash
git init
git add .
git commit -m "Add employee and department FastAPI microservices"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/fastapi-employee-department.git
git push -u origin main
```

Alternatively, if you have GitHub CLI installed and authenticated, use these
commands **instead** of the commands above:

```bash
git init
git add .
git commit -m "Add employee and department FastAPI microservices"
git branch -M main
gh repo create fastapi-employee-department --public --source=. --remote=origin --push
```

Use `--private` instead of `--public` if preferred. The included `.gitignore`
keeps virtual environments, databases, and `.env` out of Git.
Publishing source code to GitHub does **not** deploy the API servers.

## Scope

This is a local learning/demo project, not a public production deployment.
There is no authentication or authorization: anyone who can reach the API
can modify its data. It intentionally omits a frontend,
distributed transactions, migrations, and message queues to keep the example
small. Dependencies use bounded compatible ranges rather than a lock file.
Add production controls and choose a license before distributing for wider use.
