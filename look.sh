#!/bin/bash
# What the iPhone software in the simulator says about web apps that play sound in the background.
for r in 18.6 18.5; do
  R=$(xcrun simctl list runtimes -j | python3 -c "import json,sys; print(next((r['bundlePath'] for r in json.load(sys.stdin)['runtimes'] if r['version'].startswith('$r') and 'iOS' in r['name']), ''))"); [ -n "$R" ] || continue
  P="$R/Contents/Resources/RuntimeRoot/System/Library/LifecyclePolicy/DomainAttributes"
  echo "=== iOS $r com.apple.webkit"; plutil -p "$P/com.apple.webkit.plist" 2>&1 | python3 -c "
import sys
on = 0
for l in sys.stdin:
    l = l.rstrip()
    if l.startswith('  \"'): on = 'edia' in l or 'udible' in l
    if on or l.startswith('  \"'): print(l)
"; ls "$P" | tr '\n' ' '; echo
done
