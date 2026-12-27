#!/bin/bash
# What the iPhone software in the simulator says about apps that stay awake for sound.
xcrun simctl list runtimes
R=$(xcrun simctl list runtimes -j | python3 -c "import json,sys; l=[r for r in json.load(sys.stdin)['runtimes'] if r['version'].startswith('18.6')]; print(l[0]['bundlePath'])"); O="$R/Contents/Resources/RuntimeRoot"; echo "ROOT $O"
echo "=== audio devices"; system_profiler SPAudioDataType | head -40
echo "=== Web.app"; ls "$O/Applications" | tr '\n' ' '; W="$O/Applications/Web.app"; plutil -p "$W/Info.plist" | grep -v -i "icon\|DT" | head -80
ent() { echo "=== rights of $1"; codesign -d --entitlements - --xml "$1" 2>/dev/null | plutil -p - 2>/dev/null | head -150 || true; }
ent "$W"; find "$O/System/Library/Frameworks/WebKit.framework" "$O/System/Library/ExtensionKit" "$O/System/Library/PrivateFrameworks/WebKit*" -maxdepth 3 \( -name "*.xpc" -o -name "*.appex" \) 2>/dev/null | grep -i "webkit\|webcontent\|gpu" | while read -r x; do ent "$x"; done
echo "=== RunningBoard files"; find "$O" -ipath "*runningboard*" -not -path "*/_CodeSignature/*" 2>/dev/null | head -80
find "$O" -ipath "*runningboard*" -name "*.plist" 2>/dev/null | while read -r p; do case "$p" in *webkit*|*WebKit*|*common*|*audio*|*media*|*Media*) echo "--- $p"; plutil -p "$p";; esac; done | head -700
echo "=== MediaExperience"; find "$O" -iname "*MediaExperience*" -o -iname "audiomxd*" -o -iname "mediaserverd*" 2>/dev/null | head -20
