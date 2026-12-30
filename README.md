# Shabbat Alarm

A Home Screen web app for iPhone: https://leonj2.github.io/shabbat-alarm/

Alarms with their own time, days, sound and ring length (10 seconds to 5 minutes). Each one stops by itself and comes back every week.

## How it rings with the phone locked

iPhone cannot wake a web app. So the app is opened and tapped once, and then stays open in the background. The comment at the top of the script in `index.html` explains how; read it before changing anything about sound. In short:

- Long before the ring nothing plays and other apps keep their music. When the app is opened less than 26 hours before the ring, it takes the sound and keeps it until the ring, playing silence. This is the surest way: iPhone always gives the sound to an app that is open. Music that plays at that moment stops once, and can be started again.
- In the background the app takes the sound only when nobody is listening (the phone was asleep and the alarm is less than 4 hours away; 26 hours until the app has seen that iPhone lets it wait without the sound), or 30 seconds before the ring.
- Sleep mode (versions 19 and 20), for the alarms of every day: the app lets the phone sleep and takes the sound at the first wake-up less than 4 hours before the ring. It stays awake instead (from 26 hours before the ring on) if iPhone stops the app in the background, or as long as it has not twice taken the sound back in the background with success. It also stays awake for the night without internet (no signal can come, and the phone wakes up less often) and after a sleep longer than 2 hours at once. In the test model this is about 4 instead of 15 hours awake per night with an alarm. It has not been measured on a real iPhone. A first sleep longer than 4 hours right before the ring, without the signal below, would make the alarm late or missed.
- Wake-up message (version 21): `.github/workflows/wake.yml` sends a push 20 and 6 minutes before every alarm. The app writes the times into the repository variable `WAKE` whenever they change, scrambled with the key inside the secret `PHONE`, so `PHONE` must be the code of the same phone. For that the user makes a fine-grained GitHub key once (More, Wake-up message) that opens only the variables of this repository; it is kept on the phone. The logs are public: `tools/wake.js` prints no times, but the hour at which a job sends can be seen. Actions, wake, Run workflow: `check` says whether the times can be read, `test` sends one message. It needs internet on the phone.
- If another app or a call wants the sound, the app lets go at once. It takes it again when it is opened, or as above.
- On Shabbat (Friday evening until Saturday 17:00) the alarm goes first: nobody plays music then, so it was a call, and the app asks for the sound again and again until the call is over.
- About 2.5 seconds after a ring the phone's sound output is switched off, which saves battery.
- Every sound ends in real silence. When Safari gets no more data for a stream, it repeats the last 0.05 seconds again and again, which is a buzz.
- If a test or an alarm did not ring, the app changes the way it waits by itself, says so, and shows a short code. `state()` in the script explains the code.

Known limits:

- It cannot ring if the app is swiped away, if the phone is switched off or restarted, or if iPhone closes the app to free memory. The app says so when it is opened again. So: open it once on Friday, after all music and videos, and look for "Ready ✓".
- A web app cannot read or change the phone's volume. `louder()` makes the sounds strong, and "Check volume" plays the alarm, because only then the phone's buttons change the right volume. Version 14 tried the phone's call mode ("play-and-record") for a volume of its own: on the user's iPhone it followed the normal volume.
- An alarm during a phone call rings after the call.
- If iPhone refuses to give the sound back to an app in the background after music or a call, the app must be opened once more before the ring. Whether a real iPhone does this has not been measured.
- iPhone software older than 18 may show a small player.
- It uses battery while it waits, most of all from the opening on Friday until the ring, when it plays silence and the phone does not sleep. How much has not been measured: start with a charged phone.
- It is tested in Chromium, in WebKitGTK, on a model of the iPhone's sound rules and in Apple's simulator. None of these can prove how a real, locked iPhone behaves for a whole night.

## What did not work before

- Version 7 waited with the sound taken all the time and took it back from other apps. That stopped people's music, and afterwards the alarm did not ring.
- Versions 8 and 9 let the iPhone's own Clock ring. The user does not want that: this app has to ring by itself.
- Version 10 rang well, but buzzed after each ring until the app was opened.

## Friday reminder

`.github/workflows/reminder.yml` sends a web push on Fridays at 3:40 PM, on the clock of the phone, with `tools/remind.js`. It arrives although the app was swiped away. The app makes the key and the address of the phone; the user saves both once as the repository secret `PHONE`. To test: run the workflow by hand. When the app is opened on Friday afternoon, `fridayCheck()` asks for one tap, which starts the alarm and plays it, so that the volume can be set. The app shows "Stopped" if a Friday went by without one.

## Files

- `index.html`: the whole app. `sw.js`: opening without internet. `tones/`: the sounds.
- To publish: raise the number in `<meta name="version">`, write `NEWS`, push to `main`. If `sw.js` changed, set the number in its `V` to the same version (it takes over only when that page is open). Phones show "App updated" on the next opening, or "New update ready" if the app is open.
- To change a sound: `tools/prep_samples.py`, then `tools/make_sounds.py` (needs numpy, scipy, ffmpeg), then raise `BOX` in `index.html` and `M` in `sw.js`, both to the same name.

## Sounds

The group "Famous old songs" holds own arrangements of old tunes that are free to use: Lamma Bada, Ya Mal El Sham, El Bint El Shalabiya, Ya Banat Iskandaria, Ah Ya Zein (traditional), El Helwa Di (Sayed Darwish, 1892-1923), Longa Shahnaz (Santuri Edhem Efendi, 1855-1926), Hava Nagila (Hasidic tune). All other pieces are original. Everything is rendered by `tools/make_sounds.py` from public-domain (CC0) recordings: Versilian Community Sample Library, FreePats classical guitar and handpan, D. Smolken's double bass. There is no free oud or kanun recording, so the oud is played on nylon guitar strings in pairs, and the kanun on plucked zither and harp strings, three to a note, both in their own maqam tunings.

## Ring when closed

iPhone lets no web app ring while it is closed. So the free app [Bark](https://github.com/Finb/Bark) rings, with a critical alert: loud, also on silent, 30 seconds, with the sounds in `rings/` (the sounds of the app, made louder, as `.caf`).
[cron-job.org](https://cron-job.org) calls it at the exact minute. The app writes one job per alarm there with the user's own key, which stays on the phone. This app is the reserve: when the ring did not go out, or without internet, it rings by itself.

## Ring without internet

`get/` holds one ready shortcut for each sound, and a page to get it. The user adds it to the iPhone's Shortcuts app and gives it a time there (Automation, Time of Day, Run Immediately). It sets the volume to full and plays the sound that is inside it. It rang on an iPhone with software 18 without internet.
No app may change that time, so the app remembers what the user has set there (`store.own`), keeps itself and Bark quiet for those alarms, and says what to change when an alarm is edited.
`tools/shortcut.py <id> <sound file> <output>` builds one. iPhone only accepts signed ones: these were signed by sign.shortcuty.app and compared with the original afterwards.
