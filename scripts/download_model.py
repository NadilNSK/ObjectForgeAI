"""
scripts/download_model.py

Downloads and caches official pretrained TripoSR weights (model.ckpt) from Hugging Face Hub.
"""
import sys
import time
import logging
from pathlib import Path
from huggingface_hub import hf_hub_download

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("DownloadModel")

def download_triposr_weights():
    repo_id = "stabilityai/TripoSR"
    filename = "model.ckpt"
    logger.info(f"Starting download of {filename} from {repo_id}...")
    t0 = time.time()
    try:
        path = hf_hub_download(
            repo_id=repo_id,
            filename=filename,
            repo_type="model",
            resume_download=True
        )
        elapsed = time.time() - t0
        file_size = Path(path).stat().st_size
        logger.info(f"Download complete in {elapsed:.1f}s!")
        logger.info(f"Cached weights path: {path}")
        logger.info(f"File size: {file_size} bytes ({file_size / (1024*1024):.2f} MB)")
        return path
    except Exception as e:
        logger.error(f"Download failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    download_triposr_weights()
