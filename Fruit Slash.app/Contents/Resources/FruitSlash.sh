#!/bin/bash
# Double-click entry point for Fruit Slash.
# Finds a Python that can draw windows (has Tkinter) and opens the launcher.
# Started by Contents/MacOS/FruitSlash (see launcher/starter/main.c), which
# stays running so macOS asks for camera access on behalf of "Fruit Slash".

APP_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
PROJECT="$(dirname "$APP_DIR")"
LAUNCHER="$PROJECT/launcher/launcher.py"
LOG_DIR="$HOME/Library/Logs"
LOG="$LOG_DIR/FruitSlash.log"
mkdir -p "$LOG_DIR"

# Apps opened from Finder get a bare PATH; add the usual Python locations.
export PATH="/Library/Frameworks/Python.framework/Versions/Current/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

say_problem() {  # $1 = message, $2 = optional link for a second button
  if [ -n "$2" ]; then
    answer=$(osascript -e "button returned of (display dialog \"$1\" with title \"Fruit Slash\" buttons {\"Close\", \"Get Python\"} default button \"Get Python\" with icon caution)" 2>/dev/null)
    [ "$answer" = "Get Python" ] && open "$2"
  else
    osascript -e "display dialog \"$1\" with title \"Fruit Slash\" buttons {\"OK\"} default button \"OK\" with icon caution" >/dev/null 2>&1
  fi
}

if [ ! -f "$LAUNCHER" ]; then
  say_problem "Fruit Slash can't find its game files.\n\nKeep the Fruit Slash app inside the FruitNinja folder. To start it from somewhere else, right-click it and choose Make Alias, then move the alias."
  exit 1
fi

candidates=()
for v in 3.13 3.12 3.11 3.10 3.9 3.14; do
  candidates+=("/Library/Frameworks/Python.framework/Versions/$v/bin/python3")
done
for v in 3.13 3.12 3.11 3.10 3.9 3.14; do
  candidates+=("/opt/homebrew/bin/python$v" "/usr/local/bin/python$v")
done
candidates+=("$(command -v python3 2>/dev/null)")
# Apple's own Python: only if the developer tools are installed, otherwise
# just touching it pops up an "install developer tools" box.
if xcode-select -p >/dev/null 2>&1; then candidates+=("/usr/bin/python3"); fi

for py in "${candidates[@]}"; do
  [ -n "$py" ] && [ -x "$py" ] || continue
  if "$py" -c "import tkinter" >/dev/null 2>&1; then
    echo "=== $(date): starting launcher with $py" >>"$LOG"
    "$py" "$LAUNCHER" >>"$LOG" 2>&1
    exit $?
  fi
done

say_problem "Fruit Slash needs Python 3.12, a free program, to run.\n\n1. Click Get Python.\n2. Scroll down to Files and click macOS 64-bit universal2 installer.\n3. Open the downloaded file and click Continue until it's done.\n4. Double-click Fruit Slash again." "https://www.python.org/downloads/release/python-31210/"
exit 1
