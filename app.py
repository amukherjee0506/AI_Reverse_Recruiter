#!/usr/bin/env python3
"""
Flask web app: upload a resume, scrape matching jobs, and browse/manage results.
"""

import csv
import os
import threading
import time
import webbrowser

import pandas as pd
from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

from main import ALL_SITES, DEFAULT_SITES, JOBS_CSV, run_job_search
from resume_parser import ResumeParser

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10MB resume uploads

UPLOAD_DIR = "resumes"
ALLOWED_EXTENSIONS = {".pdf", ".docx"}

SCAN_STATE_LOCK = threading.Lock()
SCAN_STATE = {"status": "idle", "message": "", "found": 0, "error": None}


def _set_scan_state(**kwargs):
    with SCAN_STATE_LOCK:
        SCAN_STATE.update(kwargs)


def _get_scan_state():
    with SCAN_STATE_LOCK:
        return dict(SCAN_STATE)


def load_jobs_data():
    """Load jobs data from CSV file"""
    try:
        if os.path.exists(JOBS_CSV):
            df = pd.read_csv(JOBS_CSV)
            return df
        else:
            return pd.DataFrame()
    except Exception as e:
        print(f"Error loading jobs data: {e}")
        return pd.DataFrame()


def open_url_in_browser(url):
    """Open URL in browser with a small delay"""
    time.sleep(0.5)  # Small delay to prevent overwhelming the browser
    webbrowser.open_new_tab(url)


def _run_scan(resume_path, sites, location_override, target_count):
    """Background worker: parse the resume, scrape matching jobs, save results."""
    try:
        _set_scan_state(status="running", message="Parsing resume...", error=None)
        profile = ResumeParser(resume_path).parse()

        search_term = profile["search_terms"][0]
        location = location_override or profile.get("location")
        is_remote = profile.get("is_remote", False)
        parsed_with = "Claude" if profile.get("parsed_with") == "claude" else "local keyword matching (no AI credit — set ANTHROPIC_API_KEY for smarter parsing)"

        _set_scan_state(message=f'Parsed with {parsed_with}. Searching {", ".join(sites)} for "{search_term}"...')
        jobs = run_job_search(
            search_term=search_term,
            location=location,
            sites=sites,
            target_count=target_count,
            is_remote=is_remote,
            resume_skills=profile.get("skills", []),
            resume_titles=profile.get("search_terms", []),
        )
        _set_scan_state(status="done", message=f"Found {len(jobs)} total jobs.", found=len(jobs), error=None)
    except Exception as e:
        print(f"Scan failed: {e}")
        _set_scan_state(status="error", message=str(e), error=str(e))


@app.route("/")
def index():
    """Main page showing all jobs"""
    jobs_df = load_jobs_data()

    if jobs_df.empty:
        return render_template(
            "index.html",
            jobs=[],
            message="No jobs found. Upload a resume above to start searching!",
            all_sites=ALL_SITES,
            default_sites=DEFAULT_SITES,
        )

    if "applied" not in jobs_df.columns:
        jobs_df["applied"] = False

    unapplied_jobs_df = jobs_df[jobs_df["applied"] != True]

    if "match_score" in unapplied_jobs_df.columns:
        unapplied_jobs_df = unapplied_jobs_df.copy()
        unapplied_jobs_df["match_score"] = unapplied_jobs_df["match_score"].fillna(0)
        unapplied_jobs_df = unapplied_jobs_df.sort_values("match_score", ascending=False)

    jobs = unapplied_jobs_df.to_dict("records")

    url_col = None
    for possible_col in ["job_url", "job_url_direct", "url", "Job URL"]:
        if possible_col in jobs_df.columns:
            url_col = possible_col
            break

    return render_template(
        "index.html",
        jobs=jobs,
        url_column=url_col,
        total_jobs=len(jobs),
        all_sites=ALL_SITES,
        default_sites=DEFAULT_SITES,
    )


@app.route("/scan", methods=["POST"])
def start_scan():
    """Upload a resume and kick off a background parse + scrape."""
    if _get_scan_state().get("status") == "running":
        return jsonify({"error": "A scan is already running"}), 409

    resume_file = request.files.get("resume")
    if not resume_file or resume_file.filename == "":
        return jsonify({"error": "No resume file uploaded"}), 400

    filename = secure_filename(resume_file.filename)
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Only .pdf and .docx resumes are supported"}), 400

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    saved_path = os.path.join(UPLOAD_DIR, f"{int(time.time())}_{filename}")
    resume_file.save(saved_path)

    sites = [s.strip() for s in request.form.get("sites", "").split(",") if s.strip()]
    sites = [s for s in sites if s in ALL_SITES] or DEFAULT_SITES
    location_override = request.form.get("location") or None
    try:
        target_count = int(request.form.get("target_count", 15))
    except ValueError:
        target_count = 15

    _set_scan_state(status="running", message="Starting scan...", found=0, error=None)

    thread = threading.Thread(target=_run_scan, args=(saved_path, sites, location_override, target_count))
    thread.daemon = True
    thread.start()

    return jsonify({"message": "Scan started"})


