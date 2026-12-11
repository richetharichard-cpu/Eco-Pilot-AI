#!/usr/bin/env bash
set -e
echo "=== Eco-Pilot AI Setup & Demo Launcher ==="
if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data --reset
echo "Starting Eco-Pilot AI at http://127.0.0.1:8000/"
echo "Demo Login: demo@ecopilot.in / EcoPilot@2026"
python manage.py runserver
