import sys
from pathlib import Path

import click
import ifcopenshell
from rich import print
from tqdm import tqdm

from clifc.helpers.directory import DirectoryHelper
from clifc.services.propagate_service import ON_CONFLICT_CHOICES, PropagateService


def _split_names(ctx, param, values) -> set[str] | None:
    names = {n.strip() for v in values for n in v.split(",") if n.strip()}
    return names or None


@click.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("-o", "--output_file", default=None, type=click.Path(dir_okay=False), help="Output file (single-file input only). Default: <stem>_propagated.ifc")
@click.option("--pset", "psets", multiple=True, callback=_split_names, help="Pset name to propagate; repeatable or comma-separated. Default: all psets on the aggregating object")
@click.option("--recursive/--no-recursive", default=True, show_default=True, help="Pass psets on through nested aggregation")
@click.option("--on-conflict", type=click.Choice(ON_CONFLICT_CHOICES), default="skip", show_default=True, help="When a part already has a pset with the same name")
@click.option("--include-quantities", is_flag=True, default=False, help="Also propagate IfcElementQuantity sets")
@click.option("--dry-run", is_flag=True, default=False, help="Report changes without writing files")
@click.option("-v", "--verbose", is_flag=True, default=False, help="Show per-part details")
def propagate(input_path, output_file, psets, recursive, on_conflict, include_quantities, dry_run, verbose):
    """Assign psets of IfcRelAggregates parents to the objects they aggregate."""
    ifc_paths = DirectoryHelper().collect_ifc_file_paths([input_path])
    if not ifc_paths:
        print("[red]Error: No .ifc files found in the specified path.[/red]")
        sys.exit(1)
    if output_file and Path(input_path).is_dir():
        raise click.UsageError("-o/--output_file can only be used with a single input file.")

    service = PropagateService(
        psets=psets,
        recursive=recursive,
        on_conflict=on_conflict,
        include_quantities=include_quantities,
        dry_run=dry_run,
    )
    for path in tqdm(ifc_paths, disable=len(ifc_paths) < 2, unit="file"):
        try:
            ifc = ifcopenshell.open(path)
            stats = service.propagate_file(ifc)
        except Exception as e:
            print(f"[red]Error: propagate failed for {path}: {e}[/red]")
            sys.exit(3)

        print(
            f"{path}: {stats.assemblies} assembl(y/ies), {stats.parts_touched} part(s) updated, "
            f"{stats.psets_assigned} pset(s) assigned, {stats.skipped_conflict} skipped (conflict)"
        )
        if stats.missing_psets:
            print(f"[yellow]Warning: pset(s) not found on any aggregating object: {', '.join(stats.missing_psets)}[/yellow]")
        if verbose:
            for line in stats.details:
                print(f"  {line}")
            if stats.skipped_non_object:
                print(f"  {stats.skipped_non_object} non-object part(s) skipped")

        if dry_run:
            continue
        target = Path(output_file) if output_file else Path(path).with_name(f"{Path(path).stem}_propagated.ifc")
        ifc.write(str(target))
        print(f"Wrote: {target}")
