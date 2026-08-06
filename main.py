import argparse
import csv
import os

import pandas as pd
from jobspy import scrape_jobs

DEFAULT_SITES = ["linkedin", "indeed", "glassdoor", "zip_recruiter"]
ALL_SITES = ["linkedin", "indeed", "glassdoor", "zip_recruiter", "google"]
JOBS_CSV = "jobs.csv"
URL_COLUMNS = ["job_url", "job_url_direct", "url", "Job URL"]


def find_url_column(df):
    for col in URL_COLUMNS:
        if col in df.columns:
            return col
    return None


def scrape_unique_jobs(search_term, location=None, sites=None, target_count=15, max_attempts=5,
                        is_remote=False, hours_old=336):
    """Scrape jobs recursively across the given sites until we get enough unique ones."""
    sites = sites or DEFAULT_SITES
    all_new_jobs = pd.DataFrame()
    attempt = 1

    while len(all_new_jobs) < target_count and attempt <= max_attempts:
        print(f"Scraping attempt {attempt} across {sites}...")
        scrape_count = max(30, target_count * 2)

        try:
            new_jobs = scrape_jobs(
                site_name=sites,
                search_term=search_term,
                location=location,
                is_remote=is_remote,
                results_wanted=scrape_count,
                hours_old=hours_old,
            )
        except Exception as e:
            print(f"Scrape attempt {attempt} failed: {e}")
            new_jobs = pd.DataFrame()

        print(f"Scraped {len(new_jobs)} jobs in attempt {attempt}")

        if not new_jobs.empty:
            all_new_jobs = pd.concat([all_new_jobs, new_jobs], ignore_index=True)

            url_col = find_url_column(all_new_jobs)
            if url_col:
                all_new_jobs = all_new_jobs.drop_duplicates(subset=[url_col], keep="first")
                print(f"After deduplication: {len(all_new_jobs)} unique jobs")

            if len(all_new_jobs) >= target_count:
                all_new_jobs = all_new_jobs.head(target_count)
                print(f"Found {len(all_new_jobs)} unique jobs")
                break

        attempt += 1
        if attempt <= max_attempts:
            print("Need more unique jobs, trying again...")

    return all_new_jobs


def merge_and_save_jobs(existing_jobs, new_jobs, path=JOBS_CSV):
    """Merge newly scraped jobs into existing_jobs, dedupe by URL, preserve `applied`, and save."""
    have_existing = existing_jobs is not None and not existing_jobs.empty
    have_new = new_jobs is not None and not new_jobs.empty

    if have_existing and have_new:
        url_col = None
        for col in URL_COLUMNS:
            if col in new_jobs.columns and col in existing_jobs.columns:
                url_col = col
                break

        if url_col:
            existing_urls = set(existing_jobs[url_col].dropna())
            new_unique_jobs = new_jobs[~new_jobs[url_col].isin(existing_urls)]
            print(f"New unique jobs after deduplication: {len(new_unique_jobs)}")
            jobs = pd.concat([existing_jobs, new_unique_jobs], ignore_index=True) if not new_unique_jobs.empty else existing_jobs
        else:
            print("Warning: could not find URL column for deduplication. Appending all new jobs.")
            jobs = pd.concat([existing_jobs, new_jobs], ignore_index=True)
    elif have_new:
        jobs = new_jobs
    else:
        jobs = existing_jobs if existing_jobs is not None else pd.DataFrame()

    if jobs.empty:
        return jobs

    if "applied" not in jobs.columns:
        jobs["applied"] = False

    jobs.to_csv(path, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)
    return jobs


def score_job(job_row, resume_skills=None, resume_titles=None):
    """Local keyword-overlap match score (0-100) between a job posting and a resume profile."""
    resume_skills = resume_skills or []
    resume_titles = resume_titles or []

    if not resume_skills:
        return 0

    haystack = " ".join(
        str(job_row.get(field, "") or "")
        for field in ("title", "description", "company_industry", "job_function")
    ).lower()

    if not haystack.strip():
        return 0

    matched_skills = sum(1 for skill in resume_skills if skill.lower() in haystack)
    skill_ratio = matched_skills / len(resume_skills)

    title = str(job_row.get("title", "") or "").lower()
    title_bonus = 15 if any(t.lower() in title for t in resume_titles) else 0

    return max(0, min(100, round(skill_ratio * 85 + title_bonus)))


def load_existing_jobs(path=JOBS_CSV):
    if os.path.exists(path):
        print("Found existing jobs.csv file. Loading existing data...")
        return pd.read_csv(path)
    print("No existing jobs.csv found. Starting fresh.")
    return None


def run_job_search(search_term, location=None, sites=None, target_count=15, is_remote=False,
                    resume_skills=None, resume_titles=None, path=JOBS_CSV):
    """End-to-end: scrape, merge with existing jobs.csv, score against a resume, and save."""
    existing_jobs = load_existing_jobs(path)
    new_jobs = scrape_unique_jobs(
        search_term, location=location, sites=sites, target_count=target_count, is_remote=is_remote
    )
    jobs = merge_and_save_jobs(existing_jobs, new_jobs, path=path)

    if not jobs.empty and (resume_skills or resume_titles):
        jobs["match_score"] = jobs.apply(lambda row: score_job(row, resume_skills, resume_titles), axis=1)
        jobs.to_csv(path, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)

    return jobs


def _parse_cli_args():
    parser = argparse.ArgumentParser(description="Scrape jobs matched to a resume.")
    parser.add_argument("--resume", help="Path to a .pdf or .docx resume. If omitted, --search-term is required.")
    parser.add_argument("--search-term", help="Explicit search term; overrides/skips resume-derived terms.")
    parser.add_argument("--location", help="Override the location to search in.")
    parser.add_argument(
        "--sites",
        default=",".join(DEFAULT_SITES),
        help=f"Comma-separated job sites to search. Options: {', '.join(ALL_SITES)}",
    )
    parser.add_argument("--target-count", type=int, default=15)
    parser.add_argument("--remote", action="store_true", help="Search for remote roles only.")
    return parser.parse_args()


def main():
    args = _parse_cli_args()
    sites = [s.strip() for s in args.sites.split(",") if s.strip()]

    resume_skills, resume_titles = [], []
    search_term = args.search_term
    location = args.location
    is_remote = args.remote

    if args.resume:
        from resume_parser import ResumeParser

        print(f"Parsing resume: {args.resume}")
        profile = ResumeParser(args.resume).parse()
        resume_skills = profile.get("skills", [])
        resume_titles = profile.get("search_terms", [])
        search_term = search_term or (resume_titles[0] if resume_titles else None)
        location = location or profile.get("location")
        is_remote = is_remote or profile.get("is_remote", False)
        print(f"Parsed with: {profile.get('parsed_with', 'local')}")
        print(f"Resume profile: titles={resume_titles} location={location} remote={is_remote}")

    if not search_term:
        raise SystemExit("No search term available. Pass --resume or --search-term.")

    jobs = run_job_search(
        search_term=search_term,
        location=location,
        sites=sites,
        target_count=args.target_count,
        is_remote=is_remote,
        resume_skills=resume_skills,
        resume_titles=resume_titles,
    )
    print(f"Saved {len(jobs)} total jobs to jobs.csv")
    print("Job search completed! Run 'python3 app.py' to view results in the web app.")


if __name__ == "__main__":
    main()
