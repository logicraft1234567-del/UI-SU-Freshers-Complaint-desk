#!/usr/bin/env bash
# Render build step: install, collect static files, migrate, optionally seed admins.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
# Creates/resets admin1..admin4 only if SEED_ADMINS_PASSWORD is set in Render's environment.
python manage.py seed_admins --password-env SEED_ADMINS_PASSWORD
