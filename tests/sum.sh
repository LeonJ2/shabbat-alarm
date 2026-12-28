#!/bin/bash
# short list of failures: situation -> which rules
grep "FAIL\|CRASH" "$1" | sed -E 's/^ *FAIL ([a-z]+)(, sure)?: (.*)   \[(.{0,90}).*/\3\t\1\2\t\4/' | sort | awk -F'\t' '{ if ($1!=p) { printf "%s%s\n     %s", (p?"\n":""), $1, $2; p=$1; n=1 } else { printf "; %s", $2 } l=$3 } END { print "" }'; tail -1 "$1"
