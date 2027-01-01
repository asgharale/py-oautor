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

The learner interface defaults to Persian and right-to-left layout. The language switch remembers English or Persian on the device. Math stays left-to-right, and grading accepts Persian and Arabic-Indic digits and separators. Lesson 1.1 has Persian titles, prompts, option labels, and authored help for all 30 problems. Other courses use their source language where no translation is defined. Grading still uses the original option values.

Open **Hints** on a question to use its authored default pathway. Opening a hint unlocks dependent items. A scaffold must be answered correctly to unlock its dependents. Help progress is saved per student and variant. Opening a hint before the first graded answer causes BKT to treat that first answer as an incorrect observation, even when the answer completes the step.

## Staff tools and lesson experiments

Django Admin uses Persian and right-to-left layout. Staff with the appropriate view permissions can filter tutor events and export selected rows as UTF-8 CSV. The enrollment list exports lesson progress for selected students. Event rows track lesson opens, graded attempts, help use, mastery, and experiment assignments. They omit submitted answer text.

To run an A/B experiment, create two lessons in the same course. In Django Admin, select the two lessons and the B allocation percentage, enable the experiment, and share its common lesson link. The existing course enrollment controls access. Each student's first access to the common link saves their branch, which remains stable if the allocation percentage changes. The alternate branch is hidden from the course list while the experiment is active.

## Class assessments and targeted practice

1. Create a course for the class and enroll the students. Use a separate course when two classes need separate rosters.
2. In the Django admin, open **آزمون و تمرین کلاس** and create a learning cycle. Set the opening times for both tests and the closing time for the posttest. Leave **شروع تمرین گروهی** blank for immediate practice after each student completes the pretest. Set it to enforce a shared cutoff instead. The posttest always starts at its scheduled time.
3. Open the cycle's workspace and download the CSV template. Enter one question per row. Use `pre`, `practice`, or `post` in the `phase` column, and use the exact same skill name each time you tag the same skill. Use `arithmetic` for mathematical equivalence and `string` for fixed text. Keep pretest and posttest items distinct and comparable in difficulty, and give them the same number of questions per skill. A cycle accepts up to 3,000 rows, including all three phases.
4. Upload the bank or choose **استفاده از بانک آمادهٔ دنباله‌ها** in an empty draft. The preset has 6 pretest items, 21 practice items per skill for three skills, and 6 posttest items. Activate the cycle. Students open **آزمون و تمرین کلاس** on the course page. Both tests record first submissions without hints or item-level feedback.
5. In the workspace, open a student's report for their initial diagnosis, daily activity, BKT estimate and score changes. Each pretest error puts that skill in the target set. A fully correct skill with at least two answers is marked as a strength. Score changes require both sets for that skill to be complete.

The app serves up to three unseen items per Tehran calendar day, starting with the lowest BKT estimate among targets below 95%. Hinted answers count toward the daily limit but do not update mastery. After mastery, one daily review item comes from the same targets. With a perfect pretest, review covers assessed skills. Practice stops when eligible items run out or the posttest opens. Students receive items in the course page, without external notifications.

The existing AI drafting and review tools can help teachers prepare questions. To use those questions in a cycle, review them and add them to its CSV. The cycle selects from this bank with BKT.

## Balochat production routes


PyOAutor serves the root of `balochat.ir` and `www.balochat.ir`. Copylover uses `/copylover/` on both hosts and is routed by `/etc/nginx/snippets/copylover-balochat.conf`. Keep that include in the enabled Balochat site file. After checking out the reviewed release under `/opt/pyoautor`, run `sh scripts/deploy-balochat.sh <short-revision>`. It updates PyOAutor's own service and static files and checks both sites before and after deployment.

## Persian AI tutor

The tutor uses an OpenAI-compatible Chat Completions endpoint. Set `OPENAI_API_KEY` and `PYOAUTOR_AI_MODEL` in the backend environment, or in `/etc/pyoautor/app.env` on balochat.ir, and restart the PyOAutor service. Optionally set `PYOAUTOR_AI_BASE_URL` to an approved HTTPS provider base URL ending in its API version. The default is `https://api.openai.com/v1`. Keep credentials on the server. With no provider configured, the existing authored hints remain available and no AI requests are made.

