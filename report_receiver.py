import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

from flask import Flask, request
from werkzeug.exceptions import BadRequest

app = Flask(__name__)
PROJECT_DIR = Path(__file__).resolve().parent
REPORT_DIR = PROJECT_DIR / "reports"
LATEST_REPORT = PROJECT_DIR / "testreport.json"
storage_lock = Lock()


@app.get("/health")
def health():
    return "Report receiver is running"


@app.post("/report")
def receive_report():
    if not request.is_json:
        return {"error": "Content-Type must be application/json"}, 415

    try:
        report = request.get_json()
    except BadRequest:
        return {"error": "Malformed JSON"}, 400

    if not isinstance(report, dict):
        return {"error": "Report must be a JSON object"}, 400

    try:
        content = json.dumps(report, indent=4, allow_nan=False) + "\n"
    except ValueError:
        return {"error": "Report contains invalid JSON values"}, 400

    # Generate all path components locally, independent of the request body.
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report_id = f"{timestamp}-{uuid4().hex}"
    archive = REPORT_DIR / f"{report_id}.json"
    pending = PROJECT_DIR / f".testreport-{report_id}.tmp"

    with storage_lock:
        REPORT_DIR.mkdir(exist_ok=True)
        try:
            pending.write_text(content, encoding="utf-8")
            with archive.open("x", encoding="utf-8") as file:
                file.write(content)
            pending.replace(LATEST_REPORT)
        finally:
            pending.unlink(missing_ok=True)

    build = {}
    for key in ("job_name", "build_number", "build_id", "pipeline_run_id", "overall_status", "synthetic"):
        value = report.get(key)
        if isinstance(value, (str, int, bool)):
            build[key] = value[:120] if isinstance(value, str) else value
    print(f"Report received {archive.name} {json.dumps(build)}", flush=True)
    return "Report received successfully"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=False, use_reloader=False)
