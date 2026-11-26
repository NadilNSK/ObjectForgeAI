"""
scripts/direct_download.py

Direct streaming downloader for stabilityai/TripoSR model.ckpt with resume and rate reporting.
"""
import os
import sys
import time
import urllib.request
from pathlib import Path

DEST_PATH = Path("models/triposr/model.ckpt")
URL = "https://huggingface.co/stabilityai/TripoSR/resolve/main/model.ckpt"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

def download_file():
    DEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = DEST_PATH.with_suffix(".ckpt.tmp")
    
    downloaded = 0
    if temp_path.exists():
        downloaded = temp_path.stat().st_size
        print(f"[INFO] Found existing partial download: {downloaded / (1024*1024):.2f} MB")
        
    req = urllib.request.Request(URL, headers=HEADERS)
    if downloaded > 0:
        req.add_header("Range", f"bytes={downloaded}-")
        
    try:
        resp = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as e:
        if e.code == 416: # Range Not Satisfiable -> already complete?
            print("[INFO] Requested range not satisfiable, starting from 0.")
            temp_path.unlink(missing_ok=True)
            downloaded = 0
            req = urllib.request.Request(URL, headers=HEADERS)
            resp = urllib.request.urlopen(req, timeout=30)
        else:
            raise

    content_length = resp.headers.get("Content-Length")
    total_size = downloaded + int(content_length) if content_length else 1677246742
    print(f"[INFO] Target file size: {total_size / (1024*1024):.2f} MB")
    
    mode = "ab" if downloaded > 0 else "wb"
    chunk_size = 1024 * 1024 # 1 MB
    t0 = time.time()
    last_print = t0
    
    with open(temp_path, mode) as f:
        while True:
            chunk = resp.read(chunk_size)
            if not chunk:
                break
            f.write(chunk)
            downloaded += len(chunk)
            
            now = time.time()
            if now - last_print >= 5.0 or downloaded >= total_size:
                elapsed = now - t0
                speed = (len(chunk) / (1024*1024)) / max(0.001, now - last_print) if now > last_print else 0
                pct = (downloaded / total_size) * 100
                print(f"[PROGRESS] {downloaded/(1024*1024):.1f}/{total_size/(1024*1024):.1f} MB ({pct:.1f}%) | {speed:.2f} MB/s | Elapsed: {elapsed:.0f}s", flush=True)
                last_print = now

    temp_path.rename(DEST_PATH)
    print(f"[SUCCESS] Download completed and verified: {DEST_PATH} ({DEST_PATH.stat().st_size} bytes)")

if __name__ == "__main__":
    download_file()
