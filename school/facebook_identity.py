"""Read-only Page identity check. Never include Meta response bodies in logs."""
import json
import os
import re
import urllib.error
import urllib.request


# Graph API Page ID, distinct from the public profile URL number.
EXPECTED_PAGE_ID = "1522993640895048"


def verify_page(version):
    page = os.getenv("FB_PAGE_ID", "").strip()
    token = os.getenv("FB_PAGE_ACCESS_TOKEN", "").strip()
    if not re.fullmatch(r"[0-9]+", page) or not token or any(c.isspace() for c in token):
        raise RuntimeError("Check FB_PAGE_ID and FB_PAGE_ACCESS_TOKEN in Actions secrets")
    if page != EXPECTED_PAGE_ID:
        raise RuntimeError("FB_PAGE_ID does not match the new Punchi Nana Maga Page. No Facebook delivery attempted.")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+", version):
        raise RuntimeError("Invalid FB_GRAPH_VERSION")
    request = urllib.request.Request(
        f"https://graph.facebook.com/{version}/me?fields=id",
        headers={"Authorization": "Bearer " + token},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            identity = json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            error = json.load(exc)["error"]
        except (ValueError, KeyError, TypeError, OSError):
            error = {}
        if not isinstance(error, dict):
            error = {}
        code = error.get("code")
        subcode = error.get("error_subcode")
        detail = f"HTTP {exc.code}"
        if type(code) is int:
            detail += f", Meta {code}"
        if type(subcode) is int:
            detail += f", subcode {subcode}"
        hint = ("Renew FB_PAGE_ACCESS_TOKEN for the configured Page in Actions secrets"
                if code == 190 else "Check the Page identity and permissions")
        raise RuntimeError(f"Facebook Page check failed ({detail}). {hint}") from None
    except (OSError, ValueError):
        raise RuntimeError("Facebook Page check unavailable. No upload attempted") from None
    if not isinstance(identity, dict) or str(identity.get("id")) != page:
        raise RuntimeError("Facebook token identity does not match FB_PAGE_ID")
    return page, token
