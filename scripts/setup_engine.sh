#!/usr/bin/env bash
# scripts/setup_engine.sh
# Automated environment setup for ObjectForge AI on Linux / WSL2

set -euo pipefail

echo "=========================================================="
echo "ObjectForge AI - Linux / WSL2 Environment Setup"
echo "=========================================================="

PYTHON_BIN="python3.12"
if ! command -v "$PYTHON_BIN" &> /dev/null; then
    echo "Python 3.12 not found in PATH, trying python3..."
    PYTHON_BIN="python3"
fi

echo "[1/4] Creating virtual environment..."
if [ ! -d ".venv" ]; then
    "$PYTHON_BIN" -m venv .venv
fi
source .venv/bin/activate

echo "[2/4] Upgrading pip..."
pip install --upgrade pip

echo "[3/4] Installing PyTorch with CUDA..."
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121

echo "[4/4] Installing requirements..."
pip install -r requirements.txt

echo "=========================================================="
echo "Validating PyTorch CUDA..."
python -c "import torch; print('CUDA Available:', torch.cuda.is_available()); print('Device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
echo "Setup Completed Successfully!"
