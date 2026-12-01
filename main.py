"""Generate one original 'In This Town...' short and queue it in Buffer.

Run modes:
  python main.py --check   Validate Buffer credentials and locate TikTok channel.
  python main.py --run     Generate narration + images, render MP4, upload, queue in Buffer.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

BUFFER_ENDPOINT = "https://api.buffer.com"
FAL_MODEL = os.getenv("FAL_MODEL", "fal-ai/flux/schnell")
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "/tmp/itt-output"))


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing environment variable: {name}")
    return value


def graphql(query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    response = requests.post(
        BUFFER_ENDPOINT,
        headers={
            "Authorization": f"Bearer {required('BUFFER_API_KEY')}",
            "Content-Type": "application/json",
        },
        json={"query": query, "variables": variables or {}},
        timeout=45,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError("Buffer GraphQL error: " + json.dumps(payload["errors"]))
    return payload.get("data") or {}


def buffer_target() -> tuple[str, str]:
    orgs = graphql("""
      query GetOrganizations {
        account { organizations { id name } }
      }
    """).get("account", {}).get("organizations", [])
    if not orgs:
        raise RuntimeError("Buffer returned no organizations.")
    org_id = os.getenv("BUFFER_ORGANIZATION_ID", "").strip()
    if org_id:
        org = next((o for o in orgs if o["id"] == org_id), None)
        if not org:
            raise RuntimeError("BUFFER_ORGANIZATION_ID is not accessible.")
    elif len(orgs) == 1:
        org = orgs[0]
    else:
        raise RuntimeError("Several Buffer organizations found; set BUFFER_ORGANIZATION_ID.")

    channels = graphql("""
      query GetChannels($organizationId: OrganizationId!) {
        channels(input: { organizationId: $organizationId }) {
          id name service
        }
      }
    """, {"organizationId": org["id"]}).get("channels", [])
    tiktok = [c for c in channels if "tiktok" in str(c.get("service", "")).lower()]
    wanted = os.getenv("BUFFER_TIKTOK_CHANNEL_ID", "").strip()
    if wanted:
        channel = next((c for c in tiktok if c["id"] == wanted), None)
        if not channel:
            raise RuntimeError("BUFFER_TIKTOK_CHANNEL_ID is not a TikTok channel in this organization.")
    elif len(tiktok) == 1:
        channel = tiktok[0]
    elif not tiktok:
        raise RuntimeError("No TikTok channel found in Buffer. Connect TikTok in Buffer first.")
    else:
        raise RuntimeError("Several TikTok channels found; set BUFFER_TIKTOK_CHANNEL_ID.")
    return org["id"], channel["id"]


def check_buffer() -> None:
    org_id, channel_id = buffer_target()
    print(f"Buffer OK. Organization ID: {org_id}")
    print(f"TikTok channel ID: {channel_id}")


def create_story() -> dict[str, Any]:
    key = required("OPENAI_API_KEY")
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    prompt = """Write an original English-language mystery story for a TikTok channel named
'In This Town...'. The setting is a fictional American town. Aim for 55-75 seconds
of spoken narration. Create exactly 6 scenes. Build a strong hook in the first
sentence, escalate suspense, and end with a memorable twist or cliffhanger.
Avoid gore, real-person claims, copyrighted characters, and claims that the story
is true. Return ONLY valid JSON with keys: title, caption, scenes.
Each scenes item must have: narration (1-2 short spoken sentences), image_prompt
(one detailed cinematic vertical 9:16 image prompt; no text/letters/logos).
Caption should be under 180 characters and include 3-5 relevant hashtags."""
    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0.9,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "You are a professional short-form mystery storyteller."},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=90,
    )
    response.raise_for_status()
    data = response.json()
    story = json.loads(data["choices"][0]["message"]["content"])
    scenes = story.get("scenes", [])
    if len(scenes) != 6 or not all(s.get("narration") and s.get("image_prompt") for s in scenes):
        raise RuntimeError("Story generator did not return exactly 6 complete scenes.")
    return story


def elevenlabs_audio(text: str, target: Path) -> None:
    voice_id = required("ELEVENLABS_VOICE_ID")
    response = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        headers={
            "xi-api-key": required("ELEVENLABS_API_KEY"),
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        json={
            "text": text,
            "model_id": os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2"),
            "voice_settings": {"stability": 0.48, "similarity_boost": 0.78},
        },
        timeout=120,
    )
    response.raise_for_status()
    target.write_bytes(response.content)


def fal_image(prompt: str, target: Path) -> None:
    key = required("FAL_KEY")
    base = f"https://queue.fal.run/{FAL_MODEL}"
    response = requests.post(
        base,
        headers={"Authorization": f"Key {key}", "Content-Type": "application/json"},
        json={
            "prompt": prompt + ", cinematic photorealism, vertical portrait composition, 9:16",
            "image_size": "portrait_16_9",
            "num_images": 1,
            "output_format": "jpeg",
        },
        timeout=60,
    )
    response.raise_for_status()
    queued = response.json()
    status_url = queued.get("status_url")
    response_url = queued.get("response_url")
    if not status_url or not response_url:
        raise RuntimeError("fal.ai did not return queue status/result URLs.")
    deadline = time.time() + 300
    while time.time() < deadline:
        status = requests.get(status_url, headers={"Authorization": f"Key {key}"}, timeout=30)
        status.raise_for_status()
        state = status.json().get("status")
        if state == "COMPLETED":
            result = requests.get(response_url, headers={"Authorization": f"Key {key}"}, timeout=60)
            result.raise_for_status()
            images = result.json().get("images", [])
            if not images or not images[0].get("url"):
                raise RuntimeError("fal.ai completed without returning an image URL.")
            image = requests.get(images[0]["url"], timeout=60)
            image.raise_for_status()
            target.write_bytes(image.content)
            return
        if state not in {"IN_QUEUE", "IN_PROGRESS"}:
            raise RuntimeError(f"Unexpected fal.ai queue state: {state}")
        time.sleep(4)
    raise TimeoutError("fal.ai image generation timed out after 5 minutes.")


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return max(1.0, float(result.stdout.strip()))


def render_video(story: dict[str, Any], work: Path) -> Path:
    clips: list[Path] = []
    captions: list[tuple[float, float, str]] = []
    cursor = 0.0
    for index, scene in enumerate(story["scenes"], start=1):
        image = work / f"scene_{index}.jpg"
        audio = work / f"scene_{index}.mp3"
        clip = work / f"clip_{index}.mp4"
        fal_image(scene["image_prompt"], image)
        elevenlabs_audio(scene["narration"], audio)
        duration = probe_duration(audio)
        # Each scene is a subtle, slow push-in over a still generated image.
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(image), "-i", str(audio),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
            "-t", f"{duration:.3f}", "-r", "30",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
            str(clip),
        ], check=True, capture_output=True)
        clips.append(clip)
        captions.append((cursor, cursor + duration, scene["narration"]))
        cursor += duration

    concat_file = work / "concat.txt"
    concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips), encoding="utf-8")
    raw_video = work / "combined.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", "-movflags", "+faststart", str(raw_video),
    ], check=True, capture_output=True)

    srt = work / "captions.srt"
    def stamp(seconds: float) -> str:
        ms = int(seconds * 1000)
        h, rem = divmod(ms, 3_600_000)
        m, rem = divmod(rem, 60_000)
        s, milli = divmod(rem, 1000)
        return f"{h:02}:{m:02}:{s:02},{milli:03}"
    blocks = []
    for i, (start, end, text) in enumerate(captions, start=1):
        safe = text.replace("-->", "—>").replace("\n", " ")
        blocks.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{safe}\n")
    srt.write_text("\n".join(blocks), encoding="utf-8")
    final = work / "in_this_town.mp4"
    subtitle_path = str(srt).replace("\\", "/").replace(":", "\\:")
    subprocess.run([
        "ffmpeg", "-y", "-i", str(raw_video),
        "-vf", f"subtitles='{subtitle_path}':force_style='FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=120'",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-c:a", "copy", "-movflags", "+faststart", str(final),
    ], check=True, capture_output=True)
    return final


def upload_cloudinary(video: Path) -> str:
    import cloudinary
    import cloudinary.uploader

    cloudinary.config(
        cloud_name=required("CLOUDINARY_CLOUD_NAME"),
        api_key=required("CLOUDINARY_API_KEY"),
        api_secret=required("CLOUDINARY_API_SECRET"),
        secure=True,
    )
    result = cloudinary.uploader.upload_large(
        str(video),
        resource_type="video",
        folder=os.getenv("CLOUDINARY_FOLDER", "in-this-town"),
        public_id=f"itt_{uuid.uuid4().hex}",
        overwrite=False,
    )
    url = result.get("secure_url")
    if not url or not url.startswith("https://"):
        raise RuntimeError("Cloudinary did not return a public HTTPS video URL.")
    return url


def queue_buffer_post(text: str, video_url: str) -> dict[str, Any]:
    _, channel_id = buffer_target()
    query = """
      mutation QueueVideo($input: CreatePostInput!) {
        createPost(input: $input) {
          ... on PostActionSuccess {
            post { id text dueAt }
          }
          ... on MutationError { message }
        }
      }
    """
    data = graphql(query, {
        "input": {
            "text": text,
            "channelId": channel_id,
            "schedulingType": os.getenv("BUFFER_SCHEDULING_TYPE", "automatic"),
            "mode": "addToQueue",
            "assets": [{"video": {"url": video_url, "metadata": {"thumbnailOffset": 1500}}}],
            "aiAssisted": True,
        }
    })
    result = data.get("createPost") or {}
    if result.get("message"):
        raise RuntimeError("Buffer rejected the post: " + result["message"])
    post = result.get("post")
    if not post or not post.get("id"):
        raise RuntimeError("Buffer did not confirm creation of the video post.")
    return post


def run_pipeline() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    work = OUTPUT_DIR / uuid.uuid4().hex
    work.mkdir(parents=True)
    print("Creating an original story...")
    story = create_story()
    print("Generating six images and voice segments; rendering vertical MP4...")
    video = render_video(story, work)
    print(f"Video rendered: {video.stat().st_size} bytes")
    print("Uploading video to Cloudinary...")
    public_url = upload_cloudinary(video)
    print("Queuing video in Buffer...")
    post = queue_buffer_post(story["caption"], public_url)
    print(f"SUCCESS: Buffer post {post['id']} queued for {post.get('dueAt')}")
    print("No claim of TikTok publication is made until Buffer shows the post as sent.")


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Check Buffer connectivity without publishing.")
    parser.add_argument("--run", action="store_true", help="Generate one video and queue it in Buffer.")
    args = parser.parse_args()
    try:
        if args.check:
            check_buffer()
        elif args.run:
            check_buffer()
            run_pipeline()
        else:
            parser.print_help()
            return 2
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
