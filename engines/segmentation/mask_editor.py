"""
engines/segmentation/mask_editor.py

Interactive mask editor and revision management engine.
Maintains an immutable undo/redo history stack, supports brush strokes, polygon inclusion/exclusion,
hole filling, noise filtering, and records full audit trail provenance via MaskRevision contracts.
"""

import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import cv2
import numpy as np

from packages.contracts.enums import MaskOperationType
from packages.contracts.models import MaskRevision
from engines.segmentation.mask_processor import MaskProcessor


class MaskEditor:
    """
    Manages interactive corrections, manual refinement, and undo/redo operations on segmentation masks.
    """

    def __init__(
        self,
        initial_mask: np.ndarray,
        cache_dir: Optional[Path] = None,
        max_history: int = 50,
    ):
        self.cache_dir = cache_dir or Path("artifacts/phase01c3/revisions")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_history = max_history

        # Undo/Redo stacks: store (mask_array, MaskRevision)
        self._undo_stack: List[Tuple[np.ndarray, MaskRevision]] = []
        self._redo_stack: List[Tuple[np.ndarray, MaskRevision]] = []

        # Initialize with baseline revision
        base_binary = MaskProcessor.ensure_binary(initial_mask)
        init_rev = self._create_revision(
            base_binary,
            operation=MaskOperationType.INITIAL_PREDICTION,
            description="Initial automated segmentation prediction",
            parent_id=None,
        )
        self._undo_stack.append((base_binary, init_rev))

    @property
    def current_mask(self) -> np.ndarray:
        return self._undo_stack[-1][0].copy()

    @property
    def current_revision(self) -> MaskRevision:
        return self._undo_stack[-1][1]

    @property
    def revisions(self) -> List[MaskRevision]:
        return [rev for _, rev in self._undo_stack]

    def can_undo(self) -> bool:
        return len(self._undo_stack) > 1

    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    def undo(self) -> Optional[MaskRevision]:
        if not self.can_undo():
            return None

        # Pop from undo, push to redo
        item = self._undo_stack.pop()
        self._redo_stack.append(item)
        return self.current_revision

    def redo(self) -> Optional[MaskRevision]:
        if not self.can_redo():
            return None

        # Pop from redo, push to undo
        item = self._redo_stack.pop()
        self._undo_stack.append(item)
        return self.current_revision

    def apply_brush(
        self,
        center_px: Tuple[int, int],
        radius_px: int,
        mode: str = "add",
    ) -> MaskRevision:
        """
        Applies a circular brush stroke at pixel (y, x).
        mode: 'add' (foreground) or 'remove' (background eraser).
        """
        curr = self.current_mask
        h, w = curr.shape[:2]
        py, px = center_px

        brush = np.zeros((h, w), dtype=np.uint8)
        cv2.circle(brush, (px, py), max(1, radius_px), 255, -1)

        if mode.lower() == "add":
            new_mask = MaskProcessor.union(curr, brush)
            op = MaskOperationType.ADD_REGION
            desc = f"Add brush stroke at ({px}, {py}) radius {radius_px}px"
        else:
            new_mask = MaskProcessor.subtract(curr, brush)
            op = MaskOperationType.REMOVE_REGION
            desc = f"Erase brush stroke at ({px}, {py}) radius {radius_px}px"

        return self._push_change(new_mask, op, desc, {"center": [py, px], "radius": radius_px, "mode": mode})

    def apply_polygon(
        self,
        polygon_points: List[Tuple[int, int]],
        mode: str = "add",
    ) -> MaskRevision:
        """
        Applies a polygon region (list of (y, x) pixel vertices).
        mode: 'add' (foreground) or 'remove' (background eraser).
        """
        curr = self.current_mask
        h, w = curr.shape[:2]

        pts = np.array([[px, py] for py, px in polygon_points], dtype=np.int32)
        poly_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.fillPoly(poly_mask, [pts], 255)

        if mode.lower() == "add":
            new_mask = MaskProcessor.union(curr, poly_mask)
            op = MaskOperationType.ADD_REGION
            desc = f"Add polygon region ({len(polygon_points)} vertices)"
        else:
            new_mask = MaskProcessor.subtract(curr, poly_mask)
            op = MaskOperationType.REMOVE_REGION
            desc = f"Erase polygon region ({len(polygon_points)} vertices)"

        return self._push_change(new_mask, op, desc, {"num_vertices": len(polygon_points), "mode": mode})

    def fill_holes(self, max_hole_area: Optional[int] = None) -> MaskRevision:
        curr = self.current_mask
        new_mask = MaskProcessor.fill_holes(curr, max_hole_area=max_hole_area)
        desc = "Fill internal mask holes" if max_hole_area is None else f"Fill holes <= {max_hole_area}px"
        return self._push_change(new_mask, MaskOperationType.HOLE_FILL, desc, {"max_hole_area": max_hole_area})

    def filter_noise(self, min_component_area_px: int = 50) -> MaskRevision:
        curr = self.current_mask
        num_labels, labels, stats = MaskProcessor.get_connected_components(curr)

        filtered = np.zeros_like(curr)
        for i in range(1, num_labels):
            if stats[i, cv2.CC_STAT_AREA] >= min_component_area_px:
                filtered[labels == i] = 255

        desc = f"Filter noise components < {min_component_area_px}px"
        return self._push_change(filtered, MaskOperationType.NOISE_FILTER, desc, {"min_area": min_component_area_px})

    def reset_to_initial(self) -> MaskRevision:
        base_mask, base_rev = self._undo_stack[0]
        return self._push_change(base_mask.copy(), MaskOperationType.RESET, "Reset to initial prediction", {})

    def _push_change(
        self,
        new_mask: np.ndarray,
        op: MaskOperationType,
        desc: str,
        params: Dict[str, Any],
    ) -> MaskRevision:
        parent_id = self.current_revision.revision_id
        rev = self._create_revision(new_mask, op, desc, parent_id, params)

        self._undo_stack.append((new_mask, rev))
        self._redo_stack.clear()

        # Enforce history bound
        if len(self._undo_stack) > self.max_history:
            self._undo_stack.pop(0)

        return rev

    def _create_revision(
        self,
        mask: np.ndarray,
        operation: MaskOperationType,
        description: str,
        parent_id: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> MaskRevision:
        rev_id = f"rev_{uuid.uuid4().hex[:12]}"
        save_path = self.cache_dir / f"{rev_id}.png"
        cv2.imwrite(str(save_path), mask)

        return MaskRevision(
            revision_id=rev_id,
            parent_revision_id=parent_id,
            operation=operation,
            parameters=parameters or {},
            timestamp=datetime.utcnow(),
            description=description,
            mask_uri=str(save_path.as_posix()),
        )
