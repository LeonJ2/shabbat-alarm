#!/bin/bash
# What the iPhone software in the simulator (and the Mac itself) says about apps that stay awake for sound.
R=$(xcrun simctl list runtimes -j | python3 -c "import json,sys; l=[r for r in json.load(sys.stdin)['runtimes'] if r['version'].startswith('18.') and 'iOS' in r['name']]; print(sorted(l, key=lambda r: r['version'])[-1]['bundlePath'])"); O="$R/Contents/Resources/RuntimeRoot"; echo "ROOT $O"
for base in "$O" ""; do
  P="$base/System/Library/LifecyclePolicy"; echo "=== POLICY $P"; find "$P" -type f 2>/dev/null | sed "s|$P/||" | tr '\n' ' '; echo
  for f in $(find "$P" -type f \( -iname "*webkit*" -o -iname "*com.apple.common*" -o -iname "*audio*" -o -iname "*media*" -o -iname "*webapp*" -o -iname "*safari*" \) 2>/dev/null); do echo "--- $f"; plutil -p "$f"; done
done
W="$O/Applications/Web.app"; echo "=== Web.app"; plutil -p "$W/Info.plist" | grep -v -i "icon\|DT" | head -60
ent() { echo "=== rights of $1"; codesign -d --entitlements - --xml "$1" 2>/dev/null | plutil -p - 2>/dev/null | head -150 || true; }
ent "$W"; find "$O/System/Library" -maxdepth 5 \( -name "com.apple.WebKit*.xpc" -o -name "*WebContent*.appex" -o -name "*GPU*.appex" \) 2>/dev/null | while read -r x; do ent "$x"; done
echo "=== audio devices"; system_profiler SPAudioDataType | head -40
echo "=== where are the sound services"; find "$O" \( -iname "*MediaExperience*" -o -iname "audiomxd*" -o -iname "mediaserverd*" -o -iname "runningboard*" \) 2>/dev/null | head -20