@app.route("/scan/status")
def scan_status():
    return jsonify(_get_scan_state())


@app.route("/open_job/<int:job_index>")
def open_job(job_index):
    """Open a specific job URL in browser"""
    jobs_df = load_jobs_data()

    if jobs_df.empty or job_index >= len(jobs_df):
        return jsonify({"error": "Job not found"}), 404

    url_col = None
    for possible_col in ["job_url", "job_url_direct", "url", "Job URL"]:
        if possible_col in jobs_df.columns:
            url_col = possible_col
            break

    if not url_col or pd.isna(jobs_df.iloc[job_index][url_col]):
        return jsonify({"error": "No URL found for this job"}), 404

    job_url = jobs_df.iloc[job_index][url_col]

    thread = threading.Thread(target=open_url_in_browser, args=(job_url,))
    thread.daemon = True
    thread.start()

    return jsonify({"message": f"Opening job {job_index + 1} in browser", "url": job_url})


@app.route("/open_all")
def open_all_jobs():
    """Open all job URLs in browser"""
    jobs_df = load_jobs_data()

    if jobs_df.empty:
        return jsonify({"error": "No jobs found"}), 404

    url_col = None
    for possible_col in ["job_url", "job_url_direct", "url", "Job URL"]:
        if possible_col in jobs_df.columns:
            url_col = possible_col
            break

    if not url_col:
        return jsonify({"error": "No URL column found"}), 404

    if "applied" in jobs_df.columns:
        valid_urls = jobs_df[(jobs_df[url_col].notna()) & (jobs_df["applied"] != True)][url_col].tolist()
    else:
        valid_urls = jobs_df[url_col].dropna().tolist()

    if not valid_urls:
        return jsonify({"error": "No valid URLs found"}), 404

    def open_all_urls():
        for url in valid_urls:
            webbrowser.open_new_tab(url)
            time.sleep(0.8)  # Delay between opening tabs

    thread = threading.Thread(target=open_all_urls)
    thread.daemon = True
    thread.start()

    return jsonify({"message": f"Opening {len(valid_urls)} jobs in browser"})


@app.route("/mark_applied/<int:job_index>", methods=["POST"])
def mark_applied(job_index):
    """Mark a job as applied and update CSV"""
    jobs_df = load_jobs_data()

    if jobs_df.empty or job_index >= len(jobs_df):
        return jsonify({"error": "Job not found"}), 404

    if "applied" not in jobs_df.columns:
        jobs_df["applied"] = False

    jobs_df.iloc[job_index, jobs_df.columns.get_loc("applied")] = True
    jobs_df.to_csv(JOBS_CSV, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)

    return jsonify({"message": "Job marked as applied", "applied": True})


@app.route("/unmark_applied/<int:job_index>", methods=["POST"])
def unmark_applied(job_index):
    """Unmark a job as applied and update CSV"""
    jobs_df = load_jobs_data()

    if jobs_df.empty or job_index >= len(jobs_df):
        return jsonify({"error": "Job not found"}), 404

    if "applied" not in jobs_df.columns:
        jobs_df["applied"] = False

    jobs_df.iloc[job_index, jobs_df.columns.get_loc("applied")] = False
    jobs_df.to_csv(JOBS_CSV, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)

    return jsonify({"message": "Job unmarked as applied", "applied": False})


@app.route("/refresh")
def refresh_data():
    """Refresh the jobs data"""
    return redirect(url_for("index"))


@app.route("/stats")
def stats():
    """Get job statistics"""
    jobs_df = load_jobs_data()

    if jobs_df.empty:
        return jsonify({"error": "No jobs found"})

    stats = {
        "total_jobs": len(jobs_df),
        "columns": list(jobs_df.columns),
        "sample_job": jobs_df.iloc[0].to_dict() if len(jobs_df) > 0 else None,
    }

    return jsonify(stats)


if __name__ == "__main__":
    print("Starting Job Viewer Web App...")
    print("Open your browser and go to: http://localhost:5001")
    print("Press Ctrl+C to stop the server")
    app.run(debug=True, host="0.0.0.0", port=5001)
