#!/usr/bin/env python3
"""
Simple script to run the web app
"""

import subprocess
import sys
import os

def install_requirements():
    """Install required packages"""
    print("Installing web app requirements...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements_web.txt"])
        print("✓ Requirements installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to install requirements: {e}")
        return False

def main():
    """Main function to run the web app"""
    print("Job Viewer Web App")
    print("=" * 30)
    
    # Check if jobs.csv exists
    if not os.path.exists("jobs.csv"):
        print("⚠️  No jobs.csv found. Run the main.py scraper first to get some jobs!")
        print("You can still run the web app, but it will be empty.")
        response = input("Continue anyway? (y/n): ").lower().strip()
        if response != 'y':
            print("Exiting. Run 'python3 main.py' first to scrape some jobs.")
            return
    
    # Install requirements
    if not install_requirements():
        print("Failed to install requirements. Please install manually:")
        print("pip3 install -r requirements_web.txt")
        return
    
    print("\n🚀 Starting web app...")
    print("📱 Open your browser and go to: http://localhost:5001")
    print("🛑 Press Ctrl+C to stop the server")
    print("-" * 50)
    
    # Run the Flask app
    try:
        from app import app
        app.run(debug=True, host='0.0.0.0', port=5001)
    except KeyboardInterrupt:
        print("\n👋 Web app stopped.")
    except Exception as e:
        print(f"❌ Error running web app: {e}")

if __name__ == "__main__":
    main()
