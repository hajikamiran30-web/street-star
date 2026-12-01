"""Generate one original 'In This Town...' short and queue it in Buffer."""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time, uuid
from pathlib import Path
from typing import Any
import requests
from dotenv import load_dotenv

BUFFER_ENDPOINT = "https://api.buffer.com"
FAL_MODEL = os.getenv("FAL_MODEL", "fal-ai/flux/schnell")
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "/tmp/itt-output"))

def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value: raise RuntimeError(f"Missing environment variable: {name}")
    return value

def graphql(query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    response = requests.post(BUFFER_ENDPOINT, headers={"Authorization": f"Bearer {required('BUFFER_API_KEY')}", "Content-Type": "application/json"}, json={"query": query, "variables": variables or {}}, timeout=45)
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"): raise RuntimeError("Buffer GraphQL error: " + json.dumps(payload["errors"]))
    return payload.get("data") or {}

def buffer_target() -> tuple[str, str]:
    orgs = graphql("query { account { organizations { id name } } }").get("account", {}).get("organizations", [])
    if not orgs: raise RuntimeError("Buffer returned no organizations.")
    org_id = os.getenv("BUFFER_ORGANIZATION_ID", "").strip()
    if org_id:
        org = next((o for o in orgs if o["id"] == org_id), None)
        if not org: raise RuntimeError("BUFFER_ORGANIZATION_ID is not accessible.")
    elif len(orgs) == 1: org = orgs[0]
    else: raise RuntimeError("Several Buffer organizations found; set BUFFER_ORGANIZATION_ID.")
    channels = graphql("""query GetChannels($organizationId: OrganizationId!) {
      channels(input: { organizationId: $organizationId }) { id name service }
    }""", {"organizationId": org["id"]}).get("channels", [])
    tiktok = [c for c in channels if "tiktok" in str(c.get("service", "")).lower()]
    wanted = os.getenv("BUFFER_TIKTOK_CHANNEL_ID", "").strip()
    if wanted:
        channel = next((c for c in tiktok if c["id"] == wanted), None)
        if not channel: raise RuntimeError("BUFFER_TIKTOK_CHANNEL_ID is not a TikTok channel in this organization.")
    elif len(tiktok) == 1: channel = tiktok[0]
    elif not tiktok: raise RuntimeError("No TikTok channel found in Buffer. Connect TikTok in Buffer first.")
    else: raise RuntimeError("Several TikTok channels found; set BUFFER_TIKTOK_CHANNEL_ID.")
    return org["id"], channel["id"]

def check_buffer() -> None:
    org_id, channel_id = buffer_target()
    print(f"Buffer OK. Organization ID: {org_id}")
    print(f"TikTok channel ID: {channel_id}")

def openai_post(url: str, **kwargs: Any) -> requests.Response:
    """Retry temporary OpenAI throttling and expose actionable API error details."""
    for attempt in range(4):
        response = requests.post(url, **kwargs)
        if response.status_code != 429:
            response.raise_for_status()
            return response
        try:
            error = response.json().get("error", {})
        except ValueError:
            error = {}
        code = error.get("code") or error.get("type") or "unknown_429"
        message = error.get("message") or response.text[:1000]
        if code in {
            "insufficient_quota", "credit_balance_exhausted",
            "organization_spend_limit_exceeded", "project_spend_limit_exceeded",
            "organization_usage_limit_exceeded",
        }:
            raise RuntimeError(
                f"OpenAI API 429 ({code}): {message}. "
                "Check API billing, prepaid credits, and organization/project usage limits."
            )
        if attempt == 3:
            raise RuntimeError(f"OpenAI API 429 ({code}) after 4 attempts: {message}")
        retry_after = response.headers.get("Retry-After")
        try:
            delay = max(1.0, float(retry_after)) if retry_after else float(2 ** (attempt + 1))
        except ValueError:
            delay = float(2 ** (attempt + 1))
        print(f"OpenAI temporary 429 ({code}); retrying in {delay:.0f}s...")
        time.sleep(min(delay, 60))
    raise RuntimeError("OpenAI request failed after retries.")


def create_story() -> dict[str, Any]:
    prompt = """Write an original English-language mystery story for TikTok channel 'In This Town...'.
Aim for 55-75 seconds spoken narration. Fictional American town, hook in first sentence,
escalating suspense, memorable twist/cliffhanger. Exactly 6 scenes. Avoid gore, real-person
claims, copyrighted characters, and claims that it is true. Return ONLY JSON with keys
title, caption, scenes. Each scene has narration (1-2 short sentences) and image_prompt
(detailed cinematic vertical 9:16 image prompt, no text/letters/logos). Caption under 180
characters with 3-5 relevant hashtags."""
    response = openai_post("https://api.openai.com/v1/chat/completions",
      headers={"Authorization": f"Bearer {required('OPENAI_API_KEY')}", "Content-Type": "application/json"},
      json={"model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"), "temperature": 0.9,
        "response_format": {"type": "json_object"},
        "messages": [{"role":"system","content":"You are a professional short-form mystery storyteller."},{"role":"user","content":prompt}]}, timeout=90)
    response.raise_for_status()
    story = json.loads(response.json()["choices"][0]["message"]["content"])
    scenes = story.get("scenes", [])
    if len(scenes) != 6 or not all(s.get("narration") and s.get("image_prompt") for s in scenes):
        raise RuntimeError("Story generator did not return exactly 6 complete scenes.")
    return story

