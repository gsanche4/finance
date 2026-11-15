"""Rules that keep other websites from using your browser against this app.

A page on any website you have open can make your browser send requests to
this app (it is on your own computer). Reading is blocked by the host check;
changing is blocked by a secret token that only this app's own forms carry.
"""

import hmac
import secrets

from flask import abort, request, session

ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}

SECURITY_HEADERS = {
    # Nothing is loaded from other sites, and no inline scripts or styles.
    "Content-Security-Policy": (
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
        "form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def host_name(host: str) -> str:
    """The host part of a Host header, without any port."""
    if host.startswith("["):                      # IPv6, like [::1]:8765
        return host.split("]")[0] + "]"
    return host.split(":")[0]


def csrf_token() -> str:
    """This browser session's secret token, made on first use."""
    token = session.get("csrf")
    if not token:
        token = session["csrf"] = secrets.token_hex(16)
    return token


def check_request():
    """Refuse unknown hosts, and changes that do not carry the token."""
    if host_name(request.host) not in ALLOWED_HOSTS:
        return "That address is not allowed.", 400
    if request.method not in _SAFE_METHODS:
        expected = session.get("csrf", "")
        sent = request.form.get("csrf_token", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(403)
    return None


def add_security_headers(response):
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    return response


def safe_next(target: str, fallback: str) -> str:
    """Where to go after a change: a path on this site, or `fallback`.

    Refuses addresses on other sites (including "//evil.example"), so a forged
    link cannot bounce you somewhere else.
    """
    if (
        target.startswith("/")
        and not target.startswith("//")
        and "\\" not in target
        and "\n" not in target
        and "\r" not in target
    ):
        return target
    return fallback
