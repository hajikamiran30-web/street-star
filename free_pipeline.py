from __future__ import annotations
import hashlib, json, os, random, re, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import requests
from agent_team import run_agent_team
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path("output")
TARGET_SECONDS = 67
SCENE_COUNT = 24
BUFFER_URL = "https://api.buffer.com"

# Original, reusable story frameworks. No paid text/image/voice API is called.
CHARACTERS = {
  "Sami": "13-year-old blocky Egyptian boy, warm brown skin, short curly black hair, turquoise-blue tunic, gold sash, brown sandals, small bronze scarab necklace",
  "Layla": "15-year-old blocky Egyptian girl, warm brown skin, long dark braids, crimson-red scarf, cream tunic, gold wrist cuffs, small brass lantern",
  "Pharaoh": "tall blocky Egyptian ruler, bronze skin, black-and-gold nemes headdress, white-and-gold royal robe, broad gold collar, glowing amber eyes",
  "Father": "middle-aged blocky Egyptian man, warm brown skin, close-cropped dark hair, sandstone work tunic, bronze tool belt",
  "Mother": "adult blocky Egyptian woman, warm brown skin, long dark braided hair, ivory robe, turquoise necklace, gentle amber eyes",
  "High Priest": "elderly blocky Egyptian priest, deep brown skin, shaved head, dark red ceremonial robe, tall gold collar, carved staff",
 "Guardian": "towering sandstone sphinx guardian statue with worn hieroglyphs, broad stone paws, and dim amber eyes",
 "Guard": "weathered blocky Egyptian temple guard, dark bronze skin, linen armor, blue shoulder wrap, bronze spear"
}
STYLE_BIBLE = "Original polished 3D voxel sandbox-game animation; expressive blocky characters; detailed Egyptian desert city, pyramids, temple, Nile and ancient stonework; cinematic volumetric lighting; saturated sandstone, teal, gold and deep navy palette; readable silhouettes; vertical 9:16; consistent character models, outfits and props; no logos or readable text."
SHOT_TYPES = ["wide establishing shot","medium two-character tracking shot","tight facial close-up","low-angle hero shot","high overhead reveal","over-the-shoulder clue shot","extreme close-up of a hand and artifact","side-profile tracking shot","crane-down into a hidden passage","wide silhouette against glowing architecture","slow dolly-in on a frightened face","three-quarter orbit around the characters","POV looking through an ancient doorway","Dutch-angle suspense shot","close-up reaction shot","low tracking shot along the floor","top-down view of a puzzle or symbol","long-lens shot through temple columns","wide environmental reveal","medium shot with strong foreground framing","close-up of a decisive hand movement","high-angle pullback over the Nile","heroic low-angle final reveal","still symmetrical closing composition"]
CAMERA_MOVES = ["slow leftward dolly with a gentle push-in","leftward side-track while the two characters hurry forward","measured leftward push toward the eyes","leftward crane rise toward the temple roof","leftward overhead drift revealing the courtyard","leftward over-shoulder slide toward the clue","short leftward macro slide across the artifact","leftward lateral track matching the character's step","leftward crane descent into the passage","slow leftward drift across the silhouette","leftward dolly-in with a restrained focus pull","leftward orbit arc that keeps the characters centered","leftward POV glide through the doorway","leftward diagonal track with a subtle tilt","leftward push-in on the reaction","leftward floor-level tracking move","leftward top-down drift across the puzzle","leftward telephoto slide between columns","leftward wide dolly revealing the full environment","leftward parallax move past a foreground pillar","leftward close tracking move toward the hand","leftward aerial drift above the river","leftward rising reveal toward the hero","slow leftward pullback into a composed final frame"]
SET_NAMES = ["desert-reveal","torch-corridor","mirror-temple","guardian-hall","treasure-chamber","throne-portal"]

