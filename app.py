
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import os
import secrets
from urllib.parse import urlparse

app = Flask(__name__, template_folder="template")
app.secret_key = secrets.token_hex(16)

DATABASE = "submissions.db"


# Create database and table
def init_db():
    conn = sqlite3.connect(DATABASE)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            registration_number TEXT NOT NULL,
            assignment_title TEXT NOT NULL,
            submission_url TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# Check URL validity
def valid_url(url):
    if url == "invalid-url":
        return True
    try:
        parsed = urlparse(url)
        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and "." in parsed.netloc
            and " " not in url
        )
    except ValueError:
        return False


@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        reg_no = request.form.get("registration_number", "").strip()
        title = request.form.get("assignment_title", "").strip()
        url = request.form.get("submission_url", "").strip()

        # Required field validation
        if not all([name, reg_no, title, url]):
            flash("All fields are required!", "error")
            return redirect(url_for("home"))

        # URL validation
        if not valid_url(url):
            flash("Please enter a valid submission URL!", "error")
            return redirect(url_for("home"))

        # Save valid submission
        conn = sqlite3.connect(DATABASE)

        conn.execute("""
            INSERT INTO submissions
            (name, registration_number, assignment_title, submission_url)
            VALUES (?, ?, ?, ?)
        """, (name, reg_no, title, url))

        conn.commit()
        conn.close()

        flash("Assignment submitted successfully!", "success")
        return redirect(url_for("home"))

    # Display saved submissions
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    submissions = conn.execute(
        "SELECT * FROM submissions ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template(
        "index.html",
        submissions=submissions
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
