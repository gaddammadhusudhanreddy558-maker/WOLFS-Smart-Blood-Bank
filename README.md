# WOLFS – Smart Blood Bank & Donor Matching System
Flask + SQLite hackathon prototype.

## Run
1. Install Python 3.10+.
2. Open a terminal in this folder.
3. Run `pip install -r requirements.txt`.
4. Run `python app.py`.
5. Visit `http://127.0.0.1:5000`.

## Pages
Home, donor registration, donor search, inventory alerts, blood request form, admin request dashboard.

## Deployment
Build command: `pip install -r requirements.txt`
Start command: `gunicorn app:app`
Use persistent storage for the SQLite database if hosting requires it.

## Safety and privacy
All seeded records are fictional. Use fictional data only. This prototype filters donors by exact blood group and city; it does NOT determine transfusion compatibility or donor eligibility. Qualified blood-bank professionals must verify compatibility, screening, inventory and every request. The app does not contact donors, hospitals or emergency services. Add authentication, authorization, secure secrets, consent, privacy controls and compliant data handling before any real deployment.
