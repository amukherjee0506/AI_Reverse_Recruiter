import csv
import pandas as pd
import os
from jobspy import scrape_jobs

# Check if jobs.csv already exists
existing_jobs = None
if os.path.exists("jobs.csv"):
    print("Found existing jobs.csv file. Loading existing data...")
    existing_jobs = pd.read_csv("jobs.csv")
    print(f"Existing jobs count: {len(existing_jobs)}")
else:
    print("No existing jobs.csv found. Starting fresh.")

# Scrape new jobs with recursive logic to get 15 unique jobs
def scrape_unique_jobs(target_count=15, max_attempts=5):
    """Scrape jobs recursively until we get enough unique ones"""
    all_new_jobs = pd.DataFrame()
    attempt = 1
    
    while len(all_new_jobs) < target_count and attempt <= max_attempts:
        print(f"Scraping attempt {attempt}...")
        
        # Scrape more jobs than needed to account for duplicates
        scrape_count = max(30, target_count * 2)
        
        new_jobs = scrape_jobs(
            site_name = ["linkedin"],
            search_term = "robotics software engineer",
            location = "New York",
            results_wated = scrape_count, 
            hours_old = 336
        )
        
        print(f"Scraped {len(new_jobs)} jobs in attempt {attempt}")
        
        if not new_jobs.empty:
            # Combine with previous attempts
            all_new_jobs = pd.concat([all_new_jobs, new_jobs], ignore_index=True)
            
            # Remove duplicates based on URL
            url_col = None
            for possible_col in ['job_url', 'job_url_direct', 'url', 'Job URL']:
                if possible_col in all_new_jobs.columns:
                    url_col = possible_col
                    break
            
            if url_col:
                all_new_jobs = all_new_jobs.drop_duplicates(subset=[url_col], keep='first')
                print(f"After deduplication: {len(all_new_jobs)} unique jobs")
            
            # Check if we have enough unique jobs
            if len(all_new_jobs) >= target_count:
                all_new_jobs = all_new_jobs.head(target_count)
                print(f"✅ Found {len(all_new_jobs)} unique jobs!")
                break
        
        attempt += 1
        if attempt <= max_attempts:
            print(f"Need more unique jobs, trying again...")
    
    return all_new_jobs

print("Scraping for 15 unique new jobs...")
new_jobs = scrape_unique_jobs(target_count=15)

if new_jobs.empty:
    print("No new jobs found after all attempts.")
else:
    print(f"Successfully scraped {len(new_jobs)} new jobs")
    print(new_jobs.head())

# Combine existing and new jobs, removing duplicates and applied jobs
if existing_jobs is not None and not new_jobs.empty:
    # Find the URL column for deduplication
    url_col = None
    for possible_col in ['job_url', 'job_url_direct', 'url', 'Job URL']:
        if possible_col in new_jobs.columns and possible_col in existing_jobs.columns:
            url_col = possible_col
            break
    
    if url_col:
        # Get existing URLs (including applied jobs)
        existing_urls = set(existing_jobs[url_col].dropna())
        print(f"Existing unique URLs: {len(existing_urls)}")
        
        # Filter out jobs that already exist (including applied ones)
        new_unique_jobs = new_jobs[~new_jobs[url_col].isin(existing_urls)]
        print(f"New unique jobs after deduplication: {len(new_unique_jobs)}")
        
        if not new_unique_jobs.empty:
            # Combine existing and new unique jobs
            jobs = pd.concat([existing_jobs, new_unique_jobs], ignore_index=True)
            print(f"Total jobs after combining: {len(jobs)}")
        else:
            print("No new unique jobs to add.")
            jobs = existing_jobs
    else:
        print("Warning: Could not find URL column for deduplication. Appending all new jobs.")
        jobs = pd.concat([existing_jobs, new_jobs], ignore_index=True)
elif not new_jobs.empty:
    jobs = new_jobs
else:
    jobs = existing_jobs if existing_jobs is not None else pd.DataFrame()

# Add applied column if it doesn't exist
if 'applied' not in jobs.columns:
    jobs['applied'] = False

# Save the combined jobs
jobs.to_csv("jobs.csv", quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)
print(f"Saved {len(jobs)} total jobs to jobs.csv")


print("Job scraping completed! Use the web app to view and manage your jobs.")
print("Run 'python3 app.py' to start the web interface.")
