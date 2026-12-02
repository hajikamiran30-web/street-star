from __future__ import annotations
import hashlib, json, os, random, shutil, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path("output")
BUFFER_URL = "https://api.buffer.com"

# Original, reusable story frameworks. No paid text/image/voice API is called.
STORIES = [
("The Town That Forgot Tuesday", "Nobody in Bellweather remembers what happened on Tuesdays. Until one Tuesday, the town clock began counting backwards.",
 ["In Bellweather, every calendar skips Tuesday. Ask anyone why, and they look frightened.",
  "At 2:17 on Monday night, every clock in town suddenly jumped forward by twenty-four hours.",
  "Mara found a fresh entry in her diary, written in her own handwriting: 'Tomorrow, do not open the cellar.'",
  "The next morning, the mayor announced that Tuesday had never existed. Behind him, the town clock struck thirteen.",
  "Mara heard three knocks from beneath her kitchen floor. Then a voice whispered the date she had been trying to remember.",
  "It was Tuesday. And something below the town had finally learned her name."]),
("The Street With One Extra House", "A new house appears on Maple Street every winter. This year, someone is waiting inside.",
 ["Every winter, Maple Street gains one extra house. By spring, it disappears without a trace.",
  "This year, Noah noticed the new house had his family name carved above the door.",
  "Inside, the furniture was covered in dust, except for one warm cup of tea on the table.",
  "A photograph showed Noah standing in the garden. The picture was dated tomorrow.",
  "Upstairs, someone was humming the lullaby his mother used to sing. His mother had been gone for ten years.",
  "When he reached the bedroom, the door opened by itself. The person inside looked exactly like him."]),
("The Last Train to Hollow Creek", "The last train arrives at a station that was removed from every map decades ago.",
 ["At 11:59, the last train passes through Hollow Creek. It never appears on the timetable.",
  "Lena boarded by mistake after the station lights flickered and every exit locked.",
  "The passengers sat perfectly still, holding old paper tickets with tomorrow's date.",
  "The conductor checked her ticket and went pale. 'You are not supposed to be on this train yet.'",
  "Through the window, Lena saw her own town, but every building was dark and abandoned.",
  "The train slowed beside a platform sign that read: 'Hollow Creek — Final Stop for the Living.'"]),
("The Bell Beneath the Lake", "A bell rings under the frozen lake, and each ring makes one missing person return.",
 ["In winter, a bell rings beneath the ice at Lake Orin. The town has learned never to count the chimes.",
  "When the first bell rang, a fisherman who vanished twenty years ago walked home.",
  "The second chime brought back a little girl whose portrait hung in the school hallway.",
  "By the third ring, the mayor ordered everyone indoors and locked the roads.",
  "Eli went to the lake because his sister had disappeared last winter. He heard the bell calling her nickname.",
  "The ice cracked. A hand reached up — wearing Eli's watch, though he was still wearing it too."]),
("The Lights on Briar Hill", "Every night, six lights appear on the hill. Tonight there are seven.",
 ["The people of Briar Hill count six lights every night. Nobody knows who turns them on.",
  "One evening, a seventh light appeared beside the old water tower.",
  "The town's oldest resident saw it and immediately boarded up every window in her house.",
  "At midnight, all seven lights began moving downhill, one street at a time.",
  "A note slipped beneath every door: 'Do not answer when your own light reaches you.'",
  "At 3:06, a light stopped outside Jamie's bedroom. Then someone knocked from inside the closet."]),
("The Room Behind the Library", "A library wall opens only when the building is empty. The book inside is still being written.",
 ["The old library has one rule: never stay after the final bell.",
  "When Iris missed the closing announcement, she heard pages turning behind the history shelves.",
  "A narrow door had appeared in the wall. Beyond it sat a desk and a book with her name on the cover.",
  "The first pages described her walk to the library that evening, including the thought she had not told anyone.",
  "The final page was blank except for a sentence appearing letter by letter: 'Do not turn around.'",
  "Iris heard the librarian whisper from behind her: 'You found the room. Now the room has found you.'"]),
("The Town Where Shadows Arrive First", "In one quiet town, shadows move a few seconds before the people casting them.",
 ["In Ashford, shadows move before the people do. Locals pretend not to notice.",
  "One morning, Ben's shadow waved at him before he lifted his hand.",
  "At lunch, every shadow in the diner stood up and walked toward the door.",
  "The town went dark at noon, but the shadows remained, pointing toward the abandoned church.",
  "Ben's shadow stayed behind when he ran. It wrote a message on the pavement: 'You are late.'",
  "Inside the church, Ben found hundreds of shadows waiting — including one shaped exactly like his future self."]),
("The Post Office at Midnight", "Letters arrive from people who have not been born yet. One is addressed to the town itself.",
 ["At midnight, the post office in Greyford receives letters with no stamps and no return address.",
  "The night clerk found one addressed to a child who would not be born for another decade.",
  "Inside was a drawing of the town square, with every building crossed out except the post office.",
  "A second letter arrived, addressed simply to 'Everyone who is still here.'",
  "It contained one sentence: 'When the siren sounds, do not look at the sky.'",
  "The siren began. Every person outside looked up — except the clerk, who saw something looking down through the mail slot."])
]


