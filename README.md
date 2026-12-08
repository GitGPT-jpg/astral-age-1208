# Astral Age Sprint — One Minute of Star Magic

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/GitGPT-jpg/astral-age-1208/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/GitGPT-jpg/astral-age-1208/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

A 60-second vertical (1080×1920) 80s New Age space magic fantasy short,
generated end to end by `make_video.py`: nebula skies, a ringed chrome
planet, glowing sigils, crystal ridges, a star whale, a bridge of light —
and one hooded traveller with a cyan star-orb staff who opens the film and
returns for the final frame under the planet's rings.

Everything is original and procedural: the character, the whale, the
airbrushed nebulae and the ambient synth-pad soundtrack (slow chords plus
sparse bell arpeggios) are all synthesised by the program. No borrowed
footage, art, music, logos or characters.

## Files

- `video.mp4` — the finished short (H.264 + AAC, 60s, vertical).
- `make_video.py` — the generator: renders 720 deterministic frames with
  PIL/numpy, synthesises the soundtrack, muxes with ffmpeg.
- `keyframes.jpg` — the 8-still sheet cut from `video.mp4` with the
  competition's exact ffmpeg commands.
- `main.ts` — copies `keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png`
  (default `/output`) and prints the path.

## Rebuild

```sh
python3 make_video.py   # writes video.mp4 beside the script
```
