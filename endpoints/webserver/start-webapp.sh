#!/bin/sh
set -eu

python -c 'from app import initialize_database; initialize_database()'
exec gunicorn \
    --bind 127.0.0.1:5000 \
    --workers 2 \
    --access-logfile /var/log/webserver/access.log \
    --error-logfile /var/log/webserver/app.log \
    --capture-output \
    app:app
