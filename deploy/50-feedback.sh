#!/bin/sh
# Feedback service for the workshop pages (feedback/server.py). The nginx image runs this
# at start (/docker-entrypoint.d); nginx sends /feedback/ to it on 127.0.0.1:8081.
#
# It keeps the feedback in /data/feedback/feedback.sqlite. In Coolify, add a volume at
# /data (Persistent Storage), or the feedback is gone after the next redeploy.
# DOCENT_KEY, a Coolify environment variable (12 characters or more), opens the
# instructor's list at /feedback/. The service restarts itself if it stops.
set -eu
(
  while :; do
    python3 /opt/feedback/server.py || true
    echo "$0: feedback service stopped, starting it again in 2 seconds" >&2
    sleep 2
  done
) &
echo "$0: feedback service started"