def elevenlabs_audio(text: str, target: Path) -> None:
    response = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{required('ELEVENLABS_VOICE_ID')}",
      headers={"xi-api-key":required("ELEVENLABS_API_KEY"),"Content-Type":"application/json","Accept":"audio/mpeg"},
      json={"text":text,"model_id":os.getenv("ELEVENLABS_MODEL_ID","eleven_multilingual_v2"),
        "voice_settings":{"stability":0.48,"similarity_boost":0.78}}, timeout=120)
    response.raise_for_status()
    target.write_bytes(response.content)

def fal_image(prompt: str, target: Path) -> None:
    key = required("FAL_KEY")
    base = f"https://queue.fal.run/{FAL_MODEL}"
    r = requests.post(base, headers={"Authorization":f"Key {key}","Content-Type":"application/json"},
      json={"prompt":prompt+", cinematic photorealism, vertical portrait composition, 9:16",
        "image_size":"portrait_16_9","num_images":1,"output_format":"jpeg"}, timeout=60)
    r.raise_for_status()
    queued = r.json()
    status_url, response_url = queued.get("status_url"), queued.get("response_url")
    if not status_url or not response_url: raise RuntimeError("fal.ai did not return queue status/result URLs.")
    deadline = time.time()+300
    while time.time()<deadline:
        status = requests.get(status_url,headers={"Authorization":f"Key {key}"},timeout=30)
        status.raise_for_status()
        state=status.json().get("status")
        if state=="COMPLETED":
            result=requests.get(response_url,headers={"Authorization":f"Key {key}"},timeout=60)
            result.raise_for_status()
            images=result.json().get("images",[])
            if not images or not images[0].get("url"): raise RuntimeError("fal.ai returned no image.")
            img=requests.get(images[0]["url"],timeout=60); img.raise_for_status(); target.write_bytes(img.content); return
        if state not in {"IN_QUEUE","IN_PROGRESS"}: raise RuntimeError(f"Unexpected fal.ai state: {state}")
        time.sleep(4)
    raise TimeoutError("fal.ai image generation timed out after 5 minutes.")

def probe_duration(path: Path) -> float:
    p=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],check=True,capture_output=True,text=True)
    return max(1.0,float(p.stdout.strip()))

