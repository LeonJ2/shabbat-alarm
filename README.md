# Shabbat Alarm

A Home Screen web app for iPhone: https://leonj2.github.io/shabbat-alarm/

Alarms with their own time, days, sound and ring length (10 seconds to 5 minutes). Each one stops by itself and comes back every week.

## How it rings with the phone locked

iPhone cannot wake a web app. So the app is opened and tapped once, and then stays open in the background. The comment at the top of the script in `index.html` explains how; read it before changing anything about sound. In short:

- While waiting, nothing plays and other apps keep their music. The app takes the sound only when nobody is listening (the phone was asleep and the alarm is less than 4 hours away), for a short test, or 30 seconds before the ring. If another app or a call wants the sound, the app lets go at once.
- The first time, until the app has seen that iPhone lets it wait like that, it takes the sound from 26 hours before the ring. Music that plays at the moment of the tap stops once, and can be started again.
- If a test or an alarm did not ring, the app changes the way it waits by itself, says so, and shows a short code. `state()` in the script explains the code.

Known limits:

- It cannot ring if the app is swiped away, if the phone is switched off or restarted, or if iPhone closes the app to free memory. The app says so when it is opened again. So: open it once on Friday and look for "Ready ✓".
- The volume must be up.
- An alarm during a phone call rings after the call.
- iPhone software older than 18 may show a small player.
- It uses some battery while it waits: iPhone's own rule for sound from web apps (seen in the iOS 18.6 simulator) keeps the phone from sleeping, even though nothing plays and the sound output is off. How much has not been measured.
- It is tested in Chromium, in WebKitGTK, on a model of the iPhone's sound rules and in Apple's simulator. None of these can prove how a real, locked iPhone behaves for a whole night.

## What did not work before

- Version 7 waited with the sound taken all the time and took it back from other apps. That stopped people's music, and afterwards the alarm did not ring.
- Versions 8 and 9 let the iPhone's own Clock ring. The user does not want that: this app has to ring by itself.

## Files

- `index.html`: the whole app. `sw.js`: opening without internet. `tones/`: the sounds.
- To publish: raise the number in `<meta name="version">`, write `NEWS`, push to `main`. If `sw.js` changed, set the number in its `V` to the same version (it takes over only when that page is open). Phones show "App updated" on the next opening, or "New update ready" if the app is open.
- To change a sound: `tools/prep_samples.py`, then `tools/make_sounds.py` (needs numpy, scipy, ffmpeg), then raise `BOX` in `index.html` and `M` in `sw.js`, both to the same name.

## Sounds

All pieces are original and rendered by `tools/make_sounds.py` from public-domain (CC0) recordings: Versilian Community Sample Library, FreePats classical guitar and handpan, D. Smolken's double bass. There is no free oud or kanun recording, so the oud is played on nylon guitar strings in pairs, and the kanun on plucked zither and harp strings, three to a note, both in their own maqam tunings.
