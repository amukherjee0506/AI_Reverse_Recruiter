# Job Viewer Web App

A beautiful web interface to view and manage your scraped LinkedIn jobs.

## Features

- 🎨 **Beautiful UI** - Modern, responsive design
- 🔍 **Search & Filter** - Find jobs by title, company, or location
- 🌐 **Open in Browser** - Click to open job URLs directly
- 📊 **Statistics** - View job counts and data
- 📱 **Mobile Friendly** - Works on all devices
- ⚡ **Real-time** - Live data from your CSV file

## Quick Start

### 1. First, scrape some jobs:
```bash
python3 main.py
```

### 2. Start the web app:
```bash
python3 run_web_app.py
```

### 3. Open your browser:
Go to: http://localhost:5001

## Manual Setup

If you prefer to install dependencies manually:

```bash
# Install requirements
pip3 install -r requirements_web.txt

# Run the app
python3 app.py
```

## Features Overview

### 🏠 Main Dashboard
- View all scraped jobs in beautiful cards
- See total job count and statistics
- Search through jobs in real-time

### 🔍 Search Functionality
- Type in the search box to filter jobs
- Searches through title, company, and location
- Real-time filtering as you type

### 🌐 Browser Integration
- **Open Individual Jobs**: Click "Open Job" on any job card
- **Open All Jobs**: Use "Open All Jobs" button to open all URLs
- **Copy Job Info**: Copy job details to clipboard

### 📊 Job Cards Display
Each job card shows:
- Job title and company
- Location
- All available job details
- Action buttons for opening URLs

### 🎨 Responsive Design
- Works on desktop, tablet, and mobile
- Beautiful gradient backgrounds
- Smooth animations and hover effects
- Professional LinkedIn-inspired styling

## API Endpoints

The web app also provides API endpoints:

- `GET /` - Main dashboard
- `GET /open_job/<index>` - Open specific job URL
- `GET /open_all` - Open all job URLs
- `GET /refresh` - Refresh data
- `GET /stats` - Get job statistics

## Troubleshooting

### No Jobs Found
- Make sure you've run `python3 main.py` first
- Check that `jobs.csv` exists in the same directory
- Verify the CSV has job data

### Port Already in Use
- The app runs on port 5000 by default
- If port 5000 is busy, modify `app.py` to use a different port
- Or kill the process using port 5000

### Browser Not Opening URLs
- Make sure your browser allows pop-ups
- Check that the job URLs are valid
- Some URLs might require LinkedIn login

## Customization

### Styling
- Edit `templates/index.html` to modify the appearance
- CSS is included in the HTML file for easy customization
- Colors, fonts, and layout can be adjusted

### Functionality
- Modify `app.py` to add new features
- Add new API endpoints as needed
- Customize the job display format

## File Structure

```
Webscraper/
├── app.py                 # Flask web application
├── main.py               # Job scraper script
├── jobs.csv              # Scraped job data
├── templates/
│   └── index.html        # Web interface template
├── requirements_web.txt  # Web app dependencies
├── run_web_app.py        # Easy startup script
└── README_web.md         # This file
```

## Security Notes

- The web app runs on localhost by default
- No authentication is implemented (local use only)
- Job URLs are opened in your default browser
- All data is stored locally in CSV files

## Next Steps

1. **Run the scraper** to get job data
2. **Start the web app** to view your jobs
3. **Use the interface** to browse and open job URLs
4. **Customize** the styling and functionality as needed

Enjoy your beautiful job viewing experience! 🎉
