# In This Town — TikTok Automation

Private automation project for an English-language mystery / fantasy TikTok channel.

## Planned workflow
1. Generate original short-form stories and scene prompts.
2. Create narration and visual assets using the configured providers.
3. Render vertical MP4 videos (9:16) with captions.
4. Upload finished MP4 files to Cloudinary (public HTTPS delivery URL).
5. Create scheduled TikTok posts through Buffer's current GraphQL API.
6. Record each run and stop safely when configuration or publishing checks fail.

## Important publishing note
TikTok can be configured in Buffer for automatic publishing or notification reminders. The project must inspect the connected channel and a real test post before claiming unattended publishing works. A reminder is not an automatically published video.

## Current status
Initial project scaffold. No API credentials are stored in this repository. No videos have been generated or published yet.

## Configuration
Copy the variables from `.env.example` into the hosting provider's secret/environment-variable settings. Never commit a real `.env` file or paste API keys into chat.

Required for the first connection test:
- `BUFFER_API_KEY`

For the complete production pipeline, additional credentials will be needed:
- `OPENAI_API_KEY`
- `ELEVENLABS_API_KEY`
- `FAL_KEY` (or `REPLICATE_API_TOKEN`)
- `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`

## Local / cloud preflight
Run `python main.py --check`. It validates required configuration and queries Buffer for organizations and connected channels without creating or publishing a post.

The production scheduler and media-generation steps will only be enabled after the preflight and an end-to-end test pass.
