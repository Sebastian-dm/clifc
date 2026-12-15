import csv
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

import ifcopenshell
import yaml
from ifcopenshell.util.element import get_aggregate, get_psets
from jinja2 import Environment, FileSystemLoader, select_autoescape
from jsonschema import ValidationError, validate
from rich.progress import track

from clifc._version import __version__

DEFAULT_INHERIT: Tuple[str, ...] = ("type",)
CSV_FIELDS = [
    "file", "rule", "ruleTitle", "entity", "globalId", "name", "layer",
    "path", "property", "expected", "actual", "severity",
]
FAIL_ON_CHOICES = ("violation", "warning", "never")

Row = Dict[str, Any]


class RulesValidationError(Exception):
    """The rules file cannot be read or does not conform to the rules schema."""


class PropCheckService:

    def __init__(self, ifcFilePaths: Sequence[str], rulesPath: str, schemaPath, templatePath,
                 outputPath: Optional[str] = None,
                 outputCsv: bool = False,
                 includePassingRows: bool = False,
                 verbose: bool = False,
                 failOn: str = "violation"):
        if failOn not in FAIL_ON_CHOICES:
            raise ValueError(f"failOn must be one of {FAIL_ON_CHOICES}, got {failOn!r}")
        self.ifcFilePaths = list(ifcFilePaths)
        self.schemaPath = str(schemaPath)
        self.templatePath = Path(str(templatePath))
        self.outputPath = outputPath
        self.outputCsv = outputCsv
        self.includePassingRows = includePassingRows
        self.verbose = verbose
        self.failOn = failOn

        self.rules = self.load_rules(rulesPath)
        self.validate_rules()
        self.defaults: Dict[str, Any] = self.rules.get("defaults", {})
        try:
            self.rules["_hash"] = self.hash_file(rulesPath)
        except OSError:
            self.rules["_hash"] = ""

    # ---- loading ---------------------------------------------------------------------------

    def load_rules(self, path: str) -> Dict[str, Any]:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise RulesValidationError(f"Rules file '{path}' is not valid YAML: {e}") from e

    def load_schema(self, path: str) -> Dict[str, Any]:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def validate_rules(self) -> None:
        try:
            schema = self.load_schema(self.schemaPath)
        except FileNotFoundError:
            print(f"Schema file '{self.schemaPath}' not found; skipping validation.")
            schema = None
        if schema is not None:
            try:
                validate(instance=self.rules, schema=schema)
            except ValidationError as e:
                raise RulesValidationError(f"Rules file does not conform to schema:\n{e}") from e
        if not isinstance(self.rules, dict):
            raise RulesValidationError("Rules file must contain a mapping at the top level.")

    def hash_file(self, path: str) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()[:12]

    # ---- property resolution ---------------------------------------------------------------

    def normalize_value(self, val: Any) -> Optional[str]:
        if val is None:
            return None
        if isinstance(val, (bool, int, float)):
            return str(val)
        return str(val).strip()

    def _lookup(self, psets: Dict[str, Dict[str, Any]], pset_name: str, prop_name: str,
                case_sensitive: bool) -> Optional[str]:
        if case_sensitive:
            return self.normalize_value((psets.get(pset_name) or {}).get(prop_name))
        pset_key = next((k for k in psets if k.lower() == pset_name.lower()), None)
        if pset_key is None:
            return None
        props = psets.get(pset_key) or {}
        prop_key = next((k for k in props if k.lower() == prop_name.lower()), None)
        return self.normalize_value(props.get(prop_key)) if prop_key else None

    def resolve_property(self, elem, prop_path: str, case_sensitive: bool,
                         inherit: Iterable[str] = DEFAULT_INHERIT) -> Optional[str]:
        """Resolve a 'Pset.Prop' or '#attr:Name' path.

        `inherit` selects where values may come from: 'type' (the element's type object) and
        'parent' (aggregate parents, nearest first). Each level's own value wins over its type's.
        """
        if prop_path.startswith("#attr:"):
            return self.normalize_value(getattr(elem, prop_path.split(":", 1)[1], None))
        if "." not in prop_path:
            return None
        inherit = tuple(inherit)
        pset_name, prop_name = prop_path.split(".", 1)
        use_type = "type" in inherit
        level, seen = elem, set()
        while level is not None and level.id() not in seen:
            seen.add(level.id())
            psets = get_psets(level, psets_only=False, should_inherit=use_type) or {}
            value = self._lookup(psets, pset_name, prop_name, case_sensitive)
            if value is not None or "parent" not in inherit:
                return value
            level = get_aggregate(level) if hasattr(level, "Decomposes") else None
        return None

    def matches_entity_filters(self, elem, filters: List[Dict[str, List[str]]], case_sensitive: bool,
                               inherit: Iterable[str] = DEFAULT_INHERIT) -> bool:
        if not filters:
            return True
        for filter_group in filters:
            match = True
            for key, allowed_vals in filter_group.items():
                actual_val = self.resolve_property(elem, key, case_sensitive, inherit)
                if actual_val is None:
                    match = False
                    break
                if not case_sensitive:
                    actual_val = actual_val.lower()
                    allowed_vals = [v.lower() for v in allowed_vals]
                if actual_val not in allowed_vals:
                    match = False
                    break
            if match:
                return True
        return False

    def check_value(self, val: Optional[str], chk: Dict[str, Any], missing_policy: str) -> Optional[str]:
        if chk.get("required") and (val is None or val == ""):
            return "warn" if missing_policy == "warn" else "fail" if missing_policy == "fail" else None
        if "allowedValues" in chk and (val is None or val not in chk["allowedValues"]):
            return "fail"
        if "pattern" in chk:
            try:
                if val is None or re.fullmatch(chk["pattern"], val) is None:
                    return "fail"
            except re.error:
                return "fail"
        return None

    @staticmethod
    def element_layers(elem, layer_index: Dict[int, List[str]]) -> str:
        """Presentation layer names for an element, via a per-file index of IfcPresentationLayerAssignment."""
        representation = getattr(elem, "Representation", None)
        if not representation:
            return ""
        names: List[str] = []
        for shape in representation.Representations or []:
            names.extend(layer_index.get(shape.id(), []))
            for item in shape.Items or []:
                names.extend(layer_index.get(item.id(), []))
        return ", ".join(names)

    # ---- per-model / per-element checks ----------------------------------------------------

    @staticmethod
    def build_layer_index(model) -> Dict[int, List[str]]:
        layer_index: Dict[int, List[str]] = {}
        for la in model.by_type("IfcPresentationLayerAssignment"):
            if la.Name:
                for item in la.AssignedItems or []:
                    layer_index.setdefault(item.id(), []).append(la.Name)
        return layer_index

    def collect_elements(self, model, rule: Dict[str, Any], file_label: str) -> List[Any]:
        """Elements matching the rule's targetEntities (subtypes included), each element once."""
        seen: set = set()
        elems: List[Any] = []
        for entity in rule.get("targetEntities", []):
            try:
                found = model.by_type(entity) or []
            except RuntimeError:
                print(f"Warning: rule {rule['id']}: entity '{entity}' is not in the IFC schema of "
                      f"{file_label}; skipping it.")
                continue
            for elem in found:
                if elem.id() not in seen:
                    seen.add(elem.id())
                    elems.append(elem)
        return elems

    @staticmethod
    def is_ignored(elem, ignored_entities: Sequence[str]) -> bool:
        return any(elem.is_a(name) for name in ignored_entities)

    @staticmethod
    def expected_text(chk: Dict[str, Any]) -> str:
        if "pattern" in chk and "allowedValues" not in chk:
            return json.dumps(chk["pattern"], ensure_ascii=False)
        return json.dumps({k: chk[k] for k in ("allowedValues", "pattern") if k in chk}, ensure_ascii=False)

    @staticmethod
    def build_row(file_label: str, rule: Dict[str, Any], elem, layer_names: str, chk: Dict[str, Any],
                  actual: Optional[str], severity: str) -> Row:
        return {
            "file": file_label, "rule": rule["id"], "ruleTitle": rule["title"], "entity": elem.is_a(),
            "globalId": getattr(elem, "GlobalId", ""), "name": getattr(elem, "Name", ""),
            "layer": layer_names, "path": "", "property": chk["property"],
            "expected": PropCheckService.expected_text(chk), "actual": actual, "severity": severity,
        }

    def check_element(self, elem, rule: Dict[str, Any], file_label: str, layer_names: str) -> List[Row]:
        """One row (pass, warn or fail) per check in the rule."""
        case_sensitive = self.defaults.get("case_sensitive", False)
        missing_policy = self.defaults.get("when_missing_property", "fail")
        rows: List[Row] = []
        for chk in rule.get("checks", []):
            inherit = chk.get("inherit", self.defaults.get("inherit", DEFAULT_INHERIT))
            actual = self.resolve_property(elem, chk["property"], case_sensitive, inherit)
            severity = self.check_value(actual, chk, missing_policy) or "pass"
            rows.append(self.build_row(file_label, rule, elem, layer_names, chk, actual, severity))
        return rows

    def check_model(self, model, file_label: str, progress_label: str) -> Iterator[List[Row]]:
        """Yield the rows of each checked element (one list per element)."""
        case_sensitive = self.defaults.get("case_sensitive", False)
        filter_inherit = self.defaults.get("inherit", DEFAULT_INHERIT)
        ignored = self.defaults.get("ignoredEntities", [])
        layer_index = self.build_layer_index(model)
        for rule in self.rules.get("rules", []):
            filters = rule.get("targetEntityProperties", [])
            elems = self.collect_elements(model, rule, file_label)
            for elem in track(elems, description=f"{progress_label} • {rule['id']}"):
                if self.is_ignored(elem, ignored):
                    continue
                if not self.matches_entity_filters(elem, filters, case_sensitive, filter_inherit):
                    continue
                yield self.check_element(elem, rule, file_label, self.element_layers(elem, layer_index))

    # ---- reporting -------------------------------------------------------------------------

    def file_labels(self) -> Dict[str, str]:
        """Label per input path: the file name, or a path relative to the common folder on name clashes."""
        names = [Path(p).name for p in self.ifcFilePaths]
        if len(set(names)) == len(names):
            return dict(zip(self.ifcFilePaths, names))
        root = os.path.commonpath([os.path.dirname(os.path.abspath(p)) for p in self.ifcFilePaths])
        return {p: os.path.relpath(os.path.abspath(p), root) for p in self.ifcFilePaths}

    def output_dir(self) -> str:
        if self.outputPath:
            return self.outputPath
        if len(self.ifcFilePaths) == 1:
            return os.path.dirname(self.ifcFilePaths[0]) or "."
        return "."

    def report_name(self) -> str:
        return Path(self.ifcFilePaths[0]).stem if len(self.ifcFilePaths) == 1 else "propcheck_report"

    @staticmethod
    def build_summary(file_count: int, objects_checked: int, passes: int, rows: List[Row]) -> Dict[str, int]:
        return {
            "files": file_count,
            "objects_checked": objects_checked,
            "violations": sum(1 for r in rows if r["severity"] == "fail"),
            "warnings": sum(1 for r in rows if r["severity"] == "warn"),
            "passes": passes,
        }

    def write_csv(self, rows: List[Row], path: str) -> None:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as fcsv:
            writer = csv.DictWriter(fcsv, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for row in rows:
                if self.includePassingRows or row["severity"] != "pass":
                    writer.writerow(row)

    def write_html(self, path: str, summary: Dict[str, int], by_rule: Dict[str, Dict[str, Any]],
                   violations: List[Row], prop_values: Dict[str, Dict[str, Any]]) -> None:
        env = Environment(
            loader=FileSystemLoader(str(self.templatePath.parent)),
            autoescape=select_autoescape(["html", "xml", "j2"]),
        )
        meta = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tool_version": __version__,
            "rules_hash": self.rules.get("_hash", ""),
        }
        html = env.get_template(self.templatePath.name).render(
            summary=summary, by_rule=by_rule, violations=violations, meta=meta, prop_values=prop_values)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(html)

    def exit_code(self, summary: Dict[str, int]) -> int:
        if self.failOn == "never":
            return 0
        if summary["violations"] > 0:
            return 1
        if self.failOn == "warning" and summary["warnings"] > 0:
            return 1
        return 0

    # ---- entry point -----------------------------------------------------------------------

    def propcheck(self) -> int:
        rules = self.rules.get("rules", [])
        by_rule: Dict[str, Dict[str, Any]] = {
            rule["id"]: {"title": rule["title"], "checked": 0, "pass": 0, "warn": 0, "fail": 0} for rule in rules
        }
        pattern_props = {f"{rule['id']} {chk['property']}" for rule in rules
                         for chk in rule.get("checks", []) if "pattern" in chk}
        prop_values: Dict[str, Dict[str, Any]] = {}
        rows: List[Row] = []
        keep_passing = self.outputCsv and self.includePassingRows
        objects_checked = 0
        labels = self.file_labels()

        for fpath in self.ifcFilePaths:
            print(f"Processing file: {fpath}")
            try:
                model = ifcopenshell.open(fpath)
            except Exception as e:
                print(f"Failed to open {fpath}: {e}")
                continue

            for element_rows in self.check_model(model, labels[fpath], Path(fpath).name):
                objects_checked += 1
                for row in element_rows:
                    severity = row["severity"]
                    by_rule[row["rule"]]["checked"] += 1
                    by_rule[row["rule"]][severity] += 1
                    key = f"{row['rule']} {row['property']}"
                    values = prop_values.setdefault(key, {"pass": set(), "fail": set(), "has_pattern": False})
                    values["has_pattern"] = key in pattern_props
                    values["pass" if severity == "pass" else "fail"].add(row["actual"] or "")
                    if severity != "pass" or keep_passing:
                        rows.append(row)

        passes = sum(entry["pass"] for entry in by_rule.values())
        summary = self.build_summary(len(self.ifcFilePaths), objects_checked, passes, rows)

        base = os.path.join(self.output_dir(), self.report_name())
        if self.outputCsv:
            self.write_csv(rows, base + ".csv")
        self.write_html(base + ".html", summary, by_rule, [r for r in rows if r["severity"] != "pass"], prop_values)
        return self.exit_code(summary)
