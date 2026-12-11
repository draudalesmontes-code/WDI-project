"""Single-worker WSGI configuration; PORT is supplied by most web hosts."""

import os

bind = f"0.0.0.0:{int(os.environ.get('PORT', '8000'))}"
workers = 1
threads = 4
timeout = 60
errorlog = "-"
# Omit request URLs/cookies from ordinary logs; Gunicorn errors remain visible.
accesslog = None