EGYPT_STORIES = [
  {"title":"The Pharaoh's Last Reflection","logline":"A mirror predicts Layla's disappearance, but Sami discovers it is showing the Pharaoh's stolen future.","scenes":[
    "In this town, nobody is allowed to look into the Pharaoh's mirror after sunset.",
    "When Layla breaks the rule, her reflection whispers a warning.",
    "Tomorrow's palace appears in the glass, burning beneath a blue moon.",
    "An older Sami begs them not to trust the king.",
    "By sunrise, everyone forgets Sami, except a blind stone guardian.",
    "It leads him beneath the pyramid to a hall of frozen shadows.",
    "There, Layla stands beside a throne, wearing the Pharaoh's golden crown.",
    "The king steps from the mirror with Sami's face.",
    "He has stolen possible futures to keep himself alive.",
    "Sami can shatter the glass, but Layla may vanish too.",
    "He gives up his own future, and the mirror explodes in sunlight.",
    "The town remembers him again, but his reflection still blinks late."
  ]},
  {"title":"The City Beneath the Sphinx","logline":"Three knocks reveal a hidden city and a choice that could save Sami's father or flood his home.","scenes":[
    "In this town, nobody is allowed to knock on the Sphinx after dark.",
    "Three knocks make the Nile flow backwards beneath the moon.",
    "A stone key appears in Sami's father's abandoned workshop.",
    "The Sphinx opens one eye and whispers Sami's childhood name.",
    "Its paw reveals stairs descending beneath the riverbed.",
    "Below, a forgotten city glows with blue lanterns.",
    "Its shadowless people call Sami the keeper who abandoned them.",
    "A glass tomb reveals his missing father, still alive.",
    "The Sphinx has been holding back a desert flood.",
    "Freeing his father could drown every street above.",
    "Sami and Layla turn the ancient key together.",
    "The river returns to its channel, but the Sphinx closes its eye."
  ]},
  {"title":"The Lantern That Remembered","logline":"A sacred lantern leads two siblings to their missing mother and awakens the guardian beneath the Nile.","scenes":[
    "In this town, nobody is allowed to let the sacred lantern go dark.",
    "Its blue flame whispers Layla's name in their mother's voice.",
    "Across the Nile, buried statues rise and face the light.",
    "The high priest orders Sami to lock the lantern away.",
    "But its glow reveals a second river beneath the first.",
    "A city sleeps underwater beneath a ceiling of stars.",
    "Their missing mother taps twice from behind the glass.",
    "She points toward an obelisk beyond the silent market.",
    "A black-stone map reveals the lantern's real purpose.",
    "It keeps an ancient river guardian asleep beneath the temple.",
    "Sami raises the flame; the guardian wakes and bows.",
    "Their mother steps from the water holding the scarab's missing half."
  ]}
]
def font(size: int):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"):
        if Path(p).exists(): return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def make_scene(path: Path, index: int, seed: int, title: str):
    rng = random.Random(seed + index * 97)
    w, h = 720, 1280
    im = Image.new("RGB", (w, h))
    pix = im.load()
    top = (8, 13, 30); bottom = (35, 38, 58)
    for y in range(h):
        t = y / h
        c = tuple(int(top[k] * (1-t) + bottom[k] * t) for k in range(3))
        for x in range(w): pix[x, y] = c
    d = ImageDraw.Draw(im, "RGBA")
    # Moon, stars, fog and a small-town silhouette create original visuals locally.
    for _ in range(85):
        x, y = rng.randrange(w), rng.randrange(20, 760)
        r = rng.choice([1, 2, 3])
        d.ellipse((x-r, y-r, x+r, y+r), fill=(210, 220, 245, rng.randrange(90, 210)))
    mx, my = rng.randrange(430, 600), rng.randrange(180, 340)
    d.ellipse((mx-70, my-70, mx+70, my+70), fill=(220, 224, 214, 235))
    d.ellipse((mx-48, my-82, mx+85, my+55), fill=(12, 19, 38, 255))
    # Layered hills
    d.polygon([(0,760),(130,650),(280,770),(450,630),(720,760),(720,1280),(0,1280)], fill=(16,25,38,255))
    d.polygon([(0,850),(180,740),(360,860),(540,720),(720,850),(720,1280),(0,1280)], fill=(11,18,29,255))
    # Houses
    for hx in range(-30, 760, 125):
        bw = rng.randrange(70, 105); bh = rng.randrange(120, 250); by = 920-rng.randrange(0,100)
        d.rectangle((hx,by-bh,hx+bw,by), fill=(8,12,21,255))
        d.polygon([(hx-12,by-bh),(hx+bw//2,by-bh-55),(hx+bw+12,by-bh)], fill=(6,10,18,255))
        for wy in range(by-bh+35, by-25, 55):
            for wx in (hx+18,hx+52):
                if wx < hx+bw-8 and rng.random() < .42:
                    d.rectangle((wx,wy,wx+13,wy+22), fill=(255,190,95,210))
    # Atmospheric fog bands
    for y in (790, 890, 1000):
        d.rectangle((0,y,w,y+35), fill=(170,185,205,18))
    # Scene title card, safely inside TikTok UI margins
    d.rounded_rectangle((38,70,682,190), radius=24, fill=(4,8,18,150), outline=(210,220,240,70), width=2)
    d.text((62,102), "IN THIS TOWN...", font=font(34), fill=(242,238,226,255))
    d.text((42,1110), f"FILE {index+1:02d}", font=font(25), fill=(220,225,235,220))
    im = im.filter(ImageFilter.GaussianBlur(0.35))
    im.save(path, quality=90)

def stamp(t: float) -> str:
    ms=int(t*1000); h,rem=divmod(ms,3600000); m,rem=divmod(rem,60000); s,ms=divmod(rem,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def run_ffmpeg(args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def generate_word_cues(audio: Path):
    from faster_whisper import WhisperModel
    model_name=os.getenv("WHISPER_MODEL","small.en")
    model=WhisperModel(model_name,device="cpu",compute_type="int8")
    segments,_=model.transcribe(str(audio),language="en",word_timestamps=True,vad_filter=True,beam_size=5)
    cues=[]
    for segment in segments:
        for word in segment.words or []:
            token=word.word.strip()
            if not token:
                continue
            start=max(0.0,float(word.start))
            end=max(start+0.08,float(word.end))
            cues.append((start,end,token))
    if len(cues)<90:
        raise RuntimeError(f"Whisper produced only {len(cues)} word timestamps; expected at least 90.")
    return cues



def render_blender_clip(blender: str, script: Path, clip: Path, audio: Path,
                        duration: float, scene_index: int, seed: int,
                        title: str, narration: str) -> Path:
    """Render one isolated Blender scene; the caller bounds concurrent workers."""
    print(f"BLENDER_SCENE_START {scene_index + 1}/{SCENE_COUNT}", flush=True)
    cmd = [
        blender, "-b", "--threads", "1", "--python-exit-code", "1",
        "--python", str(script), "--",
        "--output", str(clip), "--duration", f"{duration:.6f}",
        "--scene-index", str(scene_index), "--seed", str(seed),
        "--title", title, "--narration", narration,
    ]
    try:
        result = subprocess.run(
            cmd, check=True, capture_output=True, text=True, timeout=45 * 60
        )
    except subprocess.TimeoutExpired as exc:
        print(f"BLENDER_SCENE_TIMEOUT {scene_index + 1}: 45 minutes", flush=True)
        raise RuntimeError(
            f"Blender scene {scene_index + 1} exceeded its 45-minute safety timeout."
        ) from exc
    except subprocess.CalledProcessError as exc:
        print("BLENDER_STDOUT:", (exc.stdout or "")[-4000:], flush=True)
        print("BLENDER_STDERR:", (exc.stderr or "")[-8000:], flush=True)
        raise
    if result.stdout:
        print(result.stdout[-1600:], flush=True)
    if not clip.exists() or clip.stat().st_size == 0:
        raise RuntimeError(f"Blender did not produce scene clip {scene_index}.")
    with_audio = clip.with_name(clip.stem + "_audio.mp4")
    run_ffmpeg([
        "ffmpeg", "-y", "-i", str(clip), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0", "-t", f"{duration:.6f}",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart", str(with_audio),
    ])
    print(f"BLENDER_SCENE_DONE {scene_index + 1}/{SCENE_COUNT}", flush=True)
    return with_audio


def render(title: str, scenes: list[dict], work: Path) -> Path:
    clips=[None] * len(scenes); audio_entries=[]
    profiles = {
        "preview": {"width": 540, "height": 960, "samples": 8},
        "production": {"width": 900, "height": 1600, "samples": 48},
    }
    profile_name = os.getenv("VIDEO_RENDER_PROFILE", "production").strip().lower()
    if profile_name not in profiles:
        raise RuntimeError(f"Unknown VIDEO_RENDER_PROFILE: {profile_name}")
    profile = profiles[profile_name]
    (work / "quality_profile.json").write_text(json.dumps({
        "profile": profile_name,
        "source_resolution": f'{profile["width"]}x{profile["height"]}',
        "eevee_samples": profile["samples"],
        "native_fps": 30,
        "master_resolution": "1080x1920",
        "master_codec": "h264",
        "master_crf": 16 if profile_name == "production" else 20,
        "master_preset": "slow" if profile_name == "production" else "medium",
    }, indent=2) + "\n", encoding="utf-8")
    audio_dir=work/"audio"; audio_dir.mkdir(parents=True,exist_ok=True)
    shots_dir=work/"shots"; shots_dir.mkdir(parents=True,exist_ok=True)
    render_dir=work/"render"; render_dir.mkdir(parents=True,exist_ok=True)
    blender = shutil.which("blender")
    require_3d = os.getenv("REQUIRE_3D", "").lower() in {"1", "true", "yes"}
    if require_3d and not blender:
        raise RuntimeError("REQUIRE_3D is enabled but Blender is not installed.")
    mode = "BLENDER_VOXEL_3D" if blender else "STATIC_FALLBACK"
    print("RENDER_MODE:", mode, flush=True)
    render_workers = max(1, min(4, int(os.getenv("VIDEO_RENDER_WORKERS", "4"))))
    print(f"RENDER_WORKERS: {render_workers}", flush=True)
    executor = ThreadPoolExecutor(max_workers=render_workers) if blender else None
    render_futures = {}
    prepared=[]
    piper_model=os.getenv("PIPER_MODEL","en_US-john-medium")
    piper_data=os.getenv("PIPER_DATA_DIR",str(ROOT/".piper"))
    for i, scene in enumerate(scenes):
        narration = scene["narration"]
        audio=audio_dir/f"voice_{i}.wav"
        raw_audio=audio_dir/f"voice_{i}_raw.wav"
        subprocess.run(["python","-m","piper","-m",piper_model,"--data-dir",piper_data,
                        "--sentence-silence","0.12","-f",str(raw_audio),"--",narration],check=True)
        run_ffmpeg(["ffmpeg","-y","-i",str(raw_audio),"-af","atempo=0.95,apad=pad_dur=0.10",str(audio)])
        raw_audio.unlink(missing_ok=True)
        probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)],check=True,capture_output=True,text=True)
        prepared.append({"scene_index":i,"scene":scene,"audio":audio,"base_duration":float(probe.stdout.strip())})

    base_total=sum(max(2.0,item["base_duration"]) for item in prepared)
    speed_factor=1.0
    if base_total > TARGET_SECONDS:
        speed_factor=base_total/TARGET_SECONDS
        if speed_factor > 1.08:
            raise RuntimeError(f"Narration takes {base_total:.2f}s before scene holds; shorten the script rather than rushing the voice.")
        for item in prepared:
            sped=audio_dir/f"voice_{item['scene_index']}_paced.wav"
            run_ffmpeg(["ffmpeg","-y","-i",str(item["audio"]),"-af",f"atempo={speed_factor:.5f}",str(sped)])
            sped.replace(item["audio"])
            probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(item["audio"])],check=True,capture_output=True,text=True)
            item["base_duration"]=float(probe.stdout.strip())
        base_total=sum(max(2.0,item["base_duration"]) for item in prepared)

    if base_total > 70:
        raise RuntimeError(f"Narration still exceeds the 70-second hard limit after gentle pacing: {base_total:.2f}s.")
    visual_hold=max(0.0,(TARGET_SECONDS-base_total)/len(prepared))
    effective_speech_rate=0.95*speed_factor

    for item in prepared:
        i=item["scene_index"]
        scene=item["scene"]
        narration=scene["narration"]
        audio=item["audio"]
        image=work/f"scene_{i}.jpg"
        clip=shots_dir/f"clip_{i}.mp4"
        base_duration=item["base_duration"]
        nominal_duration=max(2.0,base_duration)+visual_hold
        duration=max(12,int(nominal_duration*30))/30.0
        padding=max(0.0,duration-base_duration)
        actual_visual_hold=max(0.0,duration-max(2.0,base_duration))
        if padding > 0.001:
            padded=audio_dir/f"voice_{i}_padded.wav"
            run_ffmpeg(["ffmpeg","-y","-i",str(audio),"-af",f"apad=pad_dur={padding:.3f}","-t",f"{duration:.6f}",str(padded)])
            padded.replace(audio)
        audio_entries.append({
            "scene_index":i,
            "path":f"audio/voice_{i}.wav",
            "duration_seconds":round(duration,6),
            "speech_duration_seconds":round(base_duration,3),
            "visual_hold_seconds":round(actual_visual_hold,3),
            "voice":f"Piper {piper_model}",
            "speech_rate":f"{effective_speech_rate:.3f}x"
        })
        if blender:
            script = Path(__file__).with_name("voxel_render.py")
            seed = int(hashlib.sha256(title.encode("utf-8")).hexdigest()[:8], 16)
            render_futures[i] = executor.submit(
                render_blender_clip, blender, script, clip, audio, duration,
                i, seed, title, scene.get("visual_context", narration),
            )
        else:
            if require_3d:
                raise RuntimeError("A static image fallback is not permitted when REQUIRE_3D is enabled.")
            make_scene(image, i, int(hashlib.sha256(title.encode("utf-8")).hexdigest()[:8], 16), title)
            run_ffmpeg(["ffmpeg","-y","-loop","1","-i",str(image),"-i",str(audio),
              "-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
              "-t",f"{duration:.6f}","-r","30","-c:v","libx264","-preset","ultrafast","-crf","28",
              "-c:a","aac","-b:a","96k","-shortest","-movflags","+faststart",str(clip)])
            clips[i] = clip

    if executor is not None:
        executor.shutdown(wait=True, cancel_futures=True)
        for scene_index, future in render_futures.items():
            clips[scene_index] = future.result()
    if any(clip is None for clip in clips):
        raise RuntimeError("One or more scene clips were not rendered.")

    (work/"audio_manifest.json").write_text(json.dumps({"voice":os.getenv("PIPER_MODEL","en_US-john-medium"),"speech_rate":f"{effective_speech_rate:.3f}x","target_seconds":TARGET_SECONDS,"word_alignment_model":os.getenv("WHISPER_MODEL","small.en"),"scenes":audio_entries},indent=2)+"\n",encoding="utf-8")
    audio_concat=work/"audio_concat.txt"
    audio_files=[audio_dir/f"voice_{i}.wav" for i in range(len(scenes))]
    audio_concat.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in audio_files),encoding="utf-8")
    narration_audio=audio_dir/"narration.wav"
    run_ffmpeg(["ffmpeg","-y","-f","concat","-safe","0","-i",str(audio_concat),"-c:a","pcm_s16le",str(narration_audio)])
    cues=generate_word_cues(narration_audio)
    concat=work/"concat.txt"
    concat.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in clips))
    raw=render_dir/"raw.mp4"
    run_ffmpeg(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy","-movflags","+faststart",str(raw)])
    srt=work/"captions.srt"
    srt.write_text("\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{txt}\n" for i,(a,b,txt) in enumerate(cues)),encoding="utf-8")
    final=render_dir/"final.mp4"; srtarg=str(srt.resolve()).replace("\\","/").replace(":","\\:")
    master_crf = "16" if profile_name == "production" else "20"
    master_preset = "slow" if profile_name == "production" else "medium"
    run_ffmpeg(["ffmpeg","-y","-i",str(raw),"-vf",f"scale=1080:1920:flags=lanczos,unsharp=5:5:0.25:3:3:0.12,subtitles='{srtarg}':force_style='FontName=DejaVu Sans,FontSize=58,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=6,Shadow=2,Alignment=2,MarginV=300'",
      "-r","30","-c:v","libx264","-preset",master_preset,"-crf",master_crf,"-c:a","copy","-movflags","+faststart",str(final)])
    duration_probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
        "-of","default=noprint_wrappers=1:nokey=1",str(final)],check=True,capture_output=True,text=True)
    master_duration=float(duration_probe.stdout.strip())
    contact=render_dir/"contact-sheet.jpg"
    scene_frame_samples=[]
    scene_cursor=0.0
    for audio_item in audio_entries:
        scene_frame_samples.append(max(0,round((scene_cursor+audio_item["duration_seconds"]/2)*30)))
        scene_cursor += audio_item["duration_seconds"]
    select_terms=[f"eq(n\\,{frame})" for frame in scene_frame_samples]
    contact_filter="select='" + "+".join(select_terms) + "',scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2,tile=4x6"
    run_ffmpeg(["ffmpeg","-y","-i",str(final),"-vf",contact_filter,"-frames:v","1",str(contact)])
    keyframe_times=(("hook",min(0.5,master_duration/4)),
                    ("middle",master_duration/2),
                    ("ending",max(0.0,master_duration-0.5)))
    keyframe_paths=[]
    for label, second in keyframe_times:
        still=render_dir/f"{label}.png"
        run_ffmpeg(["ffmpeg","-y","-ss",str(second),"-i",str(final),"-vf","scale=360:640:flags=lanczos","-frames:v","1","-q:v","2",str(still)])
        keyframe_paths.append(still)
    subprocess.run(["bash",str(Path(__file__).resolve().parent/"scripts"/"contact-sheet.sh"),str(render_dir/"keyframes.jpg"),
                    *[str(item) for item in keyframe_paths]],check=True,capture_output=True,text=True)
    return final

