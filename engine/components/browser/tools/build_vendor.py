"""Rebuild the pinned browser bundles after npm ci in ../vendor."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor"

subprocess.run([
    str(VENDOR / "node_modules/.bin/esbuild"), str(VENDOR / "three.entry.js"),
    "--bundle", "--format=iife", "--global-name=THREE", "--minify",
    "--legal-comments=eof", f"--outfile={VENDOR / 'three.bundle.js'}",
], check=True)
shutil.copyfile(VENDOR / "node_modules/d3/dist/d3.min.js", VENDOR / "d3.min.js")
shutil.copyfile(VENDOR / "node_modules/three/LICENSE", VENDOR / "THREE-LICENSE.txt")
shutil.copyfile(VENDOR / "node_modules/d3/LICENSE", VENDOR / "D3-LICENSE.txt")
