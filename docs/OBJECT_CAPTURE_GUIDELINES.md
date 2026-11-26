# ObjectForge AI — Object Capture Guidelines & Playbook
## Concrete Exemplars, Component Checklists, and Good vs. Bad Photographic Evidence

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Photogrammetry QA & Computer Vision Engineering Team  

---

## 1. Tactical Flashlight & Handheld Tool Playbook

```
                         TOP VIEW (45° Incline Ring)
                                    \   /
                                     \ /
[ FRONT LENS ] ====[ BARREL / KNURLED GRIP ]====[ SWITCH ]====[ TAIL CAP ]
      |                                                            |
(Axis Shot)                                                   (Rear Shot)
                                     / \
                                    /   \
                        SIDE VIEW (Horizontal Eye-Level Ring)
```

### Component Checklist
1. **Front Optical Lens & Bezel:**
   - *Directive:* Position camera directly along the central optical axis, 30 cm away. Ensure lighting enters from the side to illuminate the reflector without lens glare.
   - *Good Example:* Bezel ridges and emitter chips are clearly resolved with diffuse illumination.
   - *Bad Example:* Direct camera flash reflecting off glass, washing out interior details.
2. **Cylindrical Barrel & Knurling:**
   - *Directive:* Take 16–24 overlapping photos in a continuous 360° circle at horizontal table level.
   - *Good Example:* Constant distance (~40 cm); adjacent photos overlap by 70%.
   - *Bad Example:* Moving or rotating the flashlight on the table instead of walking the camera around it.
3. **Power Button / Switch:**
   - *Directive:* Take 2–3 close-up oblique shots focusing on the button collar and rubber switch cap.
4. **Tail Cap & Lanyard Loop:**
   - *Directive:* Capture an axial view directly facing the tail cap, plus an oblique angle showing the lanyard pass-through hole.

---

## 2. Chairs & Furniture Playbook

### Component Checklist
1. **Seat Cushion & Backrest:**
   - *Directive:* 360° ring at standing eye-level looking downward at 45°.
2. **Chair Legs & Feet:**
   - *Directive:* 360° ring at knee/floor level looking straight at the leg joints and foot pads.
3. **Underside & Cross-Bracing:**
   - *Directive:* Crouch low or place camera on floor looking upward at 30° toward the underside frame. If feasible, invert the chair and photograph underside separately.
   - *Good Example:* Textured flooring under chair provides rich feature points for camera tracking.
   - *Bad Example:* Chair placed on smooth, featureless white tiled floor with specular reflections.

---

## 3. Universal Good vs. Bad Evidence Catalog

| Capture Attribute | Ideal Photogrammetric Practice (GOOD) | Destructive Common Mistake (BAD) | Algorithmic Impact if Violated |
| :--- | :--- | :--- | :--- |
| **Motion Stability** | Fast shutter speed ($\ge 1/125 \text{ s}$), steady grip or tripod | Slow shutter, walking quickly, motion blur | Feature detector fails to find sharp keypoints; dropped cameras |
| **Exposure & Highlights** | Uniform exposure, all details preserved in shadows and highlights | Blown-out white specular highlights from direct sunlight | Descriptors mismatch across views due to moving highlights |
| **Scene Consistency** | Static scene; camera orbits around the stationary object | User spins or rotates the object on a lazy susan with fixed background | SfM triangulation fails; background points conflict with object |
| **Camera Distance** | Consistent framing; object occupies 70–85% of image frame | Object is tiny (20% of frame) or cropped out at borders | Wasted pixel resolution; edge clipping prevents complete mesh |
| **Focal Length & Focus** | Fixed focal length (no zooming), locked focus or deep depth of field | Constantly zooming in and out with autofocus hunting | Camera intrinsics vary wildly, causing bundle adjustment divergence |

---

## 4. Remedying Challenging Surfaces

1. **Featureless Monochromatic Surfaces (e.g. solid white plastic):**
   - *Problem:* SIFT/ORB feature extractors cannot find corners or texture gradients on uniform surfaces.
   - *Remedy:* Place contrasting sticky notes or laser-projected dot grid on the surface during capture, or sprinkle removable chalk dust.
2. **High Specular Reflection (e.g. polished chrome or glossy paint):**
   - *Problem:* Highlights move across the surface as the camera moves, violating the Lambertian assumption.
   - *Remedy:* Use cross-polarization filters on camera and lights, or spray with temporary 3D scanning spray (sublimating cyclododecane).
3. **Transparent Glass or Clear Acrylic:**
   - *Problem:* Rays pass through; points triangulate on the table behind the glass rather than on the surface.
   - *Remedy:* Apply temporary washable dulling spray or liquid chalk.
