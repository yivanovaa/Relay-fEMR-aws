#!/usr/bin/env bash
# Runs once when the Codespace / dev container is created.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> Installing Central (Django) dependencies"
pip install --upgrade pip
pip install -r central-backend/requirements.txt
pip install boto3

echo "==> Installing CDK dependencies"
npm ci

echo "==> Creating the local SQLite database"
(cd central-backend && python manage.py migrate --noinput)

cat <<'MSG'

Dev environment ready.
  Run Central:        cd central-backend && python manage.py runserver 0.0.0.0:8000
  Django admin user:  cd central-backend && python manage.py createsuperuser
  Central tests:      cd central-backend && python manage.py test central_api
  Lambda tests:       python -m pytest lambda/public-api-tests
  CDK type check:     npx tsc --noEmit
MSG
