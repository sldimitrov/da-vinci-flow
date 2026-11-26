"""gunicorn settings for the backend container (spec 16 §5: the `api` service).

gunicorn loads this file automatically when started from backend/. Values can
be tuned per server through environment variables.
"""

import os

# Inside the container; the port is never published to the network (Caddy
# reaches it over the Docker network, admins through an SSH tunnel).
bind = '0.0.0.0:8000'

# A small internal user base: a few synchronous workers are enough.
workers = int(os.environ.get('GUNICORN_WORKERS', '3'))

# Seconds a request may take before the worker is restarted (document
# generation and exports are the slowest requests).
timeout = int(os.environ.get('GUNICORN_TIMEOUT', '60'))
graceful_timeout = 30

# Restart workers now and then so a slow memory leak can't build up.
max_requests = 1000
max_requests_jitter = 100

# Django already logs one line per request with the request ID
# (shared.observability), so gunicorn's own access log would only duplicate it.
accesslog = None
errorlog = '-'
loglevel = os.environ.get('LOG_LEVEL', 'info').lower()

# Trust X-Forwarded-* headers only from Caddy on the Docker network; the
# container is never reachable from anywhere else.
forwarded_allow_ips = '*'
