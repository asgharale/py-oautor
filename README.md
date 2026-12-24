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

## Import the reference lesson

Use an OATutor checkout with its content sources and the generated problem pool. Run `node src/tools/preprocessProblemPool.js` from the OATutor checkout if the pool has not been generated. From PyOAutor, apply migrations and import the lesson.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py import_oatutor D:\PROJ\OATutor\OATutor --course "OpenStax: Elementary Algebra" --slug elementary-algebra --lesson 2WuEiR1X-8H3f-DqjgOgrf33
```

In Django Admin, enroll a student in the imported course. From Vue, open **Elementary Algebra**, select **Lesson 1.1**, and expand a problem. The importer keeps authored answers, scaffolds, and skill mappings for later phases. The lesson API currently sends prompts and choices to enrolled students.

Students can submit authored text, multiple-choice, and supported numeric answers. The backend records attempts and checks them against the exact displayed variant. For lessons with authored variable options, **Try another variant** selects a new seed without changing fixed questions. Existing content that requires symbolic, matrix, or other specialized equivalence is outside the current grading coverage.

Adaptive practice estimates mastery per student and lesson from the first graded attempt on each step. Retries can complete a step without adding another mastery observation. Previously saved attempts contribute automatically. The tutor ranks unfinished problems by the product of their skill mastery estimates and selects from the lowest-ranked tie. It stops at mastery or when eligible problems run out. Problem recycling is outside the current grading coverage.

The learner interface defaults to Persian and right-to-left layout. The language switch remembers English or Persian on the device. Math stays left-to-right, and grading accepts Persian and Arabic-Indic digits and separators. Lesson 1.1 has Persian titles, prompts, and option labels for all 30 problems, plus the rounding hint and scaffold sequence. Other authored help and courses use their source language where no translation is defined. Grading still uses the original option values.

Open **Hints** on a question to use its authored default pathway. Opening a hint unlocks dependent items. A scaffold must be answered correctly to unlock its dependents. Help progress is saved per student and variant. Opening a hint before the first graded answer causes BKT to treat that first answer as an incorrect observation, even when the answer completes the step.
