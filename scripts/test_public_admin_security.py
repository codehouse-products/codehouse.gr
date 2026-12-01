#!/usr/bin/env python3
"""Read-only live checks for sensitive admin/config URL exposure."""

import sys
import urllib.error
import urllib.parse
import urllib.request


BASE_URL = "https://codehouse.gr"
SENSITIVE_PATHS = (
    "/admin/config.php",
    "/admin/config.php.old",
    "/admin/config.php~",
    "/admin/config.php.txt",
    "/admin/config.php.bak",
    "/admin/config.php.save",
    "/admin/config.php.tmp",
    "/admin/config.php.zip",
    "/admin/config.php.sql",
    "/admin/config.php.ini",
    "/admin/config.php.pem",
    "/admin/config.php.inc",
    "/admin/config.phps",
    "/admin/config.phtml",
    "/admin/config.json",
    "/admin/credentials.json",
    "/admin/database.yaml",
    "/admin/backups.sql",
    "/admin/backups.zip",
    "/admin/backups.php.bak",
    "/admin/backups.php.old",
    "/admin/backups/",
    "/admin/backups/.attempts.json",
    "/.env",
    "/.git/HEAD",
)
ADMIN_LOGIN_PATHS = ("/admin/", "/admin/index.php")
AUTH_GATED_PATHS = (
    "/admin/backups.php",
    "/admin/contact_editor.php",
    "/admin/dashboard.php",
    "/admin/images.php",
    "/admin/info_editor.php",
    "/admin/layout_editor.php",
    "/admin/menu_editor.php",
    "/admin/site_images.php",
    "/admin/sites.php",
    "/admin/text_editor.php",
)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def fetch(path, method="GET"):
    request = urllib.request.Request(
        BASE_URL + path,
        method=method,
        headers={"User-Agent": "Codehouse-admin-security-check/1.0"},
    )
    try:
        response = urllib.request.build_opener(NoRedirect()).open(request, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = b"" if method == "HEAD" else response.read(512 * 1024)
        return (
            response.status,
            response.headers.get("Content-Type", ""),
            body,
            response.headers.get("Location", ""),
        )


def main():
    failed = False
    for path in SENSITIVE_PATHS:
        try:
            status, _, _, _ = fetch(path, method="HEAD")
        except Exception as exc:
            print(f"{path} | ERROR | {type(exc).__name__}")
            failed = True
            continue
        print(f"{path} | HTTP {status}")
        if status not in (403, 404):
            failed = True

    for path in ADMIN_LOGIN_PATHS:
        try:
            status, content_type, body, _ = fetch(path)
        except Exception as exc:
            print(f"{path} | ERROR | {type(exc).__name__}")
            failed = True
            continue
        lower = body.lower()
        login_page = b'type="password"' in lower or b"type='password'" in lower
        source_leak = b"<?php" in body
        directory_listing = b"index of /" in lower
        print(f"{path} | HTTP {status} | HTML={content_type.startswith('text/html')} "
              f"| login={login_page} | PHP-source={source_leak} "
              f"| listing={directory_listing}")
        if (status != 200 or not content_type.startswith("text/html")
                or not login_page or source_leak or directory_listing):
            failed = True

    for path in AUTH_GATED_PATHS:
        try:
            status, _, body, location = fetch(path)
        except Exception as exc:
            print(f"{path} | ERROR | {type(exc).__name__}")
            failed = True
            continue
        login_target = urllib.parse.urljoin(BASE_URL + path, location)
        redirected_to_login = (
            status in (301, 302, 303, 307, 308)
            and urllib.parse.urlsplit(login_target).path == "/admin/index.php"
        )
        source_leak = b"<?php" in body
        print(f"{path} | HTTP {status} | login-redirect={redirected_to_login} "
              f"| PHP-source={source_leak}")
        if not redirected_to_login or source_leak:
            failed = True

    try:
        status, _, _, _ = fetch("/")
    except Exception as exc:
        print(f"/ | ERROR | {type(exc).__name__}")
        failed = True
    else:
        print(f"/ | HTTP {status}")
        if status != 200:
            failed = True

    if failed:
        print("Admin security verification failed.", file=sys.stderr)
        return 1
    print("Admin security verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
