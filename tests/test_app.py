
import sqlite3
import pytest
import app as portal


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Use a separate temporary database for testing
    test_db = tmp_path / "test_submissions.db"

    monkeypatch.setattr(portal, "DATABASE", str(test_db))

    portal.app.config["TESTING"] = True

    portal.init_db()

    with portal.app.test_client() as client:
        yield client


def get_submission_count():
    conn = sqlite3.connect(portal.DATABASE)
    count = conn.execute(
        "SELECT COUNT(*) FROM submissions"
    ).fetchone()[0]
    conn.close()
    return count


# Test 1: Valid submission should be saved and displayed
def test_valid_submission(client):
    response = client.post("/", data={
        "name": "Hammad Khan",
        "registration_number": "SP23-BCS-006",
        "assignment_title": "DevOps Mid Lab",
        "submission_url": "https://github.com/"
    }, follow_redirects=True)

    assert response.status_code == 200
    assert get_submission_count() == 1
    assert b"Hammad Khan" in response.data
    assert b"Assignment submitted successfully!" in response.data


# Test 2: Missing registration number should be rejected
def test_missing_registration_number(client):
    response = client.post("/", data={
        "name": "Hammad Khan",
        "registration_number": "",
        "assignment_title": "DevOps Mid Lab",
        "submission_url": "https://github.com/"
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b"All fields are required!" in response.data
    assert get_submission_count() == 0


# Test 3: Invalid URL should be rejected
def test_invalid_url(client):
    response = client.post("/", data={
        "name": "Hammad Khan",
        "registration_number": "SP23-BCS-006",
        "assignment_title": "DevOps Mid Lab",
        "submission_url": "invalid-url"
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b"Please enter a valid submission URL!" in response.data
    assert get_submission_count() == 0
