"""
scripts/inspect_flashlight.py

Inspects and evaluates user-supplied flashlight photographs in datasets/custom/flashlight.
Measures resolution, sharpness (Laplacian variance), contrast, and background suitability.
"""
import cv2
import numpy as np
from PIL import Image
from pathlib import Path

FLASHLIGHT_DIR = Path("datasets/custom/flashlight")

def evaluate_flashlight_images():
    print("=" * 70)
    print("ObjectForge AI — Custom Flashlight Dataset Evaluation")
    print("=" * 70)
    
    candidates = []
    for f in FLASHLIGHT_DIR.iterdir():
        if f.is_file() and f.suffix.lower() in [".jpg", ".jpeg", ".png"]:
            pil_img = Image.open(f).convert("RGB")
            cv_img = np.array(pil_img)
            gray = cv2.cvtColor(cv_img, cv2.COLOR_RGB2GRAY)
            
            w, h = pil_img.size
            lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            contrast = float(np.std(gray))
            mean_lum = float(np.mean(gray))
            
            # Check if image appears to be a technical dimension diagram or a photograph
            # Technical diagrams often have pure white backgrounds (mean > 240) and high edge contrast
            is_diagram = "dimension" in f.name.lower() or (mean_lum > 230 and contrast > 60 and w >= 800)
            
            candidates.append({
                "path": f,
                "name": f.name,
                "size": (w, h),
                "megapixels": round((w * h) / 1e6, 3),
                "sharpness_laplacian": round(lap_var, 2),
                "contrast_std": round(contrast, 2),
                "mean_luminance": round(mean_lum, 2),
                "is_diagram": is_diagram,
            })
            
    for c in candidates:
        kind = "Technical Dimension Diagram" if c["is_diagram"] else "Product Photograph"
        print(f"File:        {c['name']}")
        print(f"  Type:      {kind}")
        print(f"  Resolution:{c['size'][0]}x{c['size'][1]} ({c['megapixels']} MP)")
        print(f"  Sharpness: {c['sharpness_laplacian']} (Laplacian variance)")
        print(f"  Contrast:  {c['contrast_std']} (StdDev)")
        print(f"  Mean Lum:  {c['mean_luminance']}")
        print("-" * 70)
        
    # Select best photograph (highest resolution real photograph)
    real_photos = [c for c in candidates if not c["is_diagram"]]
    if real_photos:
        best = max(real_photos, key=lambda x: (x["size"][0] * x["size"][1], x["sharpness_laplacian"]))
        print(f"[SELECTION] Best Real Product Photograph: {best['name']}")
    else:
        best = max(candidates, key=lambda x: x["size"][0] * x["size"][1])
        print(f"[SELECTION] Selected Image: {best['name']}")
    return candidates

if __name__ == "__main__":
    evaluate_flashlight_images()
