# ObjectForge AI — Interactive Target Selection & Mask Editing Architecture

**Subsystem**: Interactive Target Selection & Mask Revision Engine  
**Date**: November 2026  

---

## 1. Prompt Modality Architecture

ObjectForge AI supports multimodal prompt mechanisms that allow users and automated planners to disambiguate target objects in complex scenes:

1. **Bounding Box Prompt**:
   - Normalized `(ymin, xmin, ymax, xmax)` coordinates defining the region of interest.
   - Rapid 1-click initialization.
2. **Positive Point Prompts**:
   - `(y, x)` coordinates with label `1` indicating points strictly on the target foreground.
3. **Negative Point Prompts**:
   - `(y, x)` coordinates with label `0` indicating background clutter, pedestals, or nearby distracting objects.
4. **Hybrid / Combined Prompts**:
   - Bounding box + foreground points + background points.
   - Resolves ambiguous multi-part objects and shared silhouette boundaries.

---

## 2. Interactive Editing Operations

The `MaskEditor` engine provides manual fine-tuning tools:

| Operation | Implementation | Description |
| :--- | :--- | :--- |
| **Circular Brush Add** | `apply_brush(center, radius, 'add')` | Paints foreground pixels into mask using bitwise OR |
| **Circular Brush Erase**| `apply_brush(center, radius, 'remove')`| Erases foreground pixels using bitwise SUBTRACT |
| **Polygon Inclusion** | `apply_polygon(pts, 'add')` | Rasterizes convex/concave polygon into mask |
| **Polygon Exclusion** | `apply_polygon(pts, 'remove')` | Cuts out polygon region from mask |
| **Hole Filling** | `fill_holes(max_area)` | Fills internal background voids |
| **Noise Filtering** | `filter_noise(min_area)` | Prunes small disjoint islands below area threshold |
| **Undo / Redo** | `undo()` / `redo()` | Traverses linear audit revision stack |
| **Reset** | `reset_to_initial()` | Restores unedited baseline prediction |

---

## 3. Revision Audit Trail & Provenance

Every interactive action generates an immutable `MaskRevision` data contract:

```json
{
  "revision_id": "rev_b4a1c89f2d1e",
  "parent_revision_id": "rev_9c8b7a6d5e4f",
  "operation": "brush_add",
  "parameters": {
    "center": [112, 112],
    "radius": 15,
    "mode": "add"
  },
  "timestamp": "2026-11-26T17:15:00Z",
  "description": "Add brush stroke at (112, 112) radius 15px",
  "mask_uri": "artifacts/phase01c3/flashlight/revisions/rev_b4a1c89f2d1e.png"
}
```

This guarantees reproducible evidence provenance across all manual human corrections.
