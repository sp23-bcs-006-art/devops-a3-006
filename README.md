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

## Jenkins Controller and Agent

The Controller uses the official Jenkins LTS image `jenkins/jenkins:2.580.3-jdk21`.
The custom Agent uses the official Debian inbound Agent base
`jenkins/inbound-agent:3396.ve02b_5cde31b_2-5-jdk21`. Both were verified with Eclipse Temurin 21.0.13.1.
See the [Jenkins Java support policy](https://www.jenkins.io/doc/book/platform-information/support-policy-java/).

| Service | Container | CPU limit | RAM limit | JVM heap | Persistent volume | Container path |
| --- | --- | --- | --- | --- | --- | --- |
| Controller | `sp23-bcs-006-jenkins-controller` | 1 CPU | 1024 MiB | 128-512 MiB | `sp23-bcs-006-jenkins-home` | `/var/jenkins_home` |
| Agent | `sp23-bcs-006-jenkins-agent` | 1 CPU | 768 MiB | 64-256 MiB | `sp23-bcs-006-agent-workspace` | `/home/jenkins/agent` |

The running Agent was verified with Remoting 3396.ve02b_5cde31b_2, Python 3.13.5, pip 25.1.1, Git 2.47.3, and curl 8.14.1.

The services share `sp23-bcs-006-jenkins-network`. The Controller UI binds to
`127.0.0.1:8081`. The Agent uses an inbound WebSocket connection to
`http://controller:8080` on the Docker network. The Agent runs as the non-root
`jenkins` user (UID and GID 1000) and has Python, pip, virtual environment support, Git, and curl. The base image's unused `/home/jenkins/.jenkins` mount uses temporary storage. The dedicated workspace is the Agent's persistent volume.

### Initialize the Controller

```powershell
docker compose config --quiet
docker compose up -d controller
docker compose ps controller
```

Open http://localhost:8081/ and complete the setup wizard. In a private local PowerShell
session, copy the unlock password directly to your clipboard.

```powershell
docker compose exec -T controller cat /var/jenkins_home/secrets/initialAdminPassword | Set-Clipboard
```

Choose **Select plugins to install** and clear the suggested selection. Select
**Pipeline**, **Pipeline: Declarative**, **Git**, **GitHub**, **Credentials**,
and **JUnit** if they are listed. The installer resolves required dependencies.
If any are missing from the wizard, install them after signing in at
**Manage Jenkins > Plugins > Available plugins**. The plugin IDs are
`workflow-aggregator`, `pipeline-model-definition`, `git`, `github`,
`credentials`, and `junit`. Create a named administrator and use
`http://localhost:8081/` as the Jenkins URL. Clear the clipboard after pasting
the unlock password. In **Manage Jenkins > Nodes > Built-In Node > Configure**,
set **Number of executors** to **0** and save.

### Configure and start the Agent

In **Manage Jenkins > Nodes > New Node**, create a **Permanent Agent** with these values.

| Setting | Value |
| --- | --- |
| Node name and label | `sp23-bcs-006-linux` |
| Number of executors | `1` |
| Remote root directory | `/home/jenkins/agent` |
| Usage | Only build jobs with label expressions matching this node |
| Launch method | Launch agent by connecting it to the controller |
| Transport | WebSocket |

Copy only the Agent secret from its Jenkins launch instructions. In a private
PowerShell session at the repository root, save it directly from your clipboard
to the ignored Compose secret file. Keep the launch instructions and secret
out of screenshots.

```powershell
New-Item -ItemType Directory -Path secrets -Force | Out-Null
$agentConnectionSecret = (Get-Clipboard -Raw).Trim()
if ($agentConnectionSecret -notmatch '^[0-9a-fA-F]{64}$') { throw 'Copy the Agent secret first.' }
[IO.File]::WriteAllText((Join-Path $PWD.Path 'secrets/jenkins-agent-secret'), $agentConnectionSecret)
Remove-Variable agentConnectionSecret
Set-Clipboard ' '
docker compose --profile agent up -d --build
docker compose --profile agent ps
docker compose exec -T agent curl -fsS http://host.docker.internal:5001/health
```

Confirm the Agent is online at
http://localhost:8081/computer/sp23-bcs-006-linux/. Start the Windows report
receiver before running the Agent health check.

### Verified runtime configuration

The Controller is initialized with authentication and CSRF protection enabled.
Its built-in node has zero executors. The permanent Agent
`sp23-bcs-006-linux` is online over WebSocket with one executor, label
`sp23-bcs-006-linux`, and exclusive label-based usage. Docker inspection
confirmed the CPU and memory limits, both named volumes, and shared network.
The running Agent created a virtual environment inside its mounted workspace.
Its health request to the Windows receiver returned HTTP 200 and
`Report receiver is running`.

| Enabled plugin | Verified version |
| --- | --- |
| Pipeline (`workflow-aggregator`) | `608.v67378e9d3db_1` |
| Pipeline: Declarative (`pipeline-model-definition`) | `2.2293.v6e7193cec599` |
| Git (`git`) | `5.11.0` |
| GitHub (`github`) | `1.48.0` |
| Credentials (`credentials`) | `1522.v3c31b_8ea_06fe` |
| JUnit (`junit`) | `1458.1460.vd53b_087eeb_2c` |

## Planned pipeline automation

The future job `sp23-bcs-006-assignment-pipeline` will use SCM polling on
`main` and schedule builds on the `sp23-bcs-006-linux` Agent. It will
install dependencies in a virtual environment, run pytest, publish JUnit XML,
and send the JSON report to the Windows receiver. Pipeline configuration and
end-to-end build verification are pending.