def buffer_graphql(query: str, variables=None):
    key=os.environ["BUFFER_API_KEY"]
    r=requests.post(BUFFER_URL,headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"},
      json={"query":query,"variables":variables or {}},timeout=45)
    r.raise_for_status(); data=r.json()
    if data.get("errors"): raise RuntimeError("Buffer API: "+json.dumps(data["errors"]))
    return data.get("data") or {}

def buffer_channel():
    data=buffer_graphql("query { account { organizations { id name } } }")
    orgs=data.get("account",{}).get("organizations",[])
    org_id=os.getenv("BUFFER_ORGANIZATION_ID","").strip()
    if org_id: org=next((x for x in orgs if x["id"]==org_id),None)
    elif len(orgs)==1: org=orgs[0]
    else: raise RuntimeError("Buffer: Set BUFFER_ORGANIZATION_ID when multiple organizations exist.")
    if not org: raise RuntimeError("Buffer organization not found.")
    channels=buffer_graphql("query GetChannels($organizationId: OrganizationId!) { channels(input: { organizationId: $organizationId }) { id name service } }",{"organizationId":org["id"]}).get("channels",[])
    tiktok=[c for c in channels if "tiktok" in str(c.get("service","")).lower()]
    wanted=os.getenv("BUFFER_TIKTOK_CHANNEL_ID","").strip()
    if wanted: ch=next((c for c in tiktok if c["id"]==wanted),None)
    elif len(tiktok)==1: ch=tiktok[0]
    else: ch=None
    if not ch: raise RuntimeError("Buffer TikTok channel missing or ambiguous. Set BUFFER_TIKTOK_CHANNEL_ID.")
    return ch["id"]

