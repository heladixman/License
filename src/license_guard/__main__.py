"""CLI entrypoint for license-guard."""

from __future__ import annotations

import argparse
import sys

from .client import LicenseError, deactivate_license, require_license


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="license-guard",
        description="Client license verification and protection CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Verify LICENSE_KEY in .env and activate if needed")
    p_check.add_argument("--api-url", help="Override LICENSE_API_URL")
    p_check.add_argument("--endpoint", default="/api/verify", help="Verification endpoint path")
    p_check.add_argument("--project-name", help="Override project name")
    p_check.add_argument("--always-verify", action="store_true", help="Always call backend instead of caching lock")

    p_deact = sub.add_parser("deactivate", help="Revoke activation on backend and remove local lock")
    p_deact.add_argument("--api-url", help="Override LICENSE_API_URL")
    p_deact.add_argument("--endpoint", default="/api/revoke", help="Revoke endpoint path")
    p_deact.add_argument("--force", action="store_true", help="Remove local lock even if backend fails")

    args = parser.parse_args()

    if args.command == "check":
        info = require_license(
            api_url=args.api_url,
            verify_endpoint=args.endpoint,
            project_name=args.project_name,
            verify_once=not args.always_verify,
            exit_on_error=True,
        )
        print(f"License verified ({info.get('project_name')}).")
        return 0

    if args.command == "deactivate":
        try:
            deactivate_license(
                api_url=args.api_url,
                revoke_endpoint=args.endpoint,
                force=args.force,
            )
            print("License deactivated.")
            return 0
        except LicenseError as exc:
            print(f"LICENSE ERROR: {exc}", file=sys.stderr)
            return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
