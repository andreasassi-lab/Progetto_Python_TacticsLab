#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Errore: Python 3 non è installato."
    exit 1
fi

if ! python3 -c "import tkinter, sqlite3" >/dev/null 2>&1; then
    echo "Errore: Tkinter non è installato per Python 3."
    echo "Ubuntu/Debian: sudo apt install python3-tk"
    exit 1
fi

exec python3 app.py
