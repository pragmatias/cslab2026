"""First-run setup of Metabase through its API (setup token, admin user). Idempotent.

Run by validate.sh and by the demos that use Metabase, in the tests container once Metabase answers /api/health.
"""
import os

import requests

URL = os.environ.get("METABASE_URL", "http://localhost:3000")


def main() -> None:
    props = requests.get(f"{URL}/api/session/properties", timeout=30).json()
    token = props.get("setup-token")
    if not token or props.get("has-user-setup"):
        print("metabase: already set up")
        return
    r = requests.post(f"{URL}/api/setup", timeout=120, json={
        "token": token,
        "user": {"email": os.environ["METABASE_ADMIN_EMAIL"], "password": os.environ["METABASE_ADMIN_PASSWORD"],
                 "first_name": "Lab", "last_name": "Admin", "site_name": "cslab"},
        "prefs": {"site_name": "cslab", "site_locale": "fr", "allow_tracking": False},
    })
    r.raise_for_status()
    print("metabase: admin created")


if __name__ == "__main__":
    main()
