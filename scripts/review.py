"""review manual verifications through the API (no admin page yet)
#
    python -m scripts.review list
    python -m scripts.review document <submission_id>
    python -m scripts.review approve <id> "optional note for the student"
    python -m scripts.review deny <id> "reason shown to the student"

Set API_URL (default http://localhost:8000) and ADMIN_USERNAME
"""

# TODO: create admin/review page and delete this script

import getpass
import json
import os
import sys
import urllib.error
import urllib.request

API_URL = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")


def request(path: str, token: str | None = None, body: dict | None = None) -> bytes:
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    call = urllib.request.Request(
        API_URL + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers=headers,
        method="POST" if body is not None else "GET",
    )

    try:
        with urllib.request.urlopen(call, timeout=30) as response:  # nosec B310
            data: bytes = response.read()
            return data
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")[:300]
        sys.exit(f"HTTP {error.code}: {detail}")


def login() -> str:
    username = os.environ.get("ADMIN_USERNAME") or input("Admin username: ")
    password = getpass.getpass("Password: ")
    reply = request("/admin/login", body={"username": username, "password": password})

    token: str = str(json.loads(reply)["access_token"])
    return token


def main() -> None:
    args = sys.argv[1:]

    if not args or args[0] not in {"list", "document", "approve", "deny"}:
        sys.exit(__doc__)

    token = login()
    command = args[0]

    if command == "list":
        for row in json.loads(request("/admin/verifications", token)):
            document = "document" if row["has_document"] else "no document"
            print(
                f"{row['authentication_id']:>5}  {row['first_name']} {row['last_names']}"
                f"  {row['school_name']}  {document}  {row['submitted_time']}"
            )
            print(f"       {row['reason']}")

        return

    if len(args) < 2 or not args[1].isdigit():
        sys.exit("Give the authentication id from the list")

    identifier = int(args[1])

    if command == "document":
        target = args[2] if len(args) > 2 else f"enrollment-{identifier}.pdf"

        with open(target, "wb") as handle:
            handle.write(request(f"/admin/verifications/{identifier}/document", token))

        print(f"Saved {target}. Open it in a PDF viewer you trust.")
        return

    note = args[2] if len(args) > 2 else ""

    if command == "deny" and not note:
        sys.exit("Give a reason the student will see")

    result = request(
        f"/admin/verifications/{identifier}",
        token,
        {"approved": command == "approve", "message": note[:200]},
    )
    print(json.loads(result)["message"])


if __name__ == "__main__":
    main()