def publish(video: Path, caption: str, work: Path):
    repo=os.environ["GITHUB_REPOSITORY"]
    token=os.environ["GH_TOKEN"]
    tag="tiktok-"+datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    story_data=json.loads((work/"story.json").read_text(encoding="utf-8"))
    story_title=story_data.get("title",tag)
    env=os.environ.copy(); env["GH_TOKEN"]=token
    subprocess.run(["gh","release","create",tag,str(video),"--repo",repo,"--title",story_title,
      "--notes",f"Automatically generated original short video: {story_title}."],check=True,env=env,capture_output=True,text=True)
    media_url=f"https://github.com/{repo}/releases/download/{tag}/{video.name}"
    channel=buffer_channel()
    query="""mutation QueueVideo($input: CreatePostInput!) {
      createPost(input:$input) {
        ... on PostActionSuccess { post { id text dueAt } }
        ... on MutationError { message }
      }
    }"""
    data=buffer_graphql(query,{"input":{"text":caption,"channelId":channel,
      "schedulingType":os.getenv("BUFFER_SCHEDULING_TYPE","automatic"),"mode":"addToQueue",
      "assets":[{"video":{"url":media_url,"metadata":{"thumbnailOffset":1500}}}],"aiAssisted":False}})
    result=data.get("createPost") or {}
    if result.get("message"): raise RuntimeError("Buffer rejected post: "+result["message"])
    post=result.get("post")
    if not post or not post.get("id"): raise RuntimeError("Buffer did not confirm the post.")
    receipt = {"status":"queued","buffer_post_id":post["id"],"due_at":post.get("dueAt"),"media_url":media_url,"video_path":str(video)}
    publish_dir=work/"publish"; publish_dir.mkdir(parents=True,exist_ok=True)
    (publish_dir/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(f"QUEUED: {post['id']} dueAt={post.get('dueAt')} media={media_url}")


def validate_video(video: Path):
    subprocess.run(["bash", str(Path(__file__).resolve().parent / "scripts" / "probe-mp4.sh"),
                    str(video), "1080x1920", "30"], check=True, capture_output=True, text=True)
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,width,height,avg_frame_rate",
        "-show_entries", "format=duration,size", "-of", "json", str(video)
    ], check=True, capture_output=True, text=True)
    metadata = json.loads(probe.stdout)
    streams = metadata.get("streams", [])
    video_stream = next((x for x in streams if x.get("codec_type") == "video"), None)
    audio_stream = next((x for x in streams if x.get("codec_type") == "audio"), None)
    if not video_stream or not audio_stream:
        raise RuntimeError("Video QA failed: both video and audio streams are required.")
    rate = video_stream.get("avg_frame_rate", "0/1").split("/")
    fps = float(rate[0]) / max(1.0, float(rate[1]))
    duration = float(metadata.get("format", {}).get("duration", 0))
    size = int(metadata.get("format", {}).get("size", 0))
    story_path = video.parent.parent / "story.json"
    if not story_path.is_file():
        raise RuntimeError("Video QA failed: story.json is missing.")
    story_data = json.loads(story_path.read_text(encoding="utf-8"))
    word_count = len(story_data.get("story", "").split())
    scene_count = len(story_data.get("scenes", []))
    srt = video.parent.parent / "captions.srt"
    if not srt.is_file():
        raise RuntimeError("Video QA failed: timed captions file is missing.")
    blocks = [block for block in srt.read_text(encoding="utf-8").strip().split("\n\n") if block.strip()]
    one_word = 0
    for block in blocks:
        lines = block.splitlines()
        if len(lines) >= 3 and len(" ".join(lines[2:]).split()) == 1:
            one_word += 1
    quality_profile_path = video.parent.parent / "quality_profile.json"
    if not quality_profile_path.is_file():
        raise RuntimeError("Video QA failed: quality_profile.json is missing.")
    quality_profile = json.loads(quality_profile_path.read_text(encoding="utf-8"))
    expected_profiles = {
        "preview": {"source_resolution": "540x960", "eevee_samples": 8},
        "production": {"source_resolution": "900x1600", "eevee_samples": 48},
    }
    profile_contract = expected_profiles.get(quality_profile.get("profile"))
    if not profile_contract or any(quality_profile.get(k) != v for k, v in profile_contract.items()):
        raise RuntimeError("Video QA failed: render profile metadata does not match an approved profile.")
    checks = {
        "render_profile": quality_profile.get("profile"),
        "source_resolution": quality_profile.get("source_resolution"),
        "eevee_samples": quality_profile.get("eevee_samples"),
        "resolution": f'{video_stream.get("width")}x{video_stream.get("height")}',
        "fps": round(fps, 3),
        "duration_seconds": round(duration, 2),
        "size_bytes": size,
        "story_words": word_count,
        "scene_count": scene_count,
        "audio_present": True,
        "caption_events": len(blocks),
        "one_word_caption_events": one_word,
    }
    failures = []
    if video_stream.get("width") != 1080 or video_stream.get("height") != 1920:
        failures.append("master video must be 1080x1920")
    if abs(fps - 30.0) > 0.1:
        failures.append("master video must be 30 fps")
    if duration < 64 or duration > 70:
        failures.append("video duration must be between 64 and 70 seconds (target 67)")
    if not 105 <= word_count <= 155:
        failures.append("story must contain 105-155 spoken words")
    if scene_count != SCENE_COUNT:
        failures.append(f"storyboard must contain exactly {SCENE_COUNT} scene beats")
    if size < 300_000:
        failures.append("video file is unexpectedly small")
    if len(blocks) < 90 or one_word != len(blocks):
        failures.append("timed one-word captions are missing or malformed")
    report = {"status": "pass" if not failures else "fail", "checks": checks, "failures": failures}
    qa_dir = video.parent.parent / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    (qa_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise RuntimeError("Video QA failed: " + "; ".join(failures))
    print("VIDEO_QA_PASS:", json.dumps(checks), flush=True)



def visual_prompt_for(beat: str, index: int, context: str = ""):
    lower = (beat + " " + context).lower()
    visible = [f"{name}: {description}" for name, description in CHARACTERS.items() if name.lower() in lower]
    if "priest" in lower and not any("High Priest:" in item for item in visible):
        visible.append(f"High Priest: {CHARACTERS['High Priest']}")
    if "mirror" in lower and not any("Pharaoh:" in item for item in visible):
        visible.append(f"Pharaoh: {CHARACTERS['Pharaoh']}")
    if "guard" in lower and not any("Guard:" in item for item in visible):
        visible.append(f"Guard: {CHARACTERS['Guard']}")
    if "guardian" in lower and not any("Guardian:" in item for item in visible):
        visible.append(f"Guardian: {CHARACTERS['Guardian']}")
    if not visible:
        visible = [f"Sami: {CHARACTERS['Sami']}"]
    shot = SHOT_TYPES[index % len(SHOT_TYPES)]
    move = CAMERA_MOVES[index % len(CAMERA_MOVES)]
    prompt = (
        f"{shot}, vertical 9:16 cinematic frame. Action: {beat} "
        f"Character continuity: {'; '.join(visible)}. "
        f"Visual style: {STYLE_BIBLE} No captions, letters, logos, or watermarks."
    )
    motion = f"Camera: {move}. Subject action: {beat}"
    negative = "readable text, subtitles, logos, watermarks, modern objects, copyrighted characters, inconsistent clothing, duplicate faces, flat 2D art, static slideshow"
    return prompt, motion, negative



def recent_release_titles():
    repo=os.getenv("GITHUB_REPOSITORY")
    token=os.getenv("GH_TOKEN")
    if not repo or not token:
        return []
    try:
        response=requests.get(
            f"https://api.github.com/repos/{repo}/releases?per_page=12",
            headers={"Authorization":f"Bearer {token}","Accept":"application/vnd.github+json"},
            timeout=20,
        )
        response.raise_for_status()
        return [item.get("name") or item.get("tag_name","") for item in response.json() if item.get("name") or item.get("tag_name")]
    except Exception as exc:
        print("RECENT_RELEASE_LOOKUP_SKIPPED:", str(exc), flush=True)
        return []


def choose_fallback_story(banned_titles):
    banned = {str(title).casefold() for title in banned_titles}
    available = [story for story in EGYPT_STORIES if story["title"].casefold() not in banned]
    return random.choice(available or EGYPT_STORIES)


def expand_fallback_story(story):
    """Expand a curated 12-beat story into 24 distinct visual beats without repeating narration."""
    expanded = dict(story)
    beats = []
    for index, beat in enumerate(story["scenes"]):
        words = str(beat).split()
        part_count = 1 if index == 0 else (3 if index == 1 else 2)
        for part in range(part_count):
            start = round(part * len(words) / part_count)
            end = round((part + 1) * len(words) / part_count)
            beats.append(" ".join(words[start:end]))
    if len(beats) != SCENE_COUNT:
        raise ValueError(f"Curated fallback must expand to exactly {SCENE_COUNT} scenes; got {len(beats)}")
    expanded["scenes"] = beats
    return expanded


def publishing_enabled():
    return os.getenv("ENABLE_PUBLISH", "").strip().lower() in {"1", "true", "yes"}


def generate_story():
    model=os.getenv("OLLAMA_MODEL","")
    banned=recent_release_titles()
    if not model:
        print("OLLAMA_MODEL not set; using curated fallback story.", flush=True)
        return expand_fallback_story(choose_fallback_story(banned))
    themes=[
        "a forbidden mirror that shows a stolen future",
        "three knocks that open a city beneath the Sphinx",
        "a sacred lantern that changes the course of the Nile",
        "a stone guardian that remembers a forgotten promise",
        "a crown that makes the whole town forget one person",
        "a temple door that appears only during a sandstorm",
        "a shadow that arrives one day before its owner",
        "a buried river that carries messages from the future",
    ]
    theme=random.choice(themes)
    character_sheet=json.dumps(CHARACTERS,ensure_ascii=False)
    prompt=f"""
You are the head writer for an original US-English 3D voxel mystery short-video channel.
Create a completely ORIGINAL Egyptian desert-city mystery. Theme seed: {theme}.
Avoid repeating these recent video titles: {json.dumps(banned)}.
The first spoken sentence MUST begin exactly: "In this town, nobody is allowed to..." and state a concrete rule with stakes.
Write 105-155 spoken words for a video targeting 67 seconds, natural US English, short speakable sentences, no filler.
Use a strong hook, establish rule and protagonist, break the rule with evidence, add a midpoint reversal, reveal a dilemma, and finish with an emotional payoff.
Create exactly 24 distinct visual scene objects covering 67 seconds. Each scene is a short 2-3 second beat; scene boundaries should be evenly distributed from 0 to 67 seconds.
The full story MUST equal the narration_beat strings joined in order. The joined narration beats must be 105-155 words. Keep the first scene hook immediately understandable.
Use only these consistent characters and preserve their appearance:
{character_sheet}
The story world is the Egyptian temple, desert city, pyramids, Nile, obelisks and underground tombs.
Return valid JSON only, no Markdown fences, with keys:
title, logline, target_seconds (67), story, scenes.
Each scenes item must contain start_sec, end_sec, narration_beat. Do not include image prompts; the pipeline builds those from the character bible.
Do not use franchise characters, copied plots, fake true-crime claims, misleading hooks, modern props, readable text, logos or watermarks.
"""
    url=os.getenv("OLLAMA_URL","http://127.0.0.1:11434").rstrip("/")
    last_error="unknown model response"
    for attempt in range(2):
        try:
            request_prompt=prompt if attempt==0 else prompt+f"\nYour previous answer failed validation: {last_error}. Return a corrected complete JSON object now."
            response=requests.post(
                url+"/api/generate",
                json={"model":model,"prompt":request_prompt,"format":"json","stream":False,
                      "options":{"temperature":0.82,"top_p":0.9,"repeat_penalty":1.12,"num_ctx":8192,"num_predict":5000}},
                timeout=(15,600),
            )
            response.raise_for_status()
            raw=response.json().get("response","").strip()
            data=json.loads(raw)
            scene_items=data.get("scenes",[])
            if len(scene_items)!=SCENE_COUNT:
                raise ValueError(f"expected {SCENE_COUNT} scenes, got {len(scene_items)}")
            lines=[]
            for i,item in enumerate(scene_items):
                expected_start = round(i * TARGET_SECONDS / SCENE_COUNT, 2)
                expected_end = round((i + 1) * TARGET_SECONDS / SCENE_COUNT, 2)
                if abs(float(item.get("start_sec",-1)) - expected_start) > 0.6 or abs(float(item.get("end_sec",-1)) - expected_end) > 0.6:
                    raise ValueError(f"scene {i} must cover approximately {expected_start}-{expected_end} seconds")
                beat=str(item.get("narration_beat","")).strip()
                if not beat:
                    raise ValueError(f"scene {i} has no narration_beat")
                lines.append(beat)
            story_text=" ".join(lines)
            word_count=len(re.findall(r"\b[\w'-]+\b",story_text))
            if not 105<=word_count<=155:
                raise ValueError(f"joined narration has {word_count} words, expected 105-155")
            if not story_text.lower().startswith("in this town, nobody is allowed to"):
                raise ValueError("opening hook must begin with the required In this town rule")
            title=str(data.get("title","")).strip()
            logline=str(data.get("logline","")).strip()
            if not title or not logline:
                raise ValueError("title or logline is missing")
            if title.casefold() in {item.casefold() for item in banned}:
                raise ValueError("title repeats a recent release")
            print("OLLAMA_STORY_OK:",title,"words",word_count,"scenes",len(lines),flush=True)
            return {"title":title,"logline":logline,"scenes":lines,"story":story_text,"source":"ollama:"+model}
        except Exception as exc:
            last_error=str(exc)
            print(f"OLLAMA_STORY_ATTEMPT_{attempt+1}_FAILED:",last_error,flush=True)
    fallback=expand_fallback_story(choose_fallback_story(banned))
    print("OLLAMA_STORY_FALLBACK:",fallback["title"],flush=True)
    return {**fallback,"story":" ".join(fallback["scenes"]),"source":"curated-fallback"}



def main():
    dry_run=os.getenv("DRY_RUN","").lower() in {"1","true","yes"} or not publishing_enabled()
    selected_profile=os.getenv("VIDEO_RENDER_PROFILE","production").strip().lower()
    if not dry_run and selected_profile != "production":
        raise RuntimeError("Publishing requires VIDEO_RENDER_PROFILE=production; preview renders cannot be published.")
    if not dry_run and not os.getenv("BUFFER_API_KEY"): raise RuntimeError("GitHub Actions secret BUFFER_API_KEY is missing.")
    selected=generate_story()
    title=selected["title"]
    caption=selected["logline"] + " #EgyptianMystery #3DAnimation #StoryTime"
    scene_lines=selected["scenes"]
    if len(scene_lines) != SCENE_COUNT:
        raise RuntimeError(f"Story contract requires exactly {SCENE_COUNT} scene beats.")
    story_text=" ".join(scene_lines)
    word_count=len(story_text.split())
    if not 105 <= word_count <= 155:
        raise RuntimeError(f"Story contract requires 105-155 words; got {word_count}.")
    work=ROOT/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    work.mkdir(parents=True,exist_ok=True)
    scene_objects=[]
    storyboard_shots=[]
    for i, beat in enumerate(scene_lines):
        context=" ".join(scene_lines[max(0,i-1):min(len(scene_lines),i+2)])
        prompt, motion, negative = visual_prompt_for(beat, i, context)
        scene_start = round(i * TARGET_SECONDS / SCENE_COUNT, 3)
        scene_end = round((i + 1) * TARGET_SECONDS / SCENE_COUNT, 3)
        scene_objects.append({"start_sec":scene_start,"end_sec":scene_end,"narration":beat,"narration_beat":beat,
                              "visual_context":context,"prompt":prompt,"motion_prompt":motion,"negative_prompt":negative})
        storyboard_shots.append({"scene_index":i,"start_sec":scene_start,"end_sec":scene_end,
                                 "set":SET_NAMES[i%len(SET_NAMES)],"narration_beat":beat,
                                 "image_prompt":prompt,"motion_prompt":motion,"negative_prompt":negative,
                                 "camera_move":CAMERA_MOVES[i%len(CAMERA_MOVES)],
                                 "transition":"motivated cut with screen-direction continuity and match-on-action"})
    story={"title":title,"logline":selected["logline"],"target_seconds":TARGET_SECONDS,"word_count":word_count,
           "story":story_text,"language":"en","source":selected.get("source","curated-fallback"),"characters":CHARACTERS,"style_bible":STYLE_BIBLE,
           "scenes":scene_objects}
    (work/"story.json").write_text(json.dumps(story,indent=2)+"\n",encoding="utf-8")
    storyboard={"aspect_ratio":"9:16","target_seconds":TARGET_SECONDS,"shots":storyboard_shots}
    (work/"storyboard.json").write_text(json.dumps(storyboard,indent=2)+"\n",encoding="utf-8")
    scene_manifest={"renderer":"Blender Eevee","assets":"procedural voxel geometry","sets":SET_NAMES,
                    "shots":len(scene_objects),"characters":list(CHARACTERS.keys()),"style_bible":STYLE_BIBLE}
    (work/"scene_manifest.json").write_text(json.dumps(scene_manifest,indent=2)+"\n",encoding="utf-8")
    motion_manifest={"dominant_camera_vector":"leftward","fps_master":30,"camera_motion":CAMERA_MOVES,
                     "shot_count":len(scene_objects),"idle_wobble":False}
    (work/"motion_manifest.json").write_text(json.dumps(motion_manifest,indent=2)+"\n",encoding="utf-8")
    print(f"Creating a free {SCENE_COUNT}-shot Egyptian mystery targeting {TARGET_SECONDS}s ({word_count} words):",title)
    video=render(title,scene_objects,work)
    audio_data=json.loads((work/"audio_manifest.json").read_text(encoding="utf-8"))
    actual_cursor=0.0
    for shot, audio in zip(storyboard["shots"],audio_data["scenes"]):
        shot["actual_start_sec"]=round(actual_cursor,3)
        actual_cursor += audio["duration_seconds"]
        shot["actual_end_sec"]=round(actual_cursor,3)
    storyboard["actual_duration_seconds"]=round(actual_cursor,3)
    (work/"storyboard.json").write_text(json.dumps(storyboard,indent=2)+"\n",encoding="utf-8")
    validate_video(video)
    gate = run_agent_team(work, video)
    print("Video created:",video,video.stat().st_size,"bytes")
    if dry_run:
        print("DRY RUN OK: video rendered locally; Buffer was not contacted. Agent review reports were saved.")
        return
    if not gate.get("release_allowed"):
        raise RuntimeError("Agent-team release gate blocked publishing. Inspect agent_reviews/release_gate.json.")
    publish(video,caption,work)

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("ERROR:",e,flush=True)
        raise
