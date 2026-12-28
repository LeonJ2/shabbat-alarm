#!/bin/bash
# Runs the lab page as a Home Screen app on a simulated iPhone, with the phone locked from another app.
MODES="$1"; RING=${RING:-75}; mkdir -p out/shots; HERE=$PWD; export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1
step() { echo "##### $(date +%T) $*"; }
mkdir -p "$HOME/xg" && for n in 1 2 3; do curl -fsSL -m 60 -o "$HOME/xg/x.zip" https://github.com/yonaskolb/XcodeGen/releases/latest/download/xcodegen.zip && unzip -qo "$HOME/xg/x.zip" -d "$HOME/xg" && break; sleep 3; done
export PATH="$HOME/xg/xcodegen/bin:$PATH"; command -v xcodegen > /dev/null || brew install xcodegen > /dev/null 2>&1; command -v xcodegen || { echo "NO XCODEGEN"; exit 1; }
( brew install blackhole-2ch switchaudio-osx > out/brew.txt 2>&1; sudo killall coreaudiod; sleep 3; SwitchAudioSource -a; SwitchAudioSource -s "BlackHole 2ch"; SwitchAudioSource -t input -s "BlackHole 2ch"; swiftc -O tools/ear.swift -o out/ear ) > out/audio.txt 2>&1 & B=$!
U=$(xcrun simctl create phone "iPhone 16" com.apple.CoreSimulator.SimRuntime.iOS-18-6); step "phone $U"
xcrun simctl boot "$U"; xcrun simctl bootstatus "$U" -b | tail -1; step booted
D="$HOME/Library/Developer/CoreSimulator/Devices/$U/data/Library/WebClips/5C1B7A2E0C9D4E21A1F3B0D4C5E6F701.webclip"; mkdir -p "$D"; cp site/icon.png "$D/icon.png"
python3 - "$D/Info.plist" <<'P'
import plistlib, sys
plistlib.dump({'ClassicMode': False, 'ConfigurationIsManaged': False, 'ContentMode': 'UIWebClipContentModeRecommended', 'FullScreen': True, 'IconIsPrecomposed': True, 'IconIsScreenShotBased': False, 'IgnoreManifestScope': False, 'IsAppClip': False, 'Orientations': 0, 'ScenelessBackgroundLaunch': False, 'Title': 'Shabbat Alarm', 'TrustedClientBundleIdentifiers': [], 'URL': 'http://localhost:8080/', 'WebClipStatusBarStyle': 'UIWebClipStatusBarStyleDefault'}, open(sys.argv[1], 'wb'))
P
wait $B; cat out/audio.txt; tail -3 out/brew.txt; step "tools are here"
xcodegen -q && xcodebuild build-for-testing -quiet -project Phone.xcodeproj -scheme Drive -destination "id=$U" -derivedDataPath dd 2>&1 | tail -20; step built
xcrun simctl shutdown "$U"; xcrun simctl boot "$U"; xcrun simctl bootstatus "$U" -b | tail -1; step "booted again with the icon"
if [ -n "$CALLS" ]; then K=$(xcrun --sdk iphonesimulator --show-sdk-path); clang -dynamiclib -fobjc-arc -arch arm64 -arch x86_64 -isysroot "$K" -mios-simulator-version-min=17.0 -framework Foundation tools/call.m -o out/call.dylib && codesign -f -s - out/call.dylib && xcrun simctl spawn "$U" launchctl setenv DYLD_INSERT_LIBRARIES "$PWD/out/call.dylib" && step "calls are ready"; csrutil status; fi
python3 server.py out/phone.txt & sleep 1; curl -s localhost:8080/set?mode=none
out/ear > out/ear.txt 2>&1 &
sleep 3; curl -s 'localhost:8080/log?m=SPEAKER&e=the+Mac+plays+a+sound'; for i in 1 2 3; do afplay /System/Library/Sounds/Submarine.aiff; done; sleep 2
if [ "$RING" -gt 900 ]; then Q='(process == "runningboardd" AND eventMessage CONTAINS "Calculated state" AND (eventMessage CONTAINS "WebKit" OR eventMessage CONTAINS "webapp" OR eventMessage CONTAINS "SafariViewService")) OR (subsystem == "com.apple.WebKit" AND (eventMessage CONTAINS "Assertion" OR eventMessage CONTAINS "nterruption" OR eventMessage CONTAINS "setCategory" OR eventMessage CONTAINS "BufferSize" OR eventMessage CONTAINS "uspend")) OR (subsystem == "com.apple.coreaudio" AND (eventMessage CONTAINS "tart" OR eventMessage CONTAINS "top"))'
else Q='subsystem == "com.apple.WebKit" OR process == "runningboardd" OR process == "audiomxd" OR process == "mediaserverd" OR subsystem == "com.apple.coreaudio" OR (process CONTAINS "WebKit" AND subsystem CONTAINS "audio") OR eventMessage CONTAINS "MUSIC" OR eventMessage BEGINSWITH "CALL "'; fi
xcrun simctl spawn "$U" log stream --style compact --level info --predicate "$Q" > out/system.txt 2>&1 & 
( n=0; while true; do n=$((n+1)); xcrun simctl io "$U" screenshot --type=jpeg "out/shots/$(printf %03d $n).jpg" >/dev/null 2>&1; sleep $((RING > 900 ? 600 : 6)); done ) & 
if [ "$RING" -gt 900 ]; then ( while true; do echo "$(date +%T) $(ps -axo rss,time,command | grep -E 'com.apple.WebKit.(WebContent|GPU)|SafariViewService|webapp' | grep -v grep | awk '{n=split($3,a,"/"); printf "%s %d MB %s | ", a[n], $1/1024, $2}')"; sleep 600; done ) > out/mem.txt & fi
xcrun simctl openurl "$U" http://localhost:8080/; sleep 6
t() { TEST_RUNNER_MODES="$MODES" TEST_RUNNER_RING="$RING" xcodebuild test-without-building -project Phone.xcodeproj -scheme Drive -destination "id=$U" -derivedDataPath dd -only-testing:"Drive/Drive/$1" 2>&1 | grep -E "error:|passed|failed|Executed" | head -20 | tee -a out/ran.txt; step "$1 finished"; }
t testAdd; t testModes
kill $(jobs -p) 2>/dev/null; sleep 1; cat out/ear.txt
echo "=================== PHONE"; cut -c1-260 out/phone.txt; if [ "$RING" -gt 900 ]; then echo "=================== MEMORY AND TIME OF THE PAGE"; cat out/mem.txt; fi
echo "=================== WHAT THE PHONE DECIDED ABOUT THE WEB APP"; wc -l out/system.txt; tail -c 60000000 out/system.txt > out/end.txt; [ "$RING" -gt 900 ] && grep "Calculated state" out/system.txt | head -c 30000000 > out/begin.txt && python3 -I states.py out/begin.txt | head -80; python3 -I states.py out/end.txt
if [ -n "$CALLS" ]; then echo "=================== CALLS"; grep "CALL " out/system.txt | grep -v "MUSIC" | cut -c1-200 | head -200; fi
echo "=================== PICTURES"
for f in out/shots/*.jpg; do sips -Z 480 -s format jpeg -s formatOptions 35 "$f" --out out/small.jpg > /dev/null 2>&1 && echo "SHOT $(stat -f %Sm -t %T "$f") $(basename "$f") $(base64 -i out/small.jpg | tr -d '\n')"; done
grep -q "RESULT" out/phone.txt || { echo "NO RESULT"; exit 1; }
grep -q "Executed" out/ran.txt || { echo "THE APP WAS NOT DRIVEN"; exit 1; }
