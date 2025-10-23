#!/usr/bin/env python3
"""
Simple Flask web app to view job CSV data and open URLs in browser
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for
import pandas as pd
import webbrowser
import threading
import time
import os
import csv

app = Flask(__name__)

def load_jobs_data():
    """Load jobs data from CSV file"""
    try:
        if os.path.exists("jobs.csv"):
            df = pd.read_csv("jobs.csv")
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

@app.route('/')
def index():
    """Main page showing all jobs"""
    jobs_df = load_jobs_data()
    
    if jobs_df.empty:
        return render_template('index.html', jobs=[], message="No jobs found. Run the scraper first!")
    
    # Add applied column if it doesn't exist
    if 'applied' not in jobs_df.columns:
        jobs_df['applied'] = False
    
    # Filter out applied jobs
    unapplied_jobs_df = jobs_df[jobs_df['applied'] != True]
    
    # Convert DataFrame to list of dictionaries for template
    jobs = unapplied_jobs_df.to_dict('records')
    
    # Find the URL column
    url_col = None
    for possible_col in ['job_url', 'job_url_direct', 'url', 'Job URL']:
        if possible_col in jobs_df.columns:
            url_col = possible_col
            break
    
    return render_template('index.html', jobs=jobs, url_column=url_col, total_jobs=len(jobs))

@app.route('/open_job/<int:job_index>')
def open_job(job_index):
    """Open a specific job URL in browser"""
    jobs_df = load_jobs_data()
    
    if jobs_df.empty or job_index >= len(jobs_df):
        return jsonify({'error': 'Job not found'}), 404
    
    # Find the URL column
    url_col = None
    for possible_col in ['job_url', 'job_url_direct', 'url', 'Job URL']:
        if possible_col in jobs_df.columns:
            url_col = possible_col
            break
    
    if not url_col or pd.isna(jobs_df.iloc[job_index][url_col]):
        return jsonify({'error': 'No URL found for this job'}), 404
    
    job_url = jobs_df.iloc[job_index][url_col]
    
    # Open URL in browser in a separate thread
    thread = threading.Thread(target=open_url_in_browser, args=(job_url,))
    thread.daemon = True
    thread.start()
    
    return jsonify({'message': f'Opening job {job_index + 1} in browser', 'url': job_url})

@app.route('/open_all')
def open_all_jobs():
    """Open all job URLs in browser"""
    jobs_df = load_jobs_data()
    
    if jobs_df.empty:
        return jsonify({'error': 'No jobs found'}), 404
    
    # Find the URL column
    url_col = None
    for possible_col in ['job_url', 'job_url_direct', 'url', 'Job URL']:
        if possible_col in jobs_df.columns:
            url_col = possible_col
            break
    
    if not url_col:
        return jsonify({'error': 'No URL column found'}), 404
    
    # Get all valid URLs (excluding applied jobs)
    if 'applied' in jobs_df.columns:
        valid_urls = jobs_df[(jobs_df[url_col].notna()) & (jobs_df['applied'] != True)][url_col].tolist()
    else:
        valid_urls = jobs_df[url_col].dropna().tolist()
    
    if not valid_urls:
        return jsonify({'error': 'No valid URLs found'}), 404
    
    # Open all URLs in browser with delays
    def open_all_urls():
        for i, url in enumerate(valid_urls):
            webbrowser.open_new_tab(url)
            time.sleep(0.8)  # Delay between opening tabs
    
    # Start opening URLs in a separate thread
    thread = threading.Thread(target=open_all_urls)
    thread.daemon = True
    thread.start()
    
    return jsonify({'message': f'Opening {len(valid_urls)} jobs in browser'})

@app.route('/mark_applied/<int:job_index>', methods=['POST'])
def mark_applied(job_index):
    """Mark a job as applied and update CSV"""
    jobs_df = load_jobs_data()
    
    if jobs_df.empty or job_index >= len(jobs_df):
        return jsonify({'error': 'Job not found'}), 404
    
    # Add applied column if it doesn't exist
    if 'applied' not in jobs_df.columns:
        jobs_df['applied'] = False
    
    # Mark job as applied
    jobs_df.iloc[job_index, jobs_df.columns.get_loc('applied')] = True
    
    # Save updated CSV
    jobs_df.to_csv("jobs.csv", quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)
    
    return jsonify({'message': 'Job marked as applied', 'applied': True})

@app.route('/unmark_applied/<int:job_index>', methods=['POST'])
def unmark_applied(job_index):
    """Unmark a job as applied and update CSV"""
    jobs_df = load_jobs_data()
    
    if jobs_df.empty or job_index >= len(jobs_df):
        return jsonify({'error': 'Job not found'}), 404
    
    # Add applied column if it doesn't exist
    if 'applied' not in jobs_df.columns:
        jobs_df['applied'] = False
    
    # Unmark job as applied
    jobs_df.iloc[job_index, jobs_df.columns.get_loc('applied')] = False
    
    # Save updated CSV
    jobs_df.to_csv("jobs.csv", quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)
    
    return jsonify({'message': 'Job unmarked as applied', 'applied': False})

@app.route('/refresh')
def refresh_data():
    """Refresh the jobs data"""
    return redirect(url_for('index'))

@app.route('/stats')
def stats():
    """Get job statistics"""
    jobs_df = load_jobs_data()
    
    if jobs_df.empty:
        return jsonify({'error': 'No jobs found'})
    
    stats = {
        'total_jobs': len(jobs_df),
        'columns': list(jobs_df.columns),
        'sample_job': jobs_df.iloc[0].to_dict() if len(jobs_df) > 0 else None
    }
    
    return jsonify(stats)

if __name__ == '__main__':
    print("Starting Job Viewer Web App...")
    print("Open your browser and go to: http://localhost:5001")
    print("Press Ctrl+C to stop the server")
    app.run(debug=True, host='0.0.0.0', port=5001)
