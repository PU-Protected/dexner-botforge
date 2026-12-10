"""Shared HTTP helper with retries and backoff.

Wrap every outbound call (Firebase, Discord, GitHub, AI, Node download) so a
short network blip or a 429/5xx does not surface as a hard failure. Retries
only transient conditions; 4xx responses are returned immediately.
"""

import time

import requests

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3
BASE_DELAY = 0.6
MAX_DELAY = 10.0

# Methods that can be replayed without creating a second resource or charge.
IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE", "PUT", "DELETE"})


def request(method: str, url: str, *, timeout=15, attempts: int = MAX_ATTEMPTS,
            idempotent=None, **kwargs):
    """requests.request with bounded exponential backoff.

    Retries only idempotent methods by default. POST/PATCH are sent once,
    because a 5xx or timeout can mean the server already created the ticket or
    message, or already billed the AI request. Callers that know a specific
    write is safe to replay can pass ``idempotent=True``.

    Raises the last ConnectionError/Timeout when every attempt fails; returns
    the last response for a retryable status on the final attempt.
    """
    method = method.upper()
    if idempotent is None:
        idempotent = method in IDEMPOTENT_METHODS
    if not idempotent:
        attempts = 1
    attempts = max(1, int(attempts))
    last_error = None
    response = None

    for attempt in range(attempts):
        response = None
        try:
            response = requests.request(method, url, timeout=timeout, **kwargs)
        except (requests.exceptions.ConnectionError,
                requests.exceptions.Timeout) as exc:
            last_error = exc
            if attempt == attempts - 1:
                break
        else:
            if response.status_code not in RETRY_STATUS:
                return response
            if attempt == attempts - 1:
                return response
            last_error = None

        retry_after = 0
        if response is not None:
            try:
                retry_after = int(response.headers.get("Retry-After") or 0)
            except (TypeError, ValueError):
                retry_after = 0

        delay = min(MAX_DELAY, max(BASE_DELAY * (2 ** attempt), retry_after))
        time.sleep(delay)

    if last_error is not None:
        raise last_error
    return response
