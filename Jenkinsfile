def generateReport() {
    sh 'mkdir -p evidence && python3 scripts/generate_test_report.py evidence'
}

def archiveEvidence() {
    archiveArtifacts artifacts: 'evidence/*', allowEmptyArchive: false, fingerprint: true
    env.EVIDENCE_ARCHIVED = 'yes'
}

def deliverReport() {
    env.REPORT_ATTEMPTED = 'yes'
    sh '''#!/bin/sh
        set -eu
        status=$(curl --silent --show-error --fail-with-body --connect-timeout 5 --max-time 20 \
            --output /dev/null --write-out '%{http_code}' \
            --header 'Content-Type: application/json' \
            --data-binary @evidence/testreport.json \
            http://host.docker.internal:5001/report) || {
                printf 'Report delivery failed (HTTP %s)\\n' "$status" >&2
                exit 1
            }
        case "$status" in
            2[0-9][0-9]) printf 'Receiver accepted the report (HTTP %s)\\n' "$status" ;;
            *) printf 'Receiver returned unexpected HTTP %s\\n' "$status" >&2; exit 1 ;;
        esac
    '''
}

pipeline {
    agent { label 'sp23-bcs-006-linux' }
    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
        disableRestartFromStage()
        timeout(time: 20, unit: 'MINUTES')
    }
    triggers { pollSCM('* * * * *') }

    stages {
        stage('Checkout') {
            steps {
                deleteDir()
                script {
                    env.EVIDENCE_FRESH = 'yes'
                    env.REPORT_STAGE = 'Checkout'
                    checkout scm
                    sh 'mkdir -p evidence'
                    env.CHECKED_OUT_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    echo "Checked out ${env.CHECKED_OUT_SHA}"
                }
            }
        }
        stage('Environment Check') {
            steps {
                script { env.REPORT_STAGE = 'Environment Check' }
                sh '''#!/bin/sh
                    set -eu
                    test "$NODE_NAME" = 'sp23-bcs-006-linux'
                    {
                        printf 'JOB_NAME=%s\\nBUILD_NUMBER=%s\\nNODE_NAME=%s\\nWORKSPACE=%s\\nBUILD_URL=%s\\nGIT_COMMIT=%s\\n' \
                            "$JOB_NAME" "$BUILD_NUMBER" "$NODE_NAME" "$WORKSPACE" "$BUILD_URL" "$CHECKED_OUT_SHA"
                        printf 'BUILD_TIMESTAMP='
                        date -u '+%Y-%m-%dT%H:%M:%SZ'
                        python3 --version
                        git --version
                        java -version
                    } > evidence/build-environment.txt 2>&1
                    cat evidence/build-environment.txt
                '''
            }
        }
        stage('Install Dependencies') {
            steps {
                script { env.REPORT_STAGE = 'Install Dependencies' }
                sh '''#!/bin/sh
                    set -eu
                    python3 -m venv .venv
                    .venv/bin/python -m pip --disable-pip-version-check --timeout 30 --retries 2 install -r requirements.txt
                '''
            }
        }
        stage('Test') {
            steps {
                script {
                    env.REPORT_STAGE = 'Test'
                    int pytestExit = sh(returnStatus: true, script: '''#!/bin/sh
                        set -eu
                        date -u '+%Y-%m-%dT%H:%M:%SZ' > evidence/test-timestamp.txt
                        status=0
                        .venv/bin/python -m pytest -v tests/test_app.py --junitxml=evidence/pytest-report.xml \
                            > evidence/pytest.log 2>&1 || status=$?
                        printf '%s\\n' "$status" > evidence/pytest-exit-code.txt
                        cat evidence/pytest.log
                        exit "$status"
                    ''')
                    echo "Test shell exit code: ${pytestExit}"
                }
            }
        }
        stage('Generate Report') {
            steps {
                script {
                    env.REPORT_STAGE = 'Generate Report'
                    generateReport()
                }
            }
        }
        stage('Archive Artifacts') {
            steps {
                script {
                    env.REPORT_STAGE = 'Archive Artifacts'
                    archiveEvidence()
                    if (readFile('evidence/junit-available.txt').trim() == 'yes') {
                        junit testResults: 'evidence/pytest-report.xml',
                              skipMarkingBuildUnstable: true, skipPublishingChecks: true
                    }
                }
            }
        }
        stage('Send Report') {
            steps {
                script {
                    env.REPORT_STAGE = 'Send Report'
                    deliverReport()
                    if (readFile('evidence/report-status.txt').trim() != 'success') {
                        error('Pytest or result validation failed. See the archived test log and JSON report.')
                    }
                }
            }
        }
    }
    post {
        always {
            script {
                if (env.EVIDENCE_FRESH == 'yes') {
                    if (!fileExists('evidence/testreport.json')) {
                        catchError(buildResult: 'FAILURE', catchInterruptions: false,
                                   message: 'Could not generate the standard fallback report') {
                            if (fileExists('scripts/generate_test_report.py')) {
                                generateReport()
                            }
                        }
                        if (!fileExists('evidence/testreport.json')) {
                            catchError(buildResult: 'FAILURE', catchInterruptions: false,
                                       message: 'Could not write the minimal diagnostic report') {
                                sh '''#!/bin/sh
                                    set -eu
                                    python3 - <<'PY'
import json
import os
from datetime import datetime, timezone
from pathlib import Path

directory = Path("evidence")
directory.mkdir(exist_ok=True)
exit_file = directory / "pytest-exit-code.txt"
try:
    pytest_exit = int(exit_file.read_text())
except (OSError, ValueError):
    pytest_exit = None

report = {
    "registration_number": "SP23-BCS-006",
    "job_name": os.getenv("JOB_NAME"),
    "build_number": os.getenv("BUILD_NUMBER"),
    "agent_name": os.getenv("NODE_NAME"),
    "build_url": os.getenv("BUILD_URL"),
    "git_commit_sha": os.getenv("CHECKED_OUT_SHA"),
    "execution_timestamp": datetime.now(timezone.utc).isoformat(),
    "total_tests": None, "passed_tests": None, "failed_tests": None,
    "errors": None, "skipped_tests": None, "tests": None,
    "pytest_exit_code": pytest_exit,
    "overall_status": "infrastructure_error",
    "diagnostic": f"Report generator unavailable during {os.getenv('REPORT_STAGE', 'initialization')}",
}
pending = directory / "testreport.json.tmp"
pending.write_text(json.dumps(report, indent=2), encoding="utf-8")
pending.replace(directory / "testreport.json")
PY
                                '''
                            }
                        }
                    }
                    if (env.EVIDENCE_ARCHIVED != 'yes') {
                        catchError(buildResult: 'FAILURE', catchInterruptions: false,
                                   message: 'Fallback artifact archiving failed') {
                            archiveEvidence()
                        }
                    }
                    if (env.REPORT_ATTEMPTED != 'yes' && fileExists('evidence/testreport.json')) {
                        catchError(buildResult: 'FAILURE', catchInterruptions: false,
                                   message: 'Fallback report delivery failed') {
                            deliverReport()
                        }
                    }
                }
            }
        }
    }
}
