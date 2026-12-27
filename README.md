# Shabbat Alarm

A Home Screen web app for iPhone. Alarms with their own time and days; each stops by itself after 30 seconds.

Static files, no build step. Open the link in Safari, then Share > Add to Home Screen.

- To update every phone: push to `main` and raise `V` in `sw.js`.
- `tools/make_sounds.py` renders the sounds (needs numpy and ffmpeg). All sounds are original.