The tutor receives the visible problem, a lesson mastery percentage, and recent messages for the current step. PyOAutor omits learner account identifiers and authored answer keys from the request. Tutor messages are saved for that student's conversation, and event exports record usage metadata. Learners can make up to 12 requests per hour per course enrollment. Getting an AI reply before the first graded answer affects mastery credit in the same way as using an authored hint.

## Persian read-aloud

Install the optional Python dependencies from `requirements-tts.txt`. Download a Persian Piper voice, for example `python -m piper_tts.download_voices --data-dir /opt/pyoautor/.venv/voices fa_IR-ganji-medium`. Set `PYOAUTOR_TTS_MODEL` to the absolute path of the ONNX file. Its matching ONNX JSON must be in the same directory. Restart Django after configuration. The [Ganji voice model card](https://huggingface.co/rhasspy/piper-voices/blob/main/fa/fa_IR/ganji/medium/MODEL_CARD) identifies the voice as Iranian Persian and CC0.

Once installed, the read-aloud engine runs locally without a speech API. It reads the reference lesson introduction, prompts, choices, and opened hints and scaffolds. The backend builds narration from the same Persian curriculum text and expands numbers and common math symbols. Audio controls are shown when a voice is configured for the reference lesson.

## Canvas launch pilot

Register PyOAutor as an LTI 1.3 tool for a Canvas test course. Set the OIDC initiation URL to
`https://balochat.ir/api/canvas/login/` and set both the target link and allowed redirect URI to
`https://balochat.ir/api/canvas/launch/`. Open the external tool in a new tab to use the ordinary
PyOAutor session cookie. This pilot supports resource-link launches for students.

Set the following server variables in `/etc/pyoautor/app.env` and restart PyOAutor. Use the exact
issuer, authorization URL, and platform JWKS URL from the chosen Canvas environment.

| Variable suffix after `PYOAUTOR_CANVAS_` | Value |
|---|---|
| `ISSUER`, `AUTHORIZATION`, `JWKS` | Canvas platform issuer, authorization endpoint, and public key set URL |
| `CLIENT_ID`, `DEPLOYMENT` | Canvas developer key client ID and installation deployment ID |
| `LAUNCH` | Exact target and redirect URL above |
| `COURSE`, `LESSON` | `elementary-algebra` and `2WuEiR1X-8H3f-DqjgOgrf33` for the Persian pilot |

A valid learner launch creates a separate passwordless PyOAutor account and enrolls it in the configured
course. Launches stay disabled until these settings are present. Assignment linking, launch in an iframe,
Deep Linking, and grade passback are outside this pilot. See the [Canvas LTI launch documentation](https://www.oauth.instructure.com/doc/api/file.lti_launch_overview.html).

## Production backups and monitoring

On balochat.ir, install the units from the deployed checkout as root:

```sh
cd /opt/pyoautor
install -m 644 scripts/pyoautor-ops@.service scripts/pyoautor-backup.timer scripts/pyoautor-monitor.timer /etc/systemd/system/
systemctl daemon-reload
systemctl start pyoautor-ops@backup.service
systemctl enable --now pyoautor-backup.timer pyoautor-monitor.timer
systemctl start pyoautor-ops@monitor.service
```

Daily backups at 00:30 UTC include a PostgreSQL custom dump, Django environment, Git revision and SHA-256 manifest. The backup directory under /var/backups/pyoautor is root-only. Completed backups expire after seven days. These copies share the production disk. Host-loss recovery requires a separate private backup destination.

Run `sh scripts/operate-balochat.sh restore-test /var/backups/pyoautor/backup-TIMESTAMP` to validate the manifest, restore into a temporary local database, and check the demo lesson and enrollment. The drill drops its temporary database on exit.

The five-minute monitor checks Gunicorn, a PostgreSQL lesson query, backup freshness, both public hostnames and Copylover. Inspect results with `journalctl -u pyoautor-ops@monitor.service` and `systemctl list-timers 'pyoautor-*'`. Alerts are recorded on the server. An external notification channel needs a recipient.
