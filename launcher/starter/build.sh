#!/bin/bash
# Rebuilds Fruit Slash.app's main executable and re-signs the app.
# Re-signing resets the camera permission, so macOS will ask once more.
set -e
cd "$(dirname "$0")"
APP="../../Fruit Slash.app"
clang -O2 -arch arm64 -arch x86_64 -mmacosx-version-min=11.0 -o "$APP/Contents/MacOS/FruitSlash" main.c
codesign --force --sign - "$APP"
echo "Built and signed $APP"
