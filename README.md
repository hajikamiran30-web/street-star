# In This Town — Automated TikTok Story Channel

English-language fictional mystery / fantasy shorts for the TikTok channel “In This Town...”.

## What the worker does
Each scheduled run:
1. Creates an original six-scene story with OpenAI.
2. Generates one vertical image per scene with fal.ai FLUX Schnell.
3. Generates narration for each scene with ElevenLabs.
4. Renders a vertical 1080×1920 MP4 with FFmpeg and burned-in captions.
5. Uploads the MP4 to Cloudinary as a public HTTPS asset.
6. Queues the video on the connected TikTok channel through Buffer.

## Schedule
Railway cron is configured for **02:00 and 14:00 UTC** every day (approximately 21:00 and 09:00 US Eastern in standard time). Railway cron uses UTC. The worker must exit after each run; this project is configured as a scheduled job.

## Required Railway service variables
Add these in the Railway service's **Variables** tab. Do not commit real values or paste keys into chat.

| Variable | Required | Purpose |
|---|---:|---|
| `BUFFER_API_KEY` | yes | Buffer GraphQL API key |
| `OPENAI_API_KEY` | yes | Story generation |
| `ELEVENLABS_API_KEY` | yes | Voice narration |
| `ELEVENLABS_VOICE_ID` | yes | Selected narrator voice |
| `FAL_KEY` | yes | Image generation |
| `CLOUDINARY_CLOUD_NAME` | yes | Public video hosting |
| `CLOUDINARY_API_KEY` | yes | Cloudinary upload |
| `CLOUDINARY_API_SECRET` | yes | Cloudinary upload |
| `BUFFER_ORGANIZATION_ID` | if multiple orgs | Select Buffer workspace |
| `BUFFER_TIKTOK_CHANNEL_ID` | if multiple TikTok channels | Select target TikTok profile |

Optional settings: `OPENAI_MODEL` (default `gpt-4.1-mini`), `FAL_MODEL` (default `fal-ai/flux/schnell`), `ELEVENLABS_MODEL_ID` (default `eleven_multilingual_v2`), `BUFFER_SCHEDULING_TYPE` (default `automatic`), `CLOUDINARY_FOLDER`.

## Safety and publishing
- The worker creates and queues videos; it does not bypass Buffer or TikTok account restrictions.
- TikTok supports automatic or reminder-based scheduling in Buffer. Automatic publishing must be available and enabled for the connected channel. Reminder-based posts still require a person to publish manually.
- A successful Buffer queue response confirms scheduling, not that TikTok has published the video. Verify the first scheduled post in Buffer before relying on unattended posting.
- API keys are only read from Railway environment variables. Never store them in Git.

## Manual commands
- `python main.py --check`: verify Buffer access and find the TikTok channel without publishing.
- `python main.py --run`: generate one video and add it to the Buffer queue.

## Current status
The code and Railway cron configuration are committed. The end-to-end pipeline is **not yet verified**: production secrets have not been confirmed in Railway and no live test video has been queued or published.
