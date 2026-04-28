#!/bin/bash
set -e

echo "Installing PyInstaller..."
pip install pyinstaller

echo "Building DoVi L5 Extractor.app..."
pyinstaller \
  --windowed \
  --name "DoVi L5 Extractor" \
  --clean \
  app_gui.py

echo ""
echo "Done. App bundle: dist/DoVi L5 Extractor.app"
