#!/usr/bin/env bash
set -euo pipefail
cd /home/chen1/account-manager
export PYTHONPATH=/home/chen1/account-manager/vendor
export APP_MASTER_PASSWORD=${APP_MASTER_PASSWORD:-password}
export DATABASE_URL=${DATABASE_URL:-sqlite:////home/chen1/account-manager/my_accounts_data/accounts.db}
exec python3 -m uvicorn main:app --app-dir backend --host 0.0.0.0 --port 18080
