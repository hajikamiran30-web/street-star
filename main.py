"""Safe connection preflight for the In This Town TikTok automation."""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

import requests
from dotenv import load_dotenv

BUFFER_ENDPOINT = "https://api.buffer.com"


def buffer_graphql(query: str) -> dict[str, Any]:
    token = os.getenv("BUFFER_API_KEY", "").strip()
    if not token:
        raise RuntimeError("BUFFER_API_KEY is missing.")
    response = requests.post(
        BUFFER_ENDPOINT,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={"query": query},
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError(json.dumps(payload["errors"], ensure_ascii=False))
    return payload.get("data") or {}


def check_buffer() -> None:
    data = buffer_graphql(
        """
        query AutomationPreflight {
          account {
            organizations {
              id
              name
            }
          }
        }
        """
    )
    organizations = (data.get("account") or {}).get("organizations") or []
    if not organizations:
        raise RuntimeError("Buffer API connected, but no organizations were returned.")

    selected_org = os.getenv("BUFFER_ORGANIZATION_ID", "").strip()
    if selected_org:
        organization = next((o for o in organizations if o.get("id") == selected_org), None)
        if not organization:
            raise RuntimeError("BUFFER_ORGANIZATION_ID does not match an accessible organization.")
    else:
        if len(organizations) != 1:
            print("Buffer organizations found:")
            for org in organizations:
                print(f"- {org.get('name')} ({org.get('id')})")
            raise RuntimeError("Set BUFFER_ORGANIZATION_ID to the intended organization.")
        organization = organizations[0]

    org_id = organization["id"]
    channel_data = buffer_graphql(
        """
        query AutomationChannels($organizationId: OrganizationId!) {
          channels(input: { organizationId: $organizationId }) {
            id
            name
            service
            displayName
          }
        }
        """
    )
    channels = channel_data.get("channels") or []
    print(f"Buffer connection: OK — organization {organization.get('name')} ({org_id})")
    if not channels:
        print("No connected channels were returned.")
        return

    for channel in channels:
        print(
            f"- {channel.get('name')} | service={channel.get('service')} "
            f"| display={channel.get('displayName')} | id={channel.get('id')}"
        )

    tiktok = [c for c in channels if str(c.get("service", "")).lower() in {"tiktok", "tiktok_business"}]
    if not tiktok:
        print("WARNING: No TikTok channel found in this Buffer organization.")
    else:
        print(f"TikTok channels found: {len(tiktok)}")
        configured_id = os.getenv("BUFFER_TIKTOK_CHANNEL_ID", "").strip()
        if configured_id and not any(c.get("id") == configured_id for c in tiktok):
            raise RuntimeError("BUFFER_TIKTOK_CHANNEL_ID is not one of the returned TikTok channels.")


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Check Buffer connectivity only; never publish.")
    args = parser.parse_args()

    if not args.check:
        print("Production is not enabled yet. Run with --check for the safe Buffer preflight.")
        return 2

    try:
        check_buffer()
    except Exception as exc:
        print(f"Preflight failed: {exc}", file=sys.stderr)
        return 1
    print("Preflight completed. No post was created or published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
