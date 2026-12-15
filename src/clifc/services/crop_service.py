from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.geom
import ifcopenshell.util.element
import numpy as np
from ifcopenshell.file import file as IfcFile
from tqdm import tqdm

from clifc.helpers.placement import length_unit_scale, placement_world_xy
from clifc.services.crop_regions import Region, box_of

INCLUDE_MODES = ("touching", "inside")
FOOTPRINT_MODES = ("bounds", "vertex")
MAX_DEBUG_ENTRIES = 10


@dataclass
class CropStats:
    scanned: int = 0
    kept: int = 0
    removed: int = 0
    placement_fallback: int = 0
    undetermined: int = 0
    empty_assemblies_removed: int = 0
    debug: list = field(default_factory=list)


class CropService:
    def get_project_offset(self, ifc):
        for ctx in ifc.by_type("IfcGeometricRepresentationContext"):
            operations = getattr(ctx, "HasCoordinateOperation", None)
            if operations and operations[0].is_a("IfcMapConversion"):
                conversion = operations[0]
                return float(conversion.Eastings or 0.0), float(conversion.Northings or 0.0)
        return 0.0, 0.0

    def element_xy_points(self, shape, offset) -> np.ndarray:
        verts = np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3)
        return verts[:, :2] + np.asarray(offset)

    def keep_by_footprint(self, points, region: Region, include: str, footprint: str) -> bool:
        if footprint == "vertex":
            mask = region.point_mask(points)
            return bool(mask.all() if include == "inside" else mask.any())
        bounds = box_of(points)
        return region.contains_box(bounds) if include == "inside" else region.touches_box(bounds)

    def is_kept(self, product, region, include, footprint, settings, offset, unit_scale, stats) -> bool:
        guid = getattr(product, "GlobalId", None)
        try:
            points = self.element_xy_points(ifcopenshell.geom.create_shape(settings, product), offset)
        except (RuntimeError, ValueError):
            points = np.empty((0, 2))

        if len(points):
            kept = self.keep_by_footprint(points, region, include, footprint)
            self.record(stats, {"guid": guid, "type": product.is_a(), "method": "geometry", "kept": kept})
            return kept

        xy = placement_world_xy(product, unit_scale)
        if xy is not None:
            stats.placement_fallback += 1
            point = np.array([[xy[0] + offset[0], xy[1] + offset[1]]])
            kept = bool(region.point_mask(point)[0])
            self.record(stats, {"guid": guid, "type": product.is_a(), "method": "placement", "kept": kept})
            return kept

        stats.undetermined += 1
        self.record(stats, {"guid": guid, "type": product.is_a(), "method": "none", "kept": False})
        return False

    def record(self, stats, entry):
        if len(stats.debug) < MAX_DEBUG_ENTRIES:
            stats.debug.append(entry)

    def remove_empty_assemblies(self, ifc, assembly_ids) -> int:
        removed = 0
        changed = True
        while changed:
            changed = False
            for step_id in list(assembly_ids):
                try:
                    assembly = ifc.by_id(step_id)
                except RuntimeError:
                    assembly_ids.discard(step_id)
                    continue
                if not ifcopenshell.util.element.get_parts(assembly):
                    ifcopenshell.api.root.remove_product(ifc, product=assembly)
                    assembly_ids.discard(step_id)
                    removed += 1
                    changed = True
        return removed

    def default_output(self, input_file) -> str:
        path = Path(input_file)
        return str(path.with_name(f"{path.stem}_cropped{path.suffix}"))

    def crop_file(
        self,
        input_file: str,
        region: Region,
        output_file: Optional[str] = None,
        include: str = "touching",
        footprint: str = "bounds",
        verbose: bool = False,
    ) -> CropStats:
        if output_file is None:
            output_file = self.default_output(input_file)

        ifc = ifcopenshell.open(input_file)
        if not isinstance(ifc, IfcFile):
            raise TypeError("Expected an IFC file model")

        offset = self.get_project_offset(ifc)
        unit_scale = length_unit_scale(ifc)
        settings = ifcopenshell.geom.settings()
        settings.set(settings.USE_WORLD_COORDS, True)

        products = [
            e
            for e in ifc.by_type("IfcProduct")
            if getattr(e, "Representation", None) or (e.is_a("IfcElement") and e.ObjectPlacement is not None)
        ]
        # Elements with parts are not judged themselves: their parts are, and an assembly goes when none are left.
        assembly_ids = {
            e.id() for e in ifc.by_type("IfcElement") if ifcopenshell.util.element.get_parts(e)
        }
        candidates = [p for p in products if p.id() not in assembly_ids]

        stats = CropStats(scanned=len(candidates))
        to_remove = []
        for product in tqdm(candidates, desc="Filtering products"):
            if self.is_kept(product, region, include, footprint, settings, offset, unit_scale, stats):
                stats.kept += 1
            else:
                to_remove.append(product.id())

        for step_id in to_remove:
            try:
                product = ifc.by_id(step_id)
            except RuntimeError:  # already removed together with its host
                continue
            ifcopenshell.api.root.remove_product(ifc, product=product)
            stats.removed += 1

        stats.empty_assemblies_removed = self.remove_empty_assemblies(ifc, assembly_ids)
        ifc.write(output_file)
        self.report(stats, region, include, footprint, verbose)
        return stats

    def report(self, stats, region, include, footprint, verbose):
        print(f"Crop region: {region.describe()} (include: {include}, footprint: {footprint})")
        if verbose:
            print("\nFirst up to 10 debug entries:")
            for entry in stats.debug:
                print(entry)
            print()
        print(f"Products scanned: {stats.scanned}")
        print(f"Elements kept inside boundary: {stats.kept}")
        print(f"Elements deleted outside boundary: {stats.removed}")
        if stats.empty_assemblies_removed:
            print(f"Empty assemblies deleted: {stats.empty_assemblies_removed}")
        if stats.placement_fallback:
            print(f"Warning: {stats.placement_fallback} element(s) had no usable geometry; judged by placement point.")
        if stats.undetermined:
            print(f"Warning: {stats.undetermined} element(s) had neither geometry nor placement and were removed.")
