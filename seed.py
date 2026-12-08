"""Seed dummy data: 10 users, each with 10 listings.

Idempotent: skips creation if users already exist.
Usage: env/bin/python seed.py [--public-api-url http://localhost:6002]
"""

import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

USERS = [
    "Ari Wibowo",
    "Budi Santoso",
    "Citra Lestari",
    "Dedi Kurniawan",
    "Eka Pratiwi",
    "Fajar Nugroho",
    "Gita Purnama",
    "Hendra Wijaya",
    "Indah Permata",
    "Joko Susilo",
]

LISTING_TYPES = ["rent", "sale"]


def request_json(url, payload=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if payload else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except ValueError:
            body = None
        return e.code, body
    except (urllib.error.URLError, OSError) as e:
        print("Error while calling {}: {}".format(url, e), file=sys.stderr)
        return 0, None


def main():
    parser = argparse.ArgumentParser(description="Seed dummy users and listings")
    parser.add_argument("--public-api-url", default="http://localhost:6002")
    args = parser.parse_args()
    base = args.public_api_url.rstrip("/") + "/public-api"

    # Idempotency check: skip if users already exist
    status, data = request_json(base + "/users?page_num=1&page_size=1")
    if status != 200 or data is None:
        print("Cannot reach public API at {}".format(base), file=sys.stderr)
        sys.exit(1)
    if data.get("users"):
        print("Users already exist ({}), skipping seed.".format(data["users"][0]["id"]))
        return

    rng = random.Random(42)

    # Create 10 users
    created_users = []
    for name in USERS:
        status, data = request_json(base + "/users", {"name": name})
        if status != 200 or not data or not data.get("user"):
            print("Failed to create user {}: {}".format(name, data), file=sys.stderr)
            sys.exit(1)
        created_users.append(data["user"])
        print("Created user #{} {}".format(data["user"]["id"], name))

    # Create 10 listings per user
    listing_count = 0
    for user in created_users:
        for i in range(10):
            payload = {
                "user_id": user["id"],
                "listing_type": LISTING_TYPES[i % 2],
                "price": rng.randint(1, 50) * 100,
            }
            status, data = request_json(base + "/listings", payload)
            if status != 200 or not data or not data.get("listing"):
                print("Failed to create listing for user {}: {}".format(user["id"], data), file=sys.stderr)
                sys.exit(1)
            listing_count += 1

    print("Seeded {} users and {} listings.".format(len(created_users), listing_count))


if __name__ == "__main__":
    main()
