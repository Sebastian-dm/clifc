"""Extract a minimal IFC test case from a real model.

Keeps the given elements, their aggregate/spatial ancestors, their openings and (optionally)
their descendants; everything else is removed. Intended for turning a problem seen in a real
model into a small committable fixture (see docs/specs/01a-test-scenarios.md).

Usage:
    python scripts/extract_case.py model.ifc --guids GUID1,GUID2 -o tests/data/cases/S-ASM-1.ifc
        [--depth N] [--anonymize]

--depth N       also keep N levels of aggregated children (default 0; -1 = all levels)
--anonymize     replace names/descriptions of products and the project and clear file header
                author/organization. Property VALUES are kept (rules depend on them), so review
                the output before committing it.
"""
from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable
from pathlib import Path

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.element as element_util


def _descendants(element, depth: int) -> Iterable:
    if depth == 0:
        return
    for part in element_util.get_parts(element) or []:
        yield part
        yield from _descendants(part, depth - 1 if depth > 0 else -1)


def _ancestors(element) -> Iterable:
    current = element
    while current is not None:
        parent = element_util.get_aggregate(current) or element_util.get_container(current)
        if parent is None:
            return
        yield parent
        current = parent


def collect_keep_ids(model, guids: Iterable[str], depth: int = 0) -> set[int]:
    keep: set[int] = set()
    for guid in guids:
        try:
            element = model.by_guid(guid)
        except RuntimeError:
            raise SystemExit(f"GlobalId not found in model: {guid}")
        group = [element, *_descendants(element, depth)]
        for item in group:
            keep.add(item.id())
            for rel in getattr(item, "HasOpenings", None) or []:
                keep.add(rel.RelatedOpeningElement.id())
            keep.update(a.id() for a in _ancestors(item))
    return keep


def extract(source: str, guids: Iterable[str], output: str, depth: int = 0, anonymize: bool = False) -> int:
    model = ifcopenshell.open(source)
    keep = collect_keep_ids(model, guids, depth)

    for product in list(model.by_type("IfcProduct")):
        if product.id() not in keep:
            ifcopenshell.api.run("root.remove_product", model, product=product)

    for type_object in list(model.by_type("IfcTypeObject")):
        if not element_util.get_types(type_object):
            ifcopenshell.api.run("root.remove_product", model, product=type_object)

    if anonymize:
        _anonymize(model)

    Path(output).parent.mkdir(parents=True, exist_ok=True)
    model.write(output)
    return len(model.by_type("IfcProduct"))


def _anonymize(model) -> None:
    for index, entity in enumerate([*model.by_type("IfcProject"), *model.by_type("IfcProduct")]):
        entity.Name = f"{entity.is_a()}-{index}"
        for attribute in ("Description", "LongName", "ObjectType"):
            if hasattr(entity, attribute):
                setattr(entity, attribute, None)
    try:
        header = model.wrapped_data.header
        header.file_name.author = ("anonymous",)
        header.file_name.organization = ("anonymous",)
    except (AttributeError, RuntimeError):  # header API differs between ifcopenshell versions
        pass


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source")
    parser.add_argument("--guids", required=True, help="comma-separated GlobalIds to keep")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--depth", type=int, default=0)
    parser.add_argument("--anonymize", action="store_true")
    args = parser.parse_args(argv)
    count = extract(args.source, [g.strip() for g in args.guids.split(",") if g.strip()], args.output, args.depth, args.anonymize)
    print(f"Wrote {args.output} with {count} product(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
