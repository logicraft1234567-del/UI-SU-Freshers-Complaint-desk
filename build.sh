#!/usr/bin/env bash
# Render build step: install deps, collect static files, migrate PostgreSQL, create first admin.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py ensure_admin
