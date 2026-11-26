"""Container health check: is the Django process answering? (spec 16 §13, liveness)

Run by Docker inside the api container. Uses only the standard library (the
image has no curl) and doesn't load Django, so it stays fast.

It calls /api/v1/health/live, which doesn't touch the database: a database
outage must not make Docker restart a healthy API process (spec 16 §13).
Django only answers requests for a host in DJANGO_ALLOWED_HOSTS, so the
request uses the first configured host name.
"""

import os
import sys
import urllib.request

URL = 'http://127.0.0.1:8000/api/v1/health/live'


def first_allowed_host():
    for host in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(','):
        host = host.strip().lstrip('.')
        if host and host != '*':
            return host
    return 'localhost'


def main():
    request = urllib.request.Request(URL, headers={'Host': first_allowed_host()})
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            return 0 if response.status == 200 else 1
    except Exception as error:  # any failure means "unhealthy"
        print(f'health check failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
