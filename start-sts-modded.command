#!/bin/zsh
SPEED="${SPEED:-1.0}"
cd /Applications/SlayTheSpire.app/Contents/Resources
exec ./jre/bin/java -Dsts.speed="$SPEED" -jar ModTheSpire.jar --skip-launcher "$@"
