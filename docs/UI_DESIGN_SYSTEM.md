# ObjectForge AI — UI Design System Specification
## Professional SaaS Design System, Design Tokens, Typography, and 3D Viewport Controls

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** UI/UX Design System & Frontend Architecture Team  

---

## 1. Design Philosophy

ObjectForge AI embodies a **dark-first, engineering-precision SaaS aesthetic** tailored for computer graphics artists, industrial engineers, and product creators. The visual language conveys:
- **Technical Rigor:** Monospace coordinates, crisp hairline borders, high-density data visualizations.
- **Cinematic Clarity:** Deep charcoal and zinc surfaces that allow 3D models and photographic evidence to take visual center stage without UI glare.
- **Responsive Fluidity:** Adaptive layouts seamlessly scaling from handheld mobile camera capture to multi-monitor desktop 3D workspaces.
- **Uncompromised Accessibility:** WCAG 2.1 AA certified contrast ratios across all semantic text and interactive controls.

---

## 2. Color Palette & Design Tokens

### 2.1 Dark Theme (Default)
| Token Name | Hex Code | HSL Representation | Semantic Usage |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#09090B` | `hsl(240, 10%, 3.9%)` | Global application background |
| `--bg-surface` | `#18181B` | `hsl(240, 5.9%, 10%)` | Cards, sidebars, modal surfaces, toolbars |
| `--bg-surface-elevated`| `#27272A` | `hsl(240, 5.2%, 16.5%)`| Dropdown menus, tooltips, active list items |
| `--border-subtle` | `#27272A` | `hsl(240, 5.2%, 16.5%)`| Card borders, grid dividers, inactive strokes |
| `--border-focus` | `#7C3AED` | `hsl(263, 70%, 58%)` | Active input outline, selected 3D bounding box |
| `--accent-primary` | `#7C3AED` | `hsl(263, 70%, 58%)` | Primary CTAs, active tab indicators, brand icon |
| `--accent-secondary` | `#06B6D4` | `hsl(189, 94%, 43%)` | Secondary metrics, feature highlights, point clouds |
| `--text-primary` | `#F4F4F5` | `hsl(240, 5.9%, 96.1%)`| Primary headings, body copy, active button text |
| `--text-secondary` | `#A1A1AA` | `hsl(240, 3.8%, 66.1%)`| Labels, helper descriptions, breadcrumbs |
| `--text-muted` | `#71717A` | `hsl(240, 5%, 46%)` | Disabled controls, metadata timestamps |
| `--status-success` | `#22C55E` | `hsl(142, 71%, 45%)` | Watertight geometry, completed jobs, valid EXIF |
| `--status-warning` | `#F59E0B` | `hsl(38, 92%, 50%)` | Motion blur detected, low overlap warning |
| `--status-error` | `#EF4444` | `hsl(0, 84%, 60%)` | Unregistered cameras, OOM failure, bad format |

### 2.2 Light Theme (Alternative)
| Token Name | Hex Code | Semantic Usage |
| :--- | :--- | :--- |
| `--bg-canvas` | `#FAFAFA` | Page background |
| `--bg-surface` | `#FFFFFF` | Cards, panels, headers |
| `--border-subtle` | `#E4E4E7` | Component outlines |
| `--text-primary` | `#09090B` | High-contrast copy |
| `--text-secondary` | `#52525B` | Subtitles, labels |

---

## 3. Typography Hierarchy

ObjectForge AI pairs **Inter** for clean, highly legible user interfaces with **Space Grotesk** for brand headers and technical readouts.

| Role | Font Family | Weight | Size (px / rem) | Line Height | Tracking |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Display 1** | Space Grotesk | Bold (700) | 48px / 3.0rem | 1.15 | -0.02em |
| **Display 2** | Space Grotesk | SemiBold (600)| 36px / 2.25rem | 1.20 | -0.015em |
| **Heading 1** | Space Grotesk | SemiBold (600)| 28px / 1.75rem | 1.25 | -0.01em |
| **Heading 2** | Inter | SemiBold (600)| 20px / 1.25rem | 1.30 | -0.005em |
| **Heading 3** | Inter | Medium (500) | 16px / 1.0rem | 1.40 | 0.0em |
| **Body (Default)** | Inter | Regular (400) | 14px / 0.875rem| 1.50 | 0.0em |
| **Body Small** | Inter | Regular (400) | 12px / 0.75rem | 1.45 | +0.01em |
| **Technical / Code**| JetBrains Mono| Regular (400) | 12px / 0.75rem | 1.40 | 0.0em |

---

## 4. Component Standards (shadcn/ui & Radix UI)

1. **Buttons:**
   - *Primary:* Solid `#7C3AED` with white text, 6px border radius, subtle hover scale (`scale-98`).
   - *Secondary:* Dark surface `#18181B` with `#27272A` border and `#F4F4F5` text.
   - *Ghost / Icon:* Transparent with hover background `#27272A`.
2. **Progress Indicators:**
   - Multi-phase segmented stepper indicating: Ingestion $\rightarrow$ Recognition $\rightarrow$ Quality Audit $\rightarrow$ Reconstruction $\rightarrow$ Viewport Ready.
   - Smooth animated fill with pulse glow effect during active GPU tensor computation.
3. **Evidence Upload Cards:**
   - Drag-and-drop zone with animated dashed border.
   - Thumbnail grid featuring sharpness badge (green/yellow/red), camera angle tag, and delete/re-order controls.

---

## 5. 3D Viewport Controls & Layout

The interactive 3D workspace occupies the primary center panel of the reconstruction review screen:

```
+-----------------------------------------------------------------------------+
| [ObjectForge AI]  Project: Flashlight Model         [Export GLB] [Settings] |
+------------------------------------+----------------------------------------+
| 3D VIEWPORT                        | INSPECTOR & METRICS                    |
|                                    |                                        |
|   +----------------------------+   | Geometry Breakdown:                    |
|   | [Shaded] [Wire] [Normals]  |   |   Vertices:       7,670                |
|   | [Front] [Top] [Side] [Iso] |   |   Faces:          15,340               |
|   +----------------------------+   |   Watertight:     YES (Solid Volume)   |
|                                    |   Extents:        67 x 92 x 38 mm      |
|              [ 3D MESH ]           |                                        |
|              (Interactive          | Provenance:                            |
|               Orbit / Zoom)        |   Observed:       78.5% [====----]     |
|                                    |   Estimated:      21.5% [==------]     |
|                                    |                                        |
|                                    | Post-Processing:                       |
|   +----------------------------+   |   Mesh Decimation:                     |
|   | Grid: ON  | Lighting: PBR  |   |   [==========o=======] 15,340 faces    |
|   +----------------------------+   |                                        |
+------------------------------------+----------------------------------------+
```

### Viewport Interaction Modes
- **Left Mouse Click + Drag:** Orbit camera around model center of mass.
- **Right Mouse Click + Drag (or Two-Finger Drag):** Pan camera laterally.
- **Mouse Scroll Wheel (or Pinch):** Dolly camera in/out with bounded limits.
- **Double Click on Geometry:** Focus and frame camera on clicked point.
- **Keybindings:** `1` (Front), `3` (Right Side), `7` (Top), `9` (Rear), `5` (Orthographic Toggle), `W` (Wireframe Toggle), `F` (Fit to Frame).
