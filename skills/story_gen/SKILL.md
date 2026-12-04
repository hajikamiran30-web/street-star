---
name: story_gen
description: Write original 105-155 word mysteries with 24 visual scene beats for a 67-second video.
---

# Story generation — Street Star

Write an original US-English voxel-world mystery for a 67-second target. Narration must contain 105–155 spoken words. Use short, natural, speakable sentences; never pad with filler. Do not copy franchise characters, plots, logos, or another creator's exact shots.

## Story rhythm
- Open immediately with “In this town, nobody is allowed to…” and state a concrete rule and stakes.
- Establish the protagonist and consequence quickly.
- Escalate through specific visual clues and action/reaction beats.
- Include a midpoint reversal that changes what the viewer believes.
- End with a clear dilemma, emotional payoff, or earned cliffhanger.
- Give the viewer a meaningful visual change, clue, or reaction every 2–4 seconds.

## Scene plan
Create exactly 24 distinct visual scenes covering approximately 67 seconds. Each scene is a short 2–3 second beat; use decimal start/end times distributed continuously from 0 to 67. Do not repeat narration to inflate scene count. Keep the full story equal to the ordered narration beats joined with spaces. Scene 1 must contain the complete hook sentence where possible; use a clear visual action in every scene.

Keep character appearance, clothing, scale, props, geography, and screen direction consistent. Every scene prompt must describe one clear vertical 9:16 cinematic composition with a readable silhouette, motivated camera framing, one primary action, and a negative prompt. Use the original polished voxel/block-world 3D identity established by the reference videos: expressive block characters, clean geometry, cinematic lighting, saturated but controlled colors, and yellow word-timed captions added in post. Never mix the separate illustrated rural reference style into the voxel channel.

## JSON contract
Return valid JSON only, without Markdown fences, with keys:
- title, logline, target_seconds (67), story (complete narration), characters, style_bible
- scenes: exactly 24 objects with start_sec, end_sec, narration_beat, and prompt

Validate 105–155 spoken words, 24 scenes, continuous scene timing, original story, and consistent character identity.