def render_video(story: dict[str, Any], work: Path) -> Path:
    clips=[]; captions=[]; cursor=0.0
    for i,scene in enumerate(story["scenes"],1):
        image=work/f"scene_{i}.jpg"; audio=work/f"scene_{i}.mp3"; clip=work/f"clip_{i}.mp4"
        fal_image(scene["image_prompt"],image); elevenlabs_audio(scene["narration"],audio); duration=probe_duration(audio)
        subprocess.run(["ffmpeg","-y","-loop","1","-i",str(image),"-i",str(audio),
          "-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
          "-t",f"{duration:.3f}","-r","30","-c:v","libx264","-preset","veryfast","-crf","24",
          "-c:a","aac","-b:a","128k","-shortest","-movflags","+faststart",str(clip)],check=True,capture_output=True)
        clips.append(clip); captions.append((cursor,cursor+duration,scene["narration"])); cursor+=duration
    concat=work/"concat.txt"; concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips),encoding="utf-8")
    raw=work/"combined.mp4"
    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy","-movflags","+faststart",str(raw)],check=True,capture_output=True)
    def stamp(t:float)->str:
        ms=int(t*1000); h,rem=divmod(ms,3600000); m,rem=divmod(rem,60000); s,milli=divmod(rem,1000)
        return f"{h:02}:{m:02}:{s:02},{milli:03}"
    srt=work/"captions.srt"; blocks=[]
    for i,(start,end,txt) in enumerate(captions,1):
        blocks.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{txt.replace('-->','—>').replace(chr(10),' ')}\n")
    srt.write_text("\n".join(blocks),encoding="utf-8")
    final=work/"in_this_town.mp4"; subpath=str(srt).replace("\\","/").replace(":","\\:")
    subprocess.run(["ffmpeg","-y","-i",str(raw),"-vf",f"subtitles='{subpath}':force_style='FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=120'",
      "-c:v","libx264","-preset","veryfast","-crf","24","-c:a","copy","-movflags","+faststart",str(final)],check=True,capture_output=True)
    return final

def upload_cloudinary(video: Path) -> str:
    import cloudinary, cloudinary.uploader
    cloudinary.config(cloud_name=required("CLOUDINARY_CLOUD_NAME"),api_key=required("CLOUDINARY_API_KEY"),
      api_secret=required("CLOUDINARY_API_SECRET"),secure=True)
    result=cloudinary.uploader.upload_large(str(video),resource_type="video",
      folder=os.getenv("CLOUDINARY_FOLDER","in-this-town"),public_id=f"itt_{uuid.uuid4().hex}",overwrite=False)
    url=result.get("secure_url")
    if not url or not url.startswith("https://"): raise RuntimeError("Cloudinary returned no public HTTPS URL.")
    return url

def queue_buffer_post(text: str, video_url: str) -> dict[str, Any]:
    _,channel_id=buffer_target()
    query="""mutation QueueVideo($input: CreatePostInput!) {
      createPost(input:$input) {
        ... on PostActionSuccess { post { id text dueAt } }
        ... on MutationError { message }
      }
    }"""
    data=graphql(query,{"input":{"text":text,"channelId":channel_id,
      "schedulingType":os.getenv("BUFFER_SCHEDULING_TYPE","automatic"),"mode":"addToQueue",
      "assets":[{"video":{"url":video_url,"metadata":{"thumbnailOffset":1500}}}],"aiAssisted":True}})
    result=data.get("createPost") or {}
    if result.get("message"): raise RuntimeError("Buffer rejected post: "+result["message"])
    post=result.get("post")
    if not post or not post.get("id"): raise RuntimeError("Buffer did not confirm video post creation.")
    return post

def run_pipeline() -> None:
    OUTPUT_DIR.mkdir(parents=True,exist_ok=True); work=OUTPUT_DIR/uuid.uuid4().hex; work.mkdir(parents=True)
    print("Creating original story..."); story=create_story()
    print("Generating six images and voice segments; rendering vertical MP4...")
    video=render_video(story,work); print(f"Rendered {video.stat().st_size} bytes")
    print("Uploading to Cloudinary..."); url=upload_cloudinary(video)
    print("Queuing in Buffer..."); post=queue_buffer_post(story["caption"],url)
    print(f"SUCCESS: Buffer post {post['id']} queued for {post.get('dueAt')}")
    print("Confirm final TikTok publication in Buffer; notification-based channels may require manual confirmation.")

def main()->int:
    load_dotenv(); parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true"); parser.add_argument("--run",action="store_true"); args=parser.parse_args()
    try:
        if args.check: check_buffer()
        elif args.run: check_buffer(); run_pipeline()
        else: parser.print_help(); return 2
    except Exception as exc:
        print(f"ERROR: {exc}",file=sys.stderr); return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
