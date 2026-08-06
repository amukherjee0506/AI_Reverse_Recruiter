---
name: job-search
description: Run the resume-matched job scraper in this repo (Webscraper). Use when the user asks Claude to find jobs, search for jobs, run a job search, or refresh jobs.csv, optionally pointing at a resume file.
---

# Job search

This project scrapes job boards (LinkedIn, Indeed, Glassdoor, ZipRecruiter, Google Jobs via `jobspy`) and matches results against a resume parsed by Claude (`resume_parser.py`). Results are saved/merged into `jobs.csv` and viewable at `http://localhost:5001` via `python3 app.py`.

## Running a search

Requires `ANTHROPIC_API_KEY` set in the environment or a `.env` file (see `.env.example`), plus dependencies from `requirements_web.txt` installed.

Resume-driven search (preferred — infers role, location, and skills from the resume):

```bash
python3 main.py --resume /path/to/resume.pdf --sites linkedin,indeed,glassdoor,zip_recruiter
```

Explicit search term, no resume:

```bash
python3 main.py --search-term "robotics software engineer" --location "New York, NY" --sites linkedin,indeed
```

Useful flags: `--location "..."` (override resume-derived location), `--target-count 15`, `--remote` (remote-only roles). Run `python3 main.py --help` for the full list.

This can be launched as a background task (`run_in_background: true` on the Bash tool) since a full search across multiple sites can take a minute or more. On completion it prints `Saved N total jobs to jobs.csv` — after that, tell the user to run `python3 app.py` (or refresh it if already running) to browse results.
