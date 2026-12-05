#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v python3 >/dev/null || { echo 'Install Python 3 first'; exit 1; }
command -v agy >/dev/null || { echo 'Install the Antigravity CLI and add agy to PATH'; exit 1; }
if ! command -v pdfinfo >/dev/null || ! command -v pdftoppm >/dev/null || ! command -v pdftotext >/dev/null; then
  echo 'Optional PDF/page layout: brew install poppler'
fi
if ! command -v soffice >/dev/null && [ ! -x /Applications/LibreOffice.app/Contents/MacOS/soffice ]; then
  echo 'Optional Office page layout: brew install --cask libreoffice'
fi
python3 -m unittest discover -s tests -v
agy plugin validate --strict "$PWD"
agy plugin install "$PWD"
agy plugin list
