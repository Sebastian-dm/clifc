from __future__ import annotations

from dataclasses import dataclass, field

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.guid

ON_CONFLICT_CHOICES = ("skip", "overwrite")


@dataclass
class PropagateStats:
    assemblies: int = 0
    parts_touched: int = 0
    psets_assigned: int = 0
    skipped_conflict: int = 0
    skipped_non_object: int = 0
    missing_psets: list[str] = field(default_factory=list)
    details: list[str] = field(default_factory=list)


def _label(entity) -> str:
    return f"{entity.is_a()} '{getattr(entity, 'Name', None) or ''}' ({entity.GlobalId})"


class PropagateService:
    """Assigns psets of an IfcRelAggregates relating object to its aggregated parts."""

    def __init__(
        self,
        psets: set[str] | None = None,
        recursive: bool = True,
        on_conflict: str = "skip",
        include_quantities: bool = False,
        dry_run: bool = False,
    ):
        if on_conflict not in ON_CONFLICT_CHOICES:
            raise ValueError(f"on_conflict must be one of {ON_CONFLICT_CHOICES}, got '{on_conflict}'")
        self.psets = set(psets) if psets else None
        self.recursive = recursive
        self.on_conflict = on_conflict
        self.include_quantities = include_quantities
        self.dry_run = dry_run

    def propagate_file(self, ifc: ifcopenshell.file) -> PropagateStats:
        stats = PropagateStats()
        rels = list(ifc.by_type("IfcRelAggregates"))
        assemblies = self._ordered_assemblies(rels)
        snapshot = {a.id(): self._source_psets(a) for a in assemblies}
        seen_names: set[str] = set()

        for assembly in assemblies:
            source = self._source_psets(assembly) if self.recursive else snapshot[assembly.id()]
            seen_names.update(p.Name for p in source if p.Name)
            selected = [p for p in source if self.psets is None or p.Name in self.psets]
            if not selected:
                continue
            stats.assemblies += 1
            for rel in assembly.IsDecomposedBy or []:
                if not rel.is_a("IfcRelAggregates"):
                    continue
                for part in rel.RelatedObjects:
                    self._assign(ifc, part, selected, stats)

        if self.psets:
            stats.missing_psets = sorted(self.psets - seen_names)
        return stats

    def _source_psets(self, obj) -> list:
        if not obj.is_a("IfcObject"):
            return []
        return self._direct_psets(obj, self.include_quantities)

    @staticmethod
    def _direct_psets(obj, include_quantities: bool) -> list:
        found = []
        for rel in getattr(obj, "IsDefinedBy", None) or []:
            if not rel.is_a("IfcRelDefinesByProperties"):
                continue
            pset = rel.RelatingPropertyDefinition
            if pset.is_a("IfcPropertySet") or (include_quantities and pset.is_a("IfcElementQuantity")):
                found.append(pset)
        return found

    def _ordered_assemblies(self, rels) -> list:
        """Relating objects of IfcRelAggregates, outermost first (cycle safe)."""
        parent: dict[int, object] = {}
        assemblies: dict[int, object] = {}
        for rel in rels:
            assemblies[rel.RelatingObject.id()] = rel.RelatingObject
            for part in rel.RelatedObjects:
                parent[part.id()] = rel.RelatingObject

        def depth(entity) -> int:
            seen = {entity.id()}
            d = 0
            while entity.id() in parent:
                entity = parent[entity.id()]
                if entity.id() in seen:
                    break
                seen.add(entity.id())
                d += 1
            return d

        return sorted(assemblies.values(), key=depth)

    def _assign(self, ifc, part, psets, stats: PropagateStats) -> None:
        if not part.is_a("IfcObject"):
            stats.skipped_non_object += 1
            return
        existing = {p.Name: p for p in self._direct_psets(part, True)}
        touched = False
        for pset in psets:
            current = existing.get(pset.Name)
            if current is not None and current.id() == pset.id():
                continue
            if current is not None:
                if self.on_conflict == "skip":
                    stats.skipped_conflict += 1
                    stats.details.append(f"{_label(part)}: kept own '{pset.Name}'")
                    continue
                if not self.dry_run:
                    ifcopenshell.api.run("pset.remove_pset", ifc, product=part, pset=current)
            if not self.dry_run:
                self._add_to_relationship(ifc, part, pset)
            stats.psets_assigned += 1
            touched = True
            stats.details.append(f"{_label(part)}: assigned '{pset.Name}'")
        if touched:
            stats.parts_touched += 1

    @staticmethod
    def _add_to_relationship(ifc, part, pset) -> None:
        rels = [r for r in pset.DefinesOccurrence or [] if r.is_a("IfcRelDefinesByProperties")]
        if rels:
            rel = rels[0]
            rel.RelatedObjects = list(rel.RelatedObjects) + [part]
            return
        ifc.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=ifc.by_type("IfcOwnerHistory")[0] if ifc.schema == "IFC2X3" else None,
            RelatedObjects=[part],
            RelatingPropertyDefinition=pset,
        )