# The 3D channel's story bank is deliberately matched to the Egyptian voxel world.
EGYPT_STORIES = [
    ("The Pharaoh's Missing Shadow",
     "A young temple guard discovers that the Pharaoh's shadow has escaped its tomb — and is searching for a new king.",
     [
      "At sunset, every statue in the desert temple cast a shadow. Every statue except the Pharaoh.",
      "Sami, the youngest guard, saw a dark figure slip between the golden columns. It moved without a body.",
      "The figure led him beneath the pyramid, where a sealed stone door opened at the sound of his name.",
      "Inside, the Pharaoh's statue turned its head. A crown floated above an empty throne, glowing like a second sun.",
      "The shadow reached for Sami. Then he understood: it was not hunting him. It was trying to warn him.",
      "The crown belonged to no living king. When Sami touched it, the Pharaoh's eyes opened — and his shadow smiled."
     ]),
    ("The Door Beneath the Sphinx",
     "A hidden door beneath the Sphinx opens once every thousand years, and this time it knows Sami's name.",
     [
      "For a thousand years, no one could move the smallest stone beneath the Sphinx.",
      "Then Sami heard a heartbeat coming from inside the statue — slow, deep, and impossibly close.",
      "A golden crack appeared between the paws. Behind it, stairs descended into a chamber filled with blue fire.",
      "On the wall, Sami found six carvings. Each showed the same city, but one building disappeared in every picture.",
      "The final carving showed Sami standing before the Sphinx. Behind him, the desert sky was completely black.",
      "The stone door slammed shut. A voice from the darkness whispered: 'You opened it from the wrong side.'"
     ]),
    ("The Last Lantern of the Nile",
     "When the sacred lantern goes dark, the river begins flowing backwards and an ancient army wakes beneath the sand.",
     [
      "Every night, one lantern burns beside the Nile. The old priests say it keeps the desert asleep.",
      "On the night Sami was chosen as its keeper, the flame turned blue and the river stopped moving.",
      "Across the water, buried statues began rising from the sand, one by one, facing the temple.",
      "Sami carried the lantern through the market as every doorway locked and every bell rang by itself.",
      "At the river gate, a stone warrior reached for the flame. Sami saw his own face carved into its shield.",
      "He raised the lantern. The army bowed — not to the light, but to the name written inside its glass: Sami."
     ])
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

def render(title: str, scenes: list[str], work: Path) -> Path:
    clips=[]; cues=[]; cursor=0.0; audio_entries=[]
    audio_dir=work/"audio"; audio_dir.mkdir(parents=True,exist_ok=True)
    shots_dir=work/"shots"; shots_dir.mkdir(parents=True,exist_ok=True)
    render_dir=work/"render"; render_dir.mkdir(parents=True,exist_ok=True)
    blender = shutil.which("blender")
    require_3d = os.getenv("REQUIRE_3D", "").lower() in {"1", "true", "yes"}
    if require_3d and not blender:
        raise RuntimeError("REQUIRE_3D is enabled but Blender is not installed.")
    mode = "BLENDER_VOXEL_3D" if blender else "STATIC_FALLBACK"
    print("RENDER_MODE:", mode, flush=True)
    for i, narration in enumerate(scenes):
        image=work/f"scene_{i}.jpg"; audio=audio_dir/f"voice_{i}.wav"; clip=shots_dir/f"clip_{i}.mp4"
        subprocess.run(["espeak-ng","-v","en-us+f3","-s","128","-p","42","-a","175","-w",str(audio),narration],check=True)
        probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)],check=True,capture_output=True,text=True)
        duration=max(2.0,float(probe.stdout.strip()))
        audio_entries.append({"scene_index":i,"path":f"audio/voice_{i}.wav","duration_seconds":round(duration,3),"voice":"espeak-ng en-us+f3 rate 128"})
        if blender:
            script=Path(__file__).with_name("voxel_render.py")
            cmd=[blender,"-b","--python-exit-code","1","--python",str(script),"--","--output",str(clip),
                 "--duration",f"{duration:.3f}","--scene-index",str(i),
                 "--seed",str(int(hashlib.sha256(title.encode("utf-8")).hexdigest()[:8], 16)),"--title",title]
            try:
                result=subprocess.run(cmd,check=True,capture_output=True,text=True)
            except subprocess.CalledProcessError as exc:
                print("BLENDER_STDOUT:", (exc.stdout or "")[-4000:], flush=True)
                print("BLENDER_STDERR:", (exc.stderr or "")[-8000:], flush=True)
                raise
            if result.stdout:
                print(result.stdout[-1200:],flush=True)
            if not clip.exists() or clip.stat().st_size == 0:
                raise RuntimeError(f"Blender did not produce scene clip {i}.")
            with_audio=shots_dir/f"clip_{i}_audio.mp4"
            run_ffmpeg(["ffmpeg","-y","-i",str(clip),"-i",str(audio),"-map","0:v:0","-map","1:a:0",
                "-t",f"{duration:.3f}","-c:v","copy","-c:a","aac","-b:a","128k",
                "-shortest","-movflags","+faststart",str(with_audio)])
            clip=with_audio
        else:
            if require_3d:
                raise RuntimeError("A static image fallback is not permitted when REQUIRE_3D is enabled.")
            make_scene(image, i, int(hashlib.sha256(title.encode("utf-8")).hexdigest()[:8], 16), title)
            run_ffmpeg(["ffmpeg","-y","-loop","1","-i",str(image),"-i",str(audio),
              "-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
              "-t",f"{duration:.3f}","-r","25","-c:v","libx264","-preset","ultrafast","-crf","28",
              "-c:a","aac","-b:a","96k","-shortest","-movflags","+faststart",str(clip)])
        clips.append(clip)
        # Karaoke-style one-word captions use the measured narration duration.
        words = narration.split()
        weights = [max(2, len(word.strip(".,!?;:\"")) + 1) for word in words]
        total_weight = max(1, sum(weights))
        word_cursor = cursor
        for word, weight in zip(words, weights):
            word_duration = duration * weight / total_weight
            cues.append((word_cursor, word_cursor + word_duration, word))
            word_cursor += word_duration
        cursor += duration
    (work/"audio_manifest.json").write_text(json.dumps({"voice":"espeak-ng en-us+f3","rate":128,"scenes":audio_entries},indent=2)+"\n",encoding="utf-8")
    concat=work/"concat.txt"
    concat.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in clips))
    raw=render_dir/"raw.mp4"
    run_ffmpeg(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy","-movflags","+faststart",str(raw)])
    srt=work/"captions.srt"
    srt.write_text("\n".join(f"{i+1}\n{stamp(a)} --> {stamp(b)}\n{txt}\n" for i,(a,b,txt) in enumerate(cues)),encoding="utf-8")
    final=render_dir/"final.mp4"; srtarg=str(srt.resolve()).replace("\\","/").replace(":","\\:")
    run_ffmpeg(["ffmpeg","-y","-i",str(raw),"-vf",f"scale=1080:1920:flags=lanczos,subtitles='{srtarg}':force_style='FontName=DejaVu Sans,FontSize=50,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=5,Shadow=2,Alignment=2,MarginV=190'",
      "-r","24","-c:v","libx264","-preset","veryfast","-crf","20","-c:a","copy","-movflags","+faststart",str(final)])
    contact=render_dir/"contact-sheet.jpg"
    run_ffmpeg(["ffmpeg","-y","-i",str(final),"-vf","fps=1/5,scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2,tile=3x2","-frames:v","1",str(contact)])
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
    env=os.environ.copy(); env["GH_TOKEN"]=token
    subprocess.run(["gh","release","create",tag,str(video),"--repo",repo,"--title",tag,
      "--notes","Automatically generated original short video."],check=True,env=env,capture_output=True,text=True)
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
    srt = video.parent.parent / "captions.srt"
    if not srt.is_file():
        raise RuntimeError("Video QA failed: timed captions file is missing.")
    blocks = [block for block in srt.read_text(encoding="utf-8").strip().split("\n\n") if block.strip()]
    one_word = 0
    for block in blocks:
        lines = block.splitlines()
        if len(lines) >= 3 and len(" ".join(lines[2:]).split()) == 1:
            one_word += 1
    checks = {
        "resolution": f'{video_stream.get("width")}x{video_stream.get("height")}',
        "fps": round(fps, 3),
        "duration_seconds": round(duration, 2),
        "size_bytes": size,
        "audio_present": True,
        "caption_events": len(blocks),
        "one_word_caption_events": one_word,
    }
    failures = []
    if video_stream.get("width") != 1080 or video_stream.get("height") != 1920:
        failures.append("master video must be 1080x1920")
    if abs(fps - 24.0) > 0.1:
        failures.append("master video must be 24 fps")
    if duration < 15 or duration > 180:
        failures.append("duration must be between 15 and 180 seconds")
    if size < 300_000:
        failures.append("video file is unexpectedly small")
    if len(blocks) < 20 or one_word != len(blocks):
        failures.append("timed one-word captions are missing or malformed")
    report = {"status": "pass" if not failures else "fail", "checks": checks, "failures": failures}
    qa_dir = video.parent.parent / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    (qa_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise RuntimeError("Video QA failed: " + "; ".join(failures))
    print("VIDEO_QA_PASS:", json.dumps(checks), flush=True)


def main():
    dry_run=os.getenv("DRY_RUN","").lower() in {"1","true","yes"}
    if not dry_run and not os.getenv("BUFFER_API_KEY"): raise RuntimeError("GitHub Actions secret BUFFER_API_KEY is missing.")
    title,caption,scenes=random.choice(EGYPT_STORIES)
    work=ROOT/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    work.mkdir(parents=True,exist_ok=True)
    scene_names=["desert-reveal","torch-corridor","treasure-chamber","guardian-hall","pharaoh-throne","portal-reveal"]
    story={"title":title,"hook":caption,"language":"en","world":"Egyptian voxel mystery","scenes":scenes}
    (work/"story.json").write_text(json.dumps(story,indent=2)+"\n",encoding="utf-8")
    storyboard={"aspect_ratio":"9:16","shots":[{"scene_index":i,"set":scene_names[i%6],"narration":line,"camera_preset":i%6,"transition":"hard cut with consistent leftward camera current"} for i,line in enumerate(scenes)]}
    (work/"storyboard.json").write_text(json.dumps(storyboard,indent=2)+"\n",encoding="utf-8")
    scene_manifest={"renderer":"Blender Eevee","assets":"procedural voxel geometry","sets":scene_names,"shots":len(scenes)}
    (work/"scene_manifest.json").write_text(json.dumps(scene_manifest,indent=2)+"\n",encoding="utf-8")
    motion_manifest={"dominant_camera_vector":"leftward","fps_master":24,"camera_motion":"three-keyframe dolly/pan per shot","idle_wobble":False}
    (work/"motion_manifest.json").write_text(json.dumps(motion_manifest,indent=2)+"\n",encoding="utf-8")
    print("Creating a free, locally rendered story:",title)
    video=render(title,scenes,work)
    validate_video(video)
    print("Video created:",video,video.stat().st_size,"bytes")
    if dry_run:
        print("DRY RUN OK: video rendered locally; Buffer was not contacted.")
        return
    publish(video,caption,work)

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("ERROR:",e,flush=True)
        raise
