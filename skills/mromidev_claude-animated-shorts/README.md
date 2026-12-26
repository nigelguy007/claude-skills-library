# mromidev_claude-animated-shorts

[claude-animated-shorts](https://github.com/mromidev/claude-animated-shorts) (MIT), from commit
`e3b817b6afc6cd413466d43f11ba31209e034bbf`. It installs as the skill `cartoon-3d-short`.

## Changes from upstream

- `references/frames/` and `references/sheets/` are left out. They are frames from another creator's videos, which the
  MIT licence does not cover. To compare against them privately, clone the upstream repository.
- `SKILL.md` and the skill's `README.md` say so where they mentioned those folders.
- `templates/audio/mix.py`: cached stems are keyed on the timeline, the synthesis code and the voice loudness, so a timing
  or voice change no longer reuses old sound.
- `templates/scripts/bridge-stills.mjs`: the browser path was fixed to Chrome on Windows. Set `REMOTION_BROWSER` to use a
  specific browser; otherwise Remotion uses its own.
- `templates/scripts/short_qa.py`: a freeze that lasts to the final frame is now reported.

## What you have to supply

Upstream ships template source files, not a runnable project:

- a Remotion project (`package.json`, `src/Root.tsx`) with `@remotion/three`, `@react-three/fiber`,
  `@react-three/postprocessing`, `postprocessing` and `three`; the versions used are in
  `references/reports/CONTEXT.md`
- the Kenney CC0 models in `public/bridge/kenney/*.glb`. Missing models are skipped without an error.
- `voice.wav` and its word timings, `words.json`
- Python 3 with numpy, scipy and Pillow, plus `ffmpeg`
