# ObjectForge AI — Controlled Geometric Experiments

## 1. Grid Resolution vs Face Complexity

| Resolution | Total Voxels | Vertices | Faces | Density Min/Max | Latency (s) | Watertight |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 64 | 262,144 | 76 | 104 | [0.0302, 7.46] | 0.54s | True |
| 128 | 2,097,152 | 144 | 192 | [0.0279, 15.3055] | 3.6s | True |
| 192 | 7,077,888 | 96 | 136 | [0.0217, 24.6052] | 12.01s | True |
| 256 | 16,777,216 | 104 | 152 | [0.0163, 31.3704] | 29.5s | True |

## 2. Chunk Size Invariance Verification

| Chunk Size | Resolution | Vertices | Faces | Latency (s) | Geometry Identical? |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 2048 | 128 | 144 | 192 | 4.92s | **True** |
| 4096 | 128 | 144 | 192 | 3.46s | **True** |
| 8192 | 128 | 144 | 192 | 2.69s | **True** |
