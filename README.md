Tests for Shabbat Alarm. This branch is only for tests; the app itself is on `main`.

- `drive.sh`, `Drive/`, `Host/`, `server.py`, `states.py`, `site/`: the app as a Home Screen app on a simulated iPhone, locked from another app (GitHub's Mac computers). `RING` is the wait in seconds.
- `buzz/`: records on a Mac how each sound ends in Safari's engine.
- `rules.sh`: what iPhone's sound system says about apps in the background.
- `tests/`: the tests that run on Linux with Playwright and WebKitGTK. `APP=<folder of the app> node tests/ui.js`; the others the same way. `cases.js` and `weeks.js` use a model of the iPhone's sound rules (`phone.js`). Some need older versions of the app next to them (`v1`, `v7` to `v10`): take them from the history of `main`.
