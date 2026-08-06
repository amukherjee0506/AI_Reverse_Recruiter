# AI Job Search

Upload your resume (PDF or DOCX), and this app uses Claude to figure out what roles, skills, and location to search for — then scrapes LinkedIn, Indeed, Glassdoor, ZipRecruiter, and Google Jobs (via [jobspy](https://github.com/speedyapply/JobSpy)) for matching postings, scores each one against your resume, and lets you browse, open, and track applications from a local dashboard.

Everything runs locally: no accounts, no hosted backend — your resume and job list stay on your machine.

## Features

- 📄 **Any resume** — drop in a `.pdf` or `.docx`, no manual setup
- 🤖 **AI-derived search** — Claude infers target roles, skills, seniority, and location from the resume
- 🌐 **Multi-site scraping** — toggle LinkedIn / Indeed / Glassdoor / ZipRecruiter / Google Jobs per search
- 🎯 **Match scoring** — jobs are ranked by keyword overlap with your resume's skills
- 📊 **Local dashboard** — search, open job URLs, mark applied, all from the browser
- 🔒 **Local-only** — no accounts, no server-side storage beyond your own `jobs.csv` / `resumes/`

## Quick Start

### 1. Install dependencies
```bash
pip3 install -r requirements_web.txt
```

### 2. Add your Anthropic API key
Copy `.env.example` to `.env` and fill in a key from [console.anthropic.com](https://console.anthropic.com/):
```bash
cp .env.example .env
```

### 3. Start the web app
```bash
python3 app.py
```
Then open [http://localhost:5001](http://localhost:5001), upload a resume, pick which job sites to search, and click **Find Jobs**.

### Command-line alternative
You can also run a search without the GUI:
```bash
python3 main.py --resume /path/to/resume.pdf --sites linkedin,indeed
```
Run `python3 main.py --help` for all options. This is also what a Claude Code session in this repo will run if you ask it to "find me jobs" — see `.claude/skills/job-search/SKILL.md`.

## How it works

1. **Upload** — `resume_parser.py` extracts text from the PDF/DOCX and asks Claude to return structured search terms, skills, seniority, and location.
2. **Scrape** — `main.py` searches the selected job sites via `jobspy`, deduplicates against jobs already in `jobs.csv`, and preserves your `applied` status on existing entries.
3. **Score** — each job gets a local `match_score` (0-100) based on skill/title overlap with your resume — no extra API calls needed.
4. **Browse** — `app.py` serves the dashboard, sorted by match score, with actions to open a job, open all jobs, or mark applied/unapplied.

## API Endpoints

- `GET /` - Dashboard
- `POST /scan` - Upload a resume + site selection, starts a background search
- `GET /scan/status` - Poll the status of the running search
- `GET /open_job/<index>` - Open a specific job URL
- `GET /open_all` - Open all unapplied job URLs
- `POST /mark_applied/<index>` / `POST /unmark_applied/<index>`
- `GET /stats` - Basic job count/column info

## Troubleshooting

- **"ANTHROPIC_API_KEY is not set"** — copy `.env.example` to `.env` and add a key.
- **No jobs found** — some sites rate-limit or block scraping intermittently; try fewer sites or re-run.
- **Port already in use** — the app runs on port 5001; change it in `app.py`'s `app.run(...)` call if needed.

## File Structure

```
Webscraper/
├── app.py                       # Flask web app (upload, scan, dashboard)
├── main.py                      # Scraping/merging/scoring logic + CLI
├── resume_parser.py             # PDF/DOCX text extraction + Claude extraction
├── jobs.csv                     # Scraped/tracked job data
├── resumes/                     # Uploaded resumes (gitignored)
├── templates/
│   └── index.html               # Web dashboard
├── .claude/skills/job-search/   # Lets Claude Code run searches in the background
├── requirements_web.txt         # Dependencies
└── .env.example                 # ANTHROPIC_API_KEY template
```

## Security Notes

- Runs on localhost only, no authentication (single local user by design)
- Uploaded resumes are stored under `resumes/` (gitignored) — delete them manually if you don't want them kept
- Job URLs are opened in your default browser
