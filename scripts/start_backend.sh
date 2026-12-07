#!/bin/sh
set -e

echo "[TuniSkill] Migrations Django..."
python backend/manage.py migrate --noinput

echo "[TuniSkill] Verification blockchain..."
python backend/manage.py shell -c "exec(open('scripts/ensure_ledger.py').read())"

echo "[TuniSkill] Initialisation des donnees..."
python backend/manage.py seed_tuniskill_demo

python backend/manage.py shell -c "
import os
from django.contrib.auth import get_user_model

User = get_user_model()

for name in [
    'demo_student',
    'demo_university_admin',
    'demo_mentor',
    'demo_recruiter'
]:
    user = User.objects.filter(username=name).first()
    if user:
        user.set_password(os.environ['DEMO_PASSWORD'])
        user.save()
"

echo "[TuniSkill] Demarrage du backend..."
exec python backend/manage.py runserver 0.0.0.0:8000