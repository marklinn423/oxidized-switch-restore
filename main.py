"""Restore a failed switch's config onto its replacement.

1. Pull the old switch's last config backup from Oxidized
2. Clean it up (drop the header, leave the management interface alone)
3. Push it to the replacement switch over SSH and save it
"""
import argparse
import getpass
import os
import sys
from pathlib import Path

from config_puller import DEFAULT_BASE_URL, GROUP_NAME, NODE_NAME, REPLACE_OUT, pull_and_stage


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pull a switch config from Oxidized and push it to a replacement switch."
    )
    parser.add_argument("--base-url", default=os.environ.get("OXIDIZED_URL", DEFAULT_BASE_URL),
                        help="Oxidized REST API URL (or set OXIDIZED_URL)")
    parser.add_argument("--group", default=GROUP_NAME, help="Oxidized group")
    parser.add_argument("--node", default=NODE_NAME, help="Name of the old switch in Oxidized")
    parser.add_argument("--pull-only", action="store_true", help="Only download and stage the config")
    parser.add_argument("--push-only", action="store_true", help="Only push an already staged config")
    parser.add_argument("--host", help="Temporary IP or hostname of the replacement switch")
    parser.add_argument("--username", help="SSH username on the replacement switch")
    parser.add_argument("--config", type=Path, default=REPLACE_OUT, help="Config file to push")
    args = parser.parse_args()

    if args.pull_only and args.push_only:
        parser.error("Cannot use --pull-only and --push-only together")

    try:
        config_path = args.config
        if not args.push_only:
            config_path = pull_and_stage(args.base_url, args.group, args.node)
        if args.pull_only:
            return 0

        if not (args.host and args.username):
            parser.error("--host and --username are required to push")
        # Prompt instead of taking passwords as arguments, so they never land in shell history.
        password = os.environ.get("SWITCH_PASSWORD") or getpass.getpass("SSH password: ")
        secret = os.environ.get("SWITCH_SECRET") or getpass.getpass("Enable secret (blank if none): ")

        from netmiko_pusher import push_config  # imported here so --pull-only works without netmiko
        push_config(host=args.host, username=args.username, password=password,
                    secret=secret, config_path=config_path)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("Workflow completed successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
