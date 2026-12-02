---
name: buffer-publisher
description: Queue a QA-approved video to the configured TikTok channel through Buffer, with dry-run safeguards.
---

# Buffer Publisher

## Preconditions
- QA report passes all blocking checks.
- Explicit publishing mode is enabled.
- Buffer credentials and target channel are configured as environment secrets.
- Public media URL is reachable and the video meets channel limits.

## Safety
- Never print or commit credentials.
- Never publish during unit/integration tests.
- Dry-run must be the default for local development.
- Confirm the Buffer mutation response contains a post ID before reporting success.
- Report "queued" rather than "published" until TikTok status confirms publication.
- If scheduling mode is reminder-based, disclose that a person must complete publication.

## Output
Post ID, scheduled time if returned, channel identifier (non-secret), media URL, and queue status.
