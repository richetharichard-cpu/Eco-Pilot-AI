@echo off
echo === Eco-Pilot AI Setup & Demo Launcher ===
if not exist venv (
    python -m venv venv
)
call venv\Scripts\activate.bat
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data --reset
echo.
echo Starting Eco-Pilot AI at http://127.0.0.1:8000/
echo Demo Login: demo@ecopilot.in / EcoPilot@2026
python manage.py runserver
