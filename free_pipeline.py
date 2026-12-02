from __future__ import annotations
import hashlib, json, os, random, re, shutil, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
import requests
from agent_team import run_agent_team
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path("output")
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
  {
    "title": "The Pharaoh's Mirror",
    "logline": "A forbidden mirror shows tomorrow's betrayal — and the only way to save Layla may erase Sami's future.",
    "scenes": [
      "In this town, nobody is allowed to look into the Pharaoh's mirror after sunset.",
      "The last person who did disappeared, and every memory of him vanished before sunrise.",
      "Sami guarded the temple gate, but his little sister Layla never followed rules.",
      "One evening, she found a bronze handprint glowing beneath the mirror's dusty frame.",
      "At midnight, the mirror showed the palace courtyard exactly as it looked tomorrow.",
      "Layla leaned closer, and a second Sami appeared behind her, older and terrified.",
      "He mouthed three words: Do not trust me, then vanished in blue fire.",
      "Sami pulled her away, but the mirror swallowed their reflections instead of their bodies.",
      "By morning, Layla remembered everything, while the entire town forgot Sami existed.",
      "Only the Pharaoh's blind stone guardian still bowed when Sami walked past.",
      "It led him beneath the pyramid, through a corridor filled with frozen shadows.",
      "Each shadow belonged to someone erased from the town's memory beneath the city.",
      "At the end, Sami found Layla standing beside a golden throne, perfectly still.",
      "The Pharaoh stepped from the mirror, wearing Sami's face and Layla's voice.",
      "He explained the mirror did not steal people; it stole their possible futures.",
      "Tomorrow's Sami had escaped, but every stolen future kept the Pharaoh alive.",
      "Sami could shatter the mirror, but then Layla's future would disappear forever.",
      "Layla touched his scarab necklace and whispered their mother's forgotten lullaby.",
      "The mirror cracked, showing a thousand versions of Sami choosing to leave her.",
      "He finally understood: the Pharaoh was made from every promise broken.",
      "Sami offered his own future, not Layla's, and stepped into the glass.",
      "The mirror burst into sunlight, and the forgotten shadows returned to their owners.",
      "Layla woke beside the temple gate, remembering her brother and hearing his laughter.",
      "At sunset, the mirror reflected only empty sand — until Sami blinked."
    ]
  },
  {
    "title": "The Door Beneath the Sphinx",
    "logline": "Three knocks open a hidden city beneath the Nile, where Sami discovers the truth about his missing father.",
    "scenes": [
      "In this town, nobody is allowed to knock on the Sphinx after dark.",
      "Three knocks wake something beneath the sand, and the river runs backward.",
      "Sami heard the first knock coming from inside his father's empty workshop.",
      "His sister Layla found a stone key warm enough to melt ice.",
      "At midnight, the Sphinx opened one eye and whispered Sami's childhood nickname.",
      "The statue's paw lifted, revealing narrow stairs descending beneath the river.",
      "Every step showed a carving of the town, with one house missing.",
      "Sami recognized his own home, then watched its carved windows turn black from the inside.",
      "Layla begged him to turn back, but the river had stopped flowing without warning.",
      "Below the riverbed, they found an underground city lit by blue lanterns.",
      "Its people wore their faces, but none of them cast shadows.",
      "An old guard called Sami the keeper who had abandoned them a thousand years ago.",
      "He showed Sami a crown sealed inside a glass sarcophagus, pulsing like a heartbeat.",
      "The crown belonged to the first child who ever asked the Sphinx a question.",
      "Sami remembered his father saying the Sphinx only answered honest questions.",
      "He asked why the town had forgotten the people below.",
      "The guard said the surface was built to hide one terrible answer.",
      "Layla touched the glass, and the sarcophagus showed their father alive inside.",
      "The Sphinx had not trapped the city; it had been holding back the desert.",
      "If Sami freed his father, the river would flood every street above.",
      "Layla found a second key hidden in the crown's hollow center.",
      "Together they opened the gate, releasing the river into its ancient channel.",
      "Their father returned, but the Sphinx closed its eye forever, sealing the underground city.",
      "That night, three knocks came from beneath Sami's bed, and the floor answered."
    ]
  },
  {
    "title": "The Last Lantern of the Nile",
    "logline": "When a sacred flame reveals a city beneath the river, Sami must choose between his town and his missing mother.",
    "scenes": [
      "In this town, nobody is allowed to let the sacred lantern go dark.",
      "If its flame dies, the Nile forgets its path and the desert wakes.",
      "Sami was chosen as keeper, though he had never lit a single candle.",
      "His sister Layla laughed, until the lantern whispered her name in their mother's voice.",
      "A blue flame appeared, and every shadow in the market faced east.",
      "Across the river, buried statues began rising from the sand.",
      "Their stone eyes followed the lantern, not the people carrying it.",
      "The high priest ordered Sami to lock the flame inside the temple.",
      "But the lantern showed him a second river flowing beneath the first.",
      "In its water, he saw a city where the dead were still awake beneath blue stars.",
      "One figure looked exactly like their mother, who had vanished years before.",
      "Layla reached for the image, and the water turned to glass.",
      "Their mother tapped twice, then pointed toward the western obelisk beyond the market.",
      "Beneath it, Sami found an ancient map carved into black stone at the edge.",
      "The map showed the lantern was not protecting the town from the desert.",
      "It was keeping the river's true guardian asleep beneath the temple.",
      "The priest confessed he had stolen the flame to keep the guardian dreaming.",
      "Without the flame, the guardian would wake and reclaim the river.",
      "Sami had to choose: save the town or bring his mother home.",
      "Layla placed her hand beside his, and the lantern burned white.",
      "The guardian rose, but bowed when it saw the scarab on Sami's chest.",
      "Their mother stepped from the water, carrying the missing half of the scarab.",
      "The river changed course, circling the town instead of swallowing it, for the first time.",
      "And every night since, the lantern burns brighter when someone remembers her."
    ]
  }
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
    if len(cues)<250:
        raise RuntimeError(f"Whisper produced only {len(cues)} word timestamps; expected at least 250.")
    return cues


