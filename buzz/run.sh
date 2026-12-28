#!/bin/bash
# records how the sounds of the given versions end, in Safari's engine on this Mac
export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1; cd "$(dirname "$0")"; sw_vers; defaults read /Applications/Safari.app/Contents/Info CFBundleShortVersionString
brew install blackhole-2ch switchaudio-osx > brew.txt 2>&1 || tail -5 brew.txt; sudo killall coreaudiod; sleep 3; SwitchAudioSource -s "BlackHole 2ch"; SwitchAudioSource -t input -s "BlackHole 2ch"; osascript -e 'set volume output volume 100' || true
mkdir -p www rec; python3 prepare.py www $(echo "$1" | tr , ' ') || exit 1; (cd www && python3 -m http.server 8080 > /dev/null 2>&1) &
sleep 1; swiftc -O -o buzzer buzz.swift || exit 1; ./buzzer "$1" rec; R=$?
for f in rec/*.wav; do [ -f "$f" ] || continue; afconvert -f m4af -d aac -b 48000 "$f" "${f%.wav}.m4a" && echo "SOUND $(basename "${f%.wav}") $(base64 -i "${f%.wav}.m4a" | tr -d '\n')"; done
exit $R
