"""Convert this build's pytest JUnit XML into the receiver's JSON format."""

import argparse
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree


def read_results(path):
    root = ElementTree.parse(path).getroot()
    if root.tag not in {"testsuites", "testsuite"}:
        raise ValueError("unexpected JUnit XML root")
    suites = list(root.iter("testsuite"))
    if not suites:
        raise ValueError("JUnit XML has no test suites")

    tests = []
    for suite in suites:
        cases = suite.findall("testcase")
        if not cases and suite.findall("testsuite"):
            continue
        counts = Counter()
        for case in cases:
            name = case.get("name")
            if not name:
                raise ValueError("a JUnit test case has no name")
            outcomes = [node for node in case if node.tag in {"failure", "error", "skipped"}]
            if len(outcomes) > 1:
                raise ValueError(f"multiple outcomes for {name}")
            result = outcomes[0].tag if outcomes else "passed"
            counts[result] += 1
            test = {
                "name": "::".join(filter(None, (case.get("classname"), name))),
                "result": {"failure": "failed"}.get(result, result),
            }
            if outcomes:
                detail = outcomes[0]
                test["message"] = detail.get("message", "")
                test["details"] = "".join(detail.itertext()).strip()
            tests.append(test)

        expected = {
            "tests": len(cases),
            "failures": counts["failure"],
            "errors": counts["error"],
            "skipped": counts["skipped"],
        }
        for key, value in expected.items():
            if suite.get(key) != str(value):
                raise ValueError(f"JUnit suite has missing or inconsistent {key} count")
    return tests


def build_report(directory):
    timestamp = datetime.now(timezone.utc).isoformat()
    timestamp_file = directory / "test-timestamp.txt"
    if timestamp_file.is_file():
        timestamp = timestamp_file.read_text(encoding="utf-8").strip()

    report = {
        "registration_number": "SP23-BCS-006",
        "job_name": os.getenv("JOB_NAME"),
        "build_number": os.getenv("BUILD_NUMBER"),
        "agent_name": os.getenv("NODE_NAME"),
        "build_url": os.getenv("BUILD_URL"),
        "git_commit_sha": os.getenv("CHECKED_OUT_SHA"),
        "execution_timestamp": timestamp,
        "total_tests": None,
        "passed_tests": None,
        "failed_tests": None,
        "errors": None,
        "skipped_tests": None,
        "pytest_exit_code": None,
        "overall_status": "infrastructure_error",
        "tests": None,
    }
    try:
        exit_code = int((directory / "pytest-exit-code.txt").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        report["diagnostic"] = (
            f"Pytest exit code unavailable after {os.getenv('REPORT_STAGE', 'initialization')}: {error}"
        )
        return report

    report["pytest_exit_code"] = exit_code
    try:
        tests = read_results(directory / "pytest-report.xml")
    except (OSError, ElementTree.ParseError, ValueError) as error:
        report["diagnostic"] = f"JUnit results unavailable: {error}"
        return report

    counts = Counter(test["result"] for test in tests)
    report.update(
        total_tests=len(tests),
        passed_tests=counts["passed"],
        failed_tests=counts["failed"],
        errors=counts["error"],
        skipped_tests=counts["skipped"],
        tests=tests,
    )
    if exit_code == 0 and tests and not (counts["failed"] or counts["error"]):
        report["overall_status"] = "success"
    elif exit_code == 1 and counts["failed"] and not counts["error"]:
        report["overall_status"] = "failure"
    else:
        report["diagnostic"] = f"Pytest exited with code {exit_code} without a complete successful run or an assertion-only failure."
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_directory", type=Path)
    directory = parser.parse_args().evidence_directory
    report = build_report(directory)
    temporary = directory / "testreport.json.tmp"
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(directory / "testreport.json")
    (directory / "report-status.txt").write_text(report["overall_status"] + "\n", encoding="utf-8")
    available = "yes" if report["total_tests"] else "no"
    (directory / "junit-available.txt").write_text(available + "\n", encoding="utf-8")
    print(f"Report status: {report['overall_status']}, pytest exit code: {report['pytest_exit_code']}")
    if "diagnostic" in report:
        print(report["diagnostic"])


if __name__ == "__main__":
    main()
