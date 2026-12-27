# Shabbat Alarm

A Home Screen web app for iPhone: https://leonj2.github.io/shabbat-alarm/

For an alarm that rings every Shabbat morning and stops by itself, on silent, with the phone locked and no app open. The iPhone's own Clock does the ringing. The app shows exactly what to set there: first a test a few minutes ahead, then every week.

## How it works

Two alarms in the Clock app, both with Snooze off:

1. The one you hear: a normal alarm, for example 8:00, every Saturday.
2. The quiet one, a minute (or more) later: Sound None and Haptics None. When it starts, it takes over and ends the first one. That is why the shortest ring is one minute.

This is a known trick, not something Apple promises. People report that it works on iOS 18 and one that it stopped on iOS 26, so the app says to do the test again after an iPhone update.

## Why the app does not ring by itself

iPhone cannot wake a web app. Up to version 7 the app stayed awake by holding the iPhone's sound in silence. That stopped the music of other apps, and once another app had the sound, the alarm did not ring. Safari has no way to share the sound while waiting, so do not go back to it. The app only plays a sound that was just tapped, and lets go of it afterwards.

## Own sounds in the Clock

An iPhone alarm sound may be 30 seconds long at most, so the files in `tones/` are. The app sends one to GarageBand (free, by Apple), which exports it as a ringtone. Then it is in the Clock's list of sounds.

## Files

- `index.html`: the whole app. `sw.js`: opening without internet. `tones/`: the sounds.
- To publish: raise the number in `<meta name="version">`, write `NEWS`, push to `main`. If `sw.js` changed, set the number in its `V` to the same version (it takes over only when that page is open). Phones show "App updated" on the next opening, or "New update ready" if the app is open.
- To change a sound: `tools/prep_samples.py`, then `tools/make_sounds.py` (needs numpy, scipy, ffmpeg), then raise `M` in `sw.js` and publish as above.

## Sounds

All pieces are original and rendered by `tools/make_sounds.py` from public-domain (CC0) recordings: Versilian Community Sample Library, FreePats classical guitar and handpan, D. Smolken's double bass. There is no free oud or kanun recording, so the oud is played on nylon guitar strings in pairs, and the kanun on plucked zither and harp strings, three to a note, both in their own maqam tunings.
