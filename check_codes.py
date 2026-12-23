import json
import os
import sys
import time

import requests

WEBHOOK_URL = os.environ["DISCORD_WEBHOOK"]
SEEN_FILE = "seen_codes.json"
API_URL = "https://codes.yar.gg/api/codes"
HEADERS = {"User-Agent": "wwm-code-discord-notifier (personal community bot)"}


def fetch_codes():
    for attempt in range(1, 4):
        try:
            r = requests.get(API_URL, headers=HEADERS, timeout=20)
        except requests.RequestException as e:
            print(f"Attempt {attempt}: request error {e!r}")
        else:
            print(f"Attempt {attempt}: HTTP {r.status_code}")
            if r.status_code == 200:
                return r.json()
            if r.status_code in (401, 403):
                print("The site is refusing automated requests. Not retrying.")
                return None
        time.sleep(5 * attempt)
    return None


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE) as f:
            return set(json.load(f))
    return set()


def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        json.dump(sorted(seen), f)


def post_to_discord(code):
    payload = {"content": f"`{code}`"}
    for _ in range(5):
        r = requests.post(WEBHOOK_URL, json=payload, timeout=20)
        if r.status_code == 429:
            time.sleep(float(r.json().get("retry_after", 1)) + 0.5)
            continue
        if 200 <= r.status_code < 300:
            return True
        print(f"Discord rejected {code}: HTTP {r.status_code} {r.text[:200]}")
        return False
    return False


def main():
    data = fetch_codes()
    if data is None:
        sys.exit(1)

    active = data.get("active")
    if not isinstance(active, list):
        print("Unexpected API response shape")
        sys.exit(1)

    current = [e["code"] for e in active if e.get("code")]
    print(f"DEBUG: found {len(current)} active codes")
    if not current:
        print("Zero active codes returned, skipping run")
        return

    seen = load_seen()
    new_codes = [c for c in current if c not in seen]
    print(f"DEBUG: {len(new_codes)} new codes")

    failed = 0
    for code in new_codes:
        if post_to_discord(code):
            seen.add(code)
            save_seen(seen)
            time.sleep(1)
        else:
            failed += 1

    if failed:
        print(f"{failed} codes could not be delivered and will retry next run")
        sys.exit(1)


if __name__ == "__main__":
    main()
