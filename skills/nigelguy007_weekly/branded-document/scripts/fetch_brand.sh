#!/usr/bin/env bash
# Download the logo and brand fonts. Usage: fetch_brand.sh OUTDIR
# Writes OUTDIR/logo-onlight.png (dark lettering, for white pages) and installs the fonts for PDF export.
set -euo pipefail
out="${1:?usage: fetch_brand.sh OUTDIR}"
mkdir -p "$out" "$HOME/.fonts"
curl -fsSL -o "$out/logo.svg" https://thedisruptiveaienabler.com/brand/brand-lockup-dark.svg
grep -q '<svg' "$out/logo.svg" || { echo "error: the logo download is not an SVG" >&2; exit 1; }
# The site's logo has cream lettering for a dark background; make it ink for white paper.
sed 's/#F2EFE8/#0A0A0C/g' "$out/logo.svg" > "$out/logo-onlight.svg"
python3 -c 'import cairosvg' 2>/dev/null || pip install -q cairosvg
python3 -c 'import cairosvg, sys; cairosvg.svg2png(url=sys.argv[1], write_to=sys.argv[2], output_width=1515)' \
  "$out/logo-onlight.svg" "$out/logo-onlight.png"
base=https://raw.githubusercontent.com/google/fonts/main/ofl
curl -fsSL -o "$HOME/.fonts/InterTight.ttf" "$base/intertight/InterTight%5Bwght%5D.ttf"
curl -fsSL -o "$HOME/.fonts/BricolageGrotesque.ttf" "$base/bricolagegrotesque/BricolageGrotesque%5Bopsz%2Cwdth%2Cwght%5D.ttf"
fc-cache -f
echo "ready: $out/logo-onlight.png"