def render(title: str, scenes: list[dict], work: Path) -> Path:
    clips=[]; audio_entries=[]
    audio_dir=work/"audio"; audio_dir.mkdir(parents=True,exist_ok=True)
    shots_dir=work/"shots"; shots_dir.mkdir(parents=True,exist_ok=True)
    render_dir=work/"render"; render_dir.mkdir(parents=True,exist_ok=True)
    blender = shutil.which("blender")
    require_3d = os.getenv("REQUIRE_3D", "").lower() in {"1", "true", "yes"}
    if require_3d and not blender:
        raise RuntimeError("REQUIRE_3D is enabled but Blender is not installed.")
    mode = "BLENDER_VOXEL_3D" if blender else "STATIC_FALLBACK"
    print("RENDER_MODE:", mode, flush=True)
    for i, scene in enumerate(scenes):
        narration = scene["narration"]
        image=work/f"scene_{i}.jpg"; audio=audio_dir/f"voice_{i}.wav"; clip=shots_dir/f"clip_{i}.mp4"
        raw_audio=audio_dir/f"voice_{i}_raw.wav"
        piper_model=os.getenv("PIPER_MODEL","en_US-john-medium")
        piper_data=os.getenv("PIPER_DATA_DIR",str(ROOT/".piper"))
        subprocess.run(["python","-m","piper","-m",piper_model,"--data-dir",piper_data,
                        "--sentence-silence","0.12","-f",str(raw_audio),"--",narration],check=True)
        run_ffmpeg(["ffmpeg","-y","-i",str(raw_audio),"-af","atempo=0.95,apad=pad_dur=0.10",str(audio)])
        raw_audio.unlink(missing_ok=True)
        probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)],check=True,capture_output=True,text=True)
        duration=max(2.0,float(probe.stdout.strip()))
        audio_entries.append({"scene_index":i,"path":f"audio/voice_{i}.wav","duration_seconds":round(duration,3),"voice":f"Piper {piper_model}","speech_rate":"0.95x"})
        if blender:
            script=Path(__file__).with_name("voxel_render.py")
            cmd=[blender,"-b","--python-exit-code","1","--python",str(script),"--","--output",str(clip),
                 "--duration",f"{duration:.3f}","--scene-index",str(i),
                 "--seed",str(int(hashlib.sha256(title.encode("utf-8")).hexdigest()[:8], 16)),"--title",title,"--narration",scene.get("visual_context",narration)]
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
              "-t",f"{duration:.3f}","-r","24","-c:v","libx264","-preset","ultrafast","-crf","28",
              "-c:a","aac","-b:a","96k","-shortest","-movflags","+faststart",str(clip)])
        clips.append(clip)

    (work/"audio_manifest.json").write_text(json.dumps({"voice":os.getenv("PIPER_MODEL","en_US-john-medium"),"speech_rate":"0.95x","word_alignment_model":os.getenv("WHISPER_MODEL","small.en"),"scenes":audio_entries},indent=2)+"\n",encoding="utf-8")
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
    run_ffmpeg(["ffmpeg","-y","-i",str(raw),"-vf",f"scale=1080:1920:flags=lanczos,subtitles='{srtarg}':force_style='FontName=DejaVu Sans,FontSize=50,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=5,Shadow=2,Alignment=2,MarginV=130'",
      "-r","24","-c:v","libx264","-preset","veryfast","-crf","20","-c:a","copy","-movflags","+faststart",str(final)])
    contact=render_dir/"contact-sheet.jpg"
    run_ffmpeg(["ffmpeg","-y","-i",str(final),"-vf","fps=1/20,scale=270:480:force_original_aspect_ratio=decrease,pad=270:480:(ow-iw)/2:(oh-ih)/2,tile=3x2","-frames:v","1",str(contact)])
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
    checks = {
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
    if abs(fps - 24.0) > 0.1:
        failures.append("master video must be 24 fps")
    if duration < 100 or duration > 180:
        failures.append("reference-style story duration must be between 100 and 180 seconds")
    if not 300 <= word_count <= 350:
        failures.append("story must contain 300-350 spoken words")
    if scene_count != 24:
        failures.append("storyboard must contain exactly 24 scene beats")
    if size < 300_000:
        failures.append("video file is unexpectedly small")
    if len(blocks) < 250 or one_word != len(blocks):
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


def generate_story():
    model=os.getenv("OLLAMA_MODEL","")
    if not model:
        print("OLLAMA_MODEL not set; using curated fallback story.", flush=True)
        return random.choice(EGYPT_STORIES)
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
    banned=recent_release_titles()
    character_sheet=json.dumps(CHARACTERS,ensure_ascii=False)
    prompt=f"""
You are the head writer for an original US-English 3D voxel mystery short-video channel.
Create a completely ORIGINAL Egyptian desert-city mystery. Theme seed: {theme}.
Avoid repeating these recent video titles: {json.dumps(banned)}.
The first spoken sentence MUST begin exactly: "In this town, nobody is allowed to..." and state a concrete rule with stakes.
Write 300-350 spoken words, natural US English, short speakable sentences, no filler.
Use a strong hook, establish rule and protagonist, break the rule with evidence, add a midpoint reversal, reveal a dilemma, and finish with an emotional payoff.
Create exactly 24 scene objects, each a contiguous five-second target beat: scene 0 is 0-5, scene 1 is 5-10, continuing through scene 23 at 115-120.
The full story MUST equal the narration_beat strings joined in order. The joined narration beats must be 300-350 words.
Use only these consistent characters and preserve their appearance:
{character_sheet}
The story world is the Egyptian temple, desert city, pyramids, Nile, obelisks and underground tombs.
Return valid JSON only, no Markdown fences, with keys:
title, logline, target_seconds (120), story, scenes.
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
            if len(scene_items)!=24:
                raise ValueError(f"expected 24 scenes, got {len(scene_items)}")
            lines=[]
            for i,item in enumerate(scene_items):
                if int(item.get("start_sec",-1))!=i*5 or int(item.get("end_sec",-1))!=(i+1)*5:
                    raise ValueError(f"scene {i} must cover {i*5}-{(i+1)*5} seconds")
                beat=str(item.get("narration_beat","")).strip()
                if not beat:
                    raise ValueError(f"scene {i} has no narration_beat")
                lines.append(beat)
            story_text=" ".join(lines)
            word_count=len(re.findall(r"\b[\w'-]+\b",story_text))
            if not 300<=word_count<=350:
                raise ValueError(f"joined narration has {word_count} words, expected 300-350")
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
    fallback=random.choice(EGYPT_STORIES)
    print("OLLAMA_STORY_FALLBACK:",fallback["title"],flush=True)
    return {**fallback,"story":" ".join(fallback["scenes"]),"source":"curated-fallback"}



def main():
    dry_run=os.getenv("DRY_RUN","").lower() in {"1","true","yes"}
    if not dry_run and not os.getenv("BUFFER_API_KEY"): raise RuntimeError("GitHub Actions secret BUFFER_API_KEY is missing.")
    selected=generate_story()
    title=selected["title"]
    caption=selected["logline"] + " #EgyptianMystery #3DAnimation #StoryTime"
    scene_lines=selected["scenes"]
    if len(scene_lines) != 24:
        raise RuntimeError("Story contract requires exactly 24 five-second scene beats.")
    story_text=" ".join(scene_lines)
    word_count=len(story_text.split())
    if not 300 <= word_count <= 350:
        raise RuntimeError(f"Story contract requires 300-350 words; got {word_count}.")
    work=ROOT/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    work.mkdir(parents=True,exist_ok=True)
    scene_objects=[]
    storyboard_shots=[]
    for i, beat in enumerate(scene_lines):
        context=" ".join(scene_lines[max(0,i-1):min(len(scene_lines),i+2)])
        prompt, motion, negative = visual_prompt_for(beat, i, context)
        scene_objects.append({"start_sec":i*5,"end_sec":(i+1)*5,"narration":beat,"narration_beat":beat,
                              "visual_context":context,"prompt":prompt,"motion_prompt":motion,"negative_prompt":negative})
        storyboard_shots.append({"scene_index":i,"start_sec":i*5,"end_sec":(i+1)*5,
                                 "set":SET_NAMES[i%len(SET_NAMES)],"narration_beat":beat,
                                 "image_prompt":prompt,"motion_prompt":motion,"negative_prompt":negative,
                                 "camera_move":CAMERA_MOVES[i%len(CAMERA_MOVES)],
                                 "transition":"hard cut, continuing leftward camera current"})
    story={"title":title,"logline":selected["logline"],"target_seconds":120,"word_count":word_count,
           "story":story_text,"language":"en","source":selected.get("source","curated-fallback"),"characters":CHARACTERS,"style_bible":STYLE_BIBLE,
           "scenes":scene_objects}
    (work/"story.json").write_text(json.dumps(story,indent=2)+"\n",encoding="utf-8")
    storyboard={"aspect_ratio":"9:16","target_seconds":120,"shots":storyboard_shots}
    (work/"storyboard.json").write_text(json.dumps(storyboard,indent=2)+"\n",encoding="utf-8")
    scene_manifest={"renderer":"Blender Eevee","assets":"procedural voxel geometry","sets":SET_NAMES,
                    "shots":len(scene_objects),"characters":list(CHARACTERS.keys()),"style_bible":STYLE_BIBLE}
    (work/"scene_manifest.json").write_text(json.dumps(scene_manifest,indent=2)+"\n",encoding="utf-8")
    motion_manifest={"dominant_camera_vector":"leftward","fps_master":24,"camera_motion":CAMERA_MOVES,
                     "shot_count":len(scene_objects),"idle_wobble":False}
    (work/"motion_manifest.json").write_text(json.dumps(motion_manifest,indent=2)+"\n",encoding="utf-8")
    print(f"Creating a free 24-shot Egyptian mystery ({word_count} words):",title)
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
