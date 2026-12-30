# caramel-2

Caramel-2 is a 1.1B-parameter text-to-speech model that runs offline on Apple
Silicon through MLX. This checkout is a fork with local additions: a web UI
(`studio.py`, "The Night Train — Caramel Studio") and a story generator
(`make_bedtime_story.py`) on top of the upstream `caramel.py` and `web.py`.

## How to work in this repo

- **Always use the project venv:** `.venv/bin/python`, never a system Python.
  Install or change packages with `uv pip install --python .venv/bin/python ...`.
- **Model weights are local** in `weights/` (~2.4 GB). Don't try to download,
  re-download, move, or delete them unless asked.
- **Check:** `python -m py_compile <file>` for syntax; for real proof run the
  script you changed. Generation takes a few seconds per line on this Mac.
- **Run studio:** `.venv/bin/python studio.py --port 7860` → http://127.0.0.1:7860
- **Generate one line:** `.venv/bin/python caramel.py --tone happy -o 01.wav "text"`.
  `--voice caramel-2-male` switches voice; `--seed N` gives another take.
- **Generate the story:** `.venv/bin/python make_bedtime_story.py` (skips lines
  whose WAV already exists in `generations/`).

## Architecture

- `caramel.py` — the engine. `CaramelEngine.generate(text, voice=, style=, seed=)`
  loads the model once; use it for anything with more than one line.
  CLI entrypoint at the bottom. `OUT_DIR = generations/`.
- `voices` / tones: `caramel-2-female`, `caramel-2-male`; `normal`, `thinking`,
  `happy`, `excited`, `serious`, `shout`. Pauses are `<p:200>`, `<p:500>`,
  `<p:900>`. Numbers should be written as words.
- `studio.py` — the main local web UI (design notes in `STUDIO_DESIGN.md`,
  palette/type tokens at the top of its `HTML`). `web.py` is the original
  minimal page; leave it working.
- `generations/` is git-ignored output. Don't commit generated audio.

## Design constraints (studio.py)

- Follow `STUDIO_DESIGN.md`: flat midnight page, manuscript sheet, serif spoken
  text, the waveform/"listening ribbon" is the one hero, no decorative motion.
  Motion happens only when audio is playing.
- Keep the server dependency-free beyond the venv packages already installed.
- Errors should say what happened and what to do, in plain language.

## Scope

- Upstream files (`caramel.py`, `web.py`, `README.md`) — change only when the task
  needs it; keep upstream behavior intact.
- Don't rewrite or "modernize" existing screens while doing an unrelated fix.
