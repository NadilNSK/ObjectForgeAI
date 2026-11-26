"""
scripts/download_blender.py

Downloads and unpacks official portable Blender 4.2.0 from Clarkson University mirror.
Provides headless Blender runtime without requiring admin privileges or UAC elevation.
"""
import os
import sys
import time
import zipfile
import urllib.request
from pathlib import Path

MIRROR_URL = "https://mirror.clarkson.edu/blender/release/Blender4.2/blender-4.2.0-windows-x64.zip"
TARGET_DIR = Path("tools/blender")
ZIP_PATH = Path("tools/blender-4.2.0-windows-x64.zip")

def download_and_extract():
    TARGET_DIR.parent.mkdir(parents=True, exist_ok=True)
    
    # 1. Download
    if not ZIP_PATH.exists() or ZIP_PATH.stat().st_size < 380000000:
        print(f"[INFO] Downloading Blender 4.2.0 (365 MB) from {MIRROR_URL}...")
        t0 = time.time()
        last_t = t0
        downloaded = 0
        total_size = 383542405

        req = urllib.request.Request(MIRROR_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp, open(ZIP_PATH, "wb") as f:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                now = time.time()
                if now - last_t >= 5.0 or downloaded >= total_size:
                    speed = (downloaded / (1024*1024)) / max(0.001, now - t0)
                    pct = (downloaded / total_size) * 100
                    print(f"[BLENDER DOWNLOAD] {downloaded/(1024*1024):.1f}/{total_size/(1024*1024):.1f} MB ({pct:.1f}%) | {speed:.2f} MB/s", flush=True)
                    last_t = now
        print(f"[INFO] Download completed in {time.time() - t0:.1f}s")
    else:
        print(f"[INFO] Using existing valid zip archive: {ZIP_PATH}")

    # 2. Extract
    print(f"[INFO] Extracting Blender archive to {TARGET_DIR}...")
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(TARGET_DIR)

    # 3. Verify
    blender_exe = None
    for exe in TARGET_DIR.rglob("blender.exe"):
        blender_exe = exe
        break

    if blender_exe and blender_exe.exists():
        print(f"[SUCCESS] Portable Blender verified at: {blender_exe.resolve()}")
    else:
        print("[ERROR] Failed to locate blender.exe after extraction.")
        sys.exit(1)

if __name__ == "__main__":
    download_and_extract()
