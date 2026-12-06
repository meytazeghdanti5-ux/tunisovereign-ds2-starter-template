#!/bin/sh
set -e
python backend/manage.py migrate --noinput
python backend/manage.py seed_tuniskill_demo
python backend/manage.py shell -c "
import os
from django.contrib.auth import get_user_model
User = get_user_model()
for name in ['demo_student', 'demo_university_admin', 'demo_mentor', 'demo_recruiter']:
    user = User.objects.filter(username=name).first()
    if user:
        user.set_password(os.environ['DEMO_PASSWORD'])
        user.save()
"
exec python backend/manage.py runserver 0.0.0.0:8000