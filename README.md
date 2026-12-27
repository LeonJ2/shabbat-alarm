# Shabbat Alarm

A Home Screen web app for iPhone: https://leonj2.github.io/shabbat-alarm/

Alarms with their own time, days, sound and ring length (10 seconds to 5 minutes). Each one stops by itself.

## How it rings with the phone locked

iPhone does not let a web app wake itself, so the app has to be opened and tapped once before Shabbat, and then stays open in the background. Nothing plays meanwhile: the sound engine is switched off until 90 seconds before the alarm. The engine's own clock starts and ends the ring. The comment at the top of the script in `index.html` explains the details; read it before changing anything about sound.

Known limits: it cannot ring if the app is swiped away, or if a call or another app takes over the sound and the app is not opened again. iPhone software older than 18 shows a small player.

## Files

- `index.html`: the whole app. `sw.js`: opening without internet. `tones/`: the sounds.
- To publish: raise the number in `<meta name="version">`, write `NEWS`, push to `main`. Phones show "App updated" on the next opening, or "New update ready" if the app is open.
- To change a sound: `tools/prep_samples.py`, then `tools/make_sounds.py` (needs numpy, scipy, ffmpeg), then raise `BOX` in `index.html` and `M` in `sw.js`.

## Sounds

All pieces are original and rendered by `tools/make_sounds.py` from public-domain (CC0) recordings: Versilian Community Sample Library, FreePats classical guitar and handpan, D. Smolken's double bass. There is no free oud or kanun recording, so the oud is played on nylon guitar strings in pairs, and the kanun on plucked zither and harp strings, three to a note, both in their own maqam tunings.
