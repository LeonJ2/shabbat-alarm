#!/bin/bash
# Runs the lab page as a Home Screen app on a simulated iPhone, with the phone locked from another app.
MODES="$1"; RING=${RING:-70}; mkdir -p out/shots; HERE=$PWD; export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1
step() { echo "##### $(date +%T) $*"; }
( brew install xcodegen blackhole-2ch switchaudio-osx > out/brew.txt 2>&1; sudo killall coreaudiod; sleep 3; SwitchAudioSource -a; SwitchAudioSource -s "BlackHole 2ch" ) > out/audio.txt 2>&1 & B=$!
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
python3 server.py out/phone.txt & sleep 1; curl -s localhost:8080/set?mode=none
xcrun simctl spawn "$U" log stream --style compact --level info --predicate 'subsystem == "com.apple.WebKit" OR process == "runningboardd" OR process == "audiomxd" OR process == "mediaserverd" OR (process CONTAINS "WebKit" AND subsystem CONTAINS "audio") OR eventMessage CONTAINS "MUSIC"' > out/system.txt 2>&1 & 
( n=0; while true; do n=$((n+1)); xcrun simctl io "$U" screenshot --type=jpeg "out/shots/$(printf %03d $n).jpg" >/dev/null 2>&1; sleep 6; done ) & 
xcrun simctl openurl "$U" http://localhost:8080/; sleep 6
t() { TEST_RUNNER_MODES="$MODES" TEST_RUNNER_RING="$RING" xcodebuild test-without-building -project Phone.xcodeproj -scheme Drive -destination "id=$U" -derivedDataPath dd -only-testing:"Drive/Drive/$1" 2>&1 | grep -E "error:|passed|failed|Executed" | head -20; step "$1 finished"; }
t testAdd; t testModes
kill $(jobs -p) 2>/dev/null; sleep 1
echo "=================== PHONE"; cut -c1-260 out/phone.txt
echo "=================== SYSTEM"; wc -l out/system.txt
grep -E "udible|playing audio|Media Playback|MediaPlayback|activate audio|setCategory|setting category|Interruption|interrupt|uspend|AudioOutputUnitStart|is started|MUSIC|_StartIO" out/system.txt | grep -v -i "prewarm" | cut -c1-330 | head -400
