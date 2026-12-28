#!/bin/bash
# What does iPhone's own sound system say about an app in the background that wants the sound for itself? Lists its messages about that.
xcrun simctl list runtimes; ls /Library/Developer/CoreSimulator/Volumes 2>/dev/null
R=$(xcrun simctl list runtimes -j | python3 -c "import json,sys; r=[x for x in json.load(sys.stdin)['runtimes'] if x['identifier'].endswith('iOS-18-6')] or [x for x in json.load(sys.stdin)['runtimes'] if 'iOS-18' in x['identifier']]; print(r[0]['runtimeRoot'])"); echo "ROOT $R"
F="$R/System/Library/PrivateFrameworks/MediaExperience.framework/MediaExperience"; ls -la "$(dirname "$F")"; file "$F"
echo "##### words"; strings -a "$F" | grep -iE "background|interrupt others|not allowed|isn.t allowed|now ?playing|mixable|permission|resum" | sort -u | cut -c1-260 | head -400
echo "##### names"; nm -a "$F" 2>/dev/null | grep -iE "background|allowed|interrupt|nowplaying|canstart|StartPlaying" | cut -c18-200 | sort -u | head -400
