# Jenkins Pipeline Automation and Controller-Agent Architecture

**Hammad Khan | SP23-BCS-006 | CSC418 DevOps for Cloud Computing**
**Instructor** Babar Shazad

This project reuses the Flask University Assignment Submission Portal for DevOps Assignment 3. The portal accepts a student name, registration number, assignment title, and submission URL. It rejects missing fields and invalid URLs, saves valid submissions to a local SQLite database, and displays saved submissions newest first.

## Windows setup

Open PowerShell in the repository root. The working copy was verified with Python 3.11.7, Flask 3.1.3, and pytest 9.2.0. Install the pinned dependencies into an isolated virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run the portal

```powershell
.\.venv\Scripts\python.exe -c "import app; app.init_db()"
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Open http://127.0.0.1:5000/. The initialization command creates the local `submissions.db` if needed.

## Run the automated tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v --junitxml=evidence/pytest-report.xml
```

The tests use temporary SQLite databases. They verify that a valid submission is saved and displayed, a missing registration number is rejected, and an invalid URL is rejected without saving a record.

## Run the Flask report receiver

Start the receiver in a separate Windows PowerShell terminal, outside Docker.

```powershell
.\.venv\Scripts\python.exe -u report_receiver.py
```

The receiver binds to `0.0.0.0:5001` with debug mode and automatic reloading disabled. Its local health endpoint is `GET http://127.0.0.1:5001/health`. The planned Jenkins Agent sends JSON objects to `POST http://host.docker.internal:5001/report` with `Content-Type: application/json`.

The latest accepted payload is written to `testreport.json`. Each accepted payload is also archived in `reports/` with a server-generated timestamp and UUID. Successful and failed build payloads are stored as received. Keep the receiver on the host and avoid exposing it through a public tunnel.

## Planned Jenkins automation

Jenkins setup, agent configuration, and pipeline implementation are pending. The planned Docker-based Controller will use host port 8081 and schedule work on a separate Jenkins Agent. The Agent will check out this repository, install Python dependencies, execute pytest, generate JUnit XML, and send the resulting JSON report to the Windows receiver. SCM polling will check for changes in `main` and trigger a build when Jenkins detects a new revision.
