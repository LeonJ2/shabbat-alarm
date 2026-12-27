# Shabbat Alarm

A Home Screen web app for iPhone. Rings every Saturday at one set time and stops by itself after 30 seconds.

Static files, no build step. Host the folder on any HTTPS address, open it in Safari, then Share > Add to Home Screen.

- `tools/make_sounds.py` renders the sounds (needs numpy and ffmpeg). All sounds are original.
- After changing any file, raise `V` in `sw.js` so installed copies update.
