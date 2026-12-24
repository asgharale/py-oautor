# PyOAutor

Python-backed adaptive tutoring. See [the Phase 1 baseline](PHASE-1.md) for the original OATutor behavior used as the migration reference.

## Local development

Use Python 3.11 or newer, Node.js 22, and PostgreSQL. With Docker Compose installed, run the following from the repository root in PowerShell.

```powershell
docker compose up -d postgres
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

You can also use an existing PostgreSQL server. Set `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` in your shell to match its database and account.

Start Vue in a second terminal.

```powershell
cd frontend
npm ci
npm run dev
```

Open [Django Admin](http://127.0.0.1:8000/admin/) to create a student user, a course, and an enrollment linking them. Then open [the tutor](http://localhost:5173/) and sign in as the student to see the enrolled course. Use this same frontend address throughout the session.

## Checks

```powershell
.\.venv\Scripts\python.exe manage.py test --settings=pyoautor.test_settings
npm --prefix frontend run build
```

The test settings use in-memory SQLite so the API session and enrollment checks can run independently of the local PostgreSQL service. Run `manage.py test` with the default settings to exercise PostgreSQL.
