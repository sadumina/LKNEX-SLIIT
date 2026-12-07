"""Grant or revoke HR reviewer capability for an existing HR account."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import db  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email", help="Existing HR account email")
    parser.add_argument("--revoke", action="store_true", help="Revoke reviewer capability")
    parser.add_argument("--actor", default="local-admin-cli", help="Identity recorded in the security audit")
    args = parser.parse_args()

    connection = db.connect()
    try:
        db.init_db(connection)
        account = db.set_hr_reviewer_assignment(
            connection,
            email=args.email,
            actor=args.actor,
            active=not args.revoke,
        )
    except ValueError as error:
        raise SystemExit(str(error)) from error
    finally:
        connection.close()

    action = "assigned" if not args.revoke else "revoked"
    print(f"HR reviewer capability {action}: {account['email']} ({account['role']})")
    print("Active sessions were invalidated. The user must sign in again.")


if __name__ == "__main__":
    main()
