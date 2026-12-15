"""Small builder over ifcopenshell.api for synthetic, realistic-ish IFC test models.

Everything is generated in code so no .ifc files need to be committed.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import ifcopenshell
import ifcopenshell.api
import numpy as np


class IfcBuilder:
    def __init__(self, schema: str = "IFC4", unit: str = "METRE", project_name: str = "Test project"):
        self.schema = schema
        self.model = ifcopenshell.api.run("project.create_file", version=schema)
        if schema == "IFC2X3":
            self._add_owner_history_user()
        self.project = self.run("root.create_entity", ifc_class="IfcProject", name=project_name)
        self.set_units(unit)
        self.context = self.run("context.add_context", context_type="Model")
        self.body = self.run(
            "context.add_context",
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=self.context,
        )
        self.site = self.run("root.create_entity", ifc_class="IfcSite", name="Site")
        self.building = self.run("root.create_entity", ifc_class="IfcBuilding", name="Building")
        self.storey = self.run("root.create_entity", ifc_class="IfcBuildingStorey", name="Storey 0")
        self.run("aggregate.assign_object", products=[self.site], relating_object=self.project)
        self.run("aggregate.assign_object", products=[self.building], relating_object=self.site)
        self.run("aggregate.assign_object", products=[self.storey], relating_object=self.building)

    def _add_owner_history_user(self) -> None:
        """IFC2X3 requires an owner-history user; the api finds this existing IfcPersonAndOrganization."""
        m = self.model
        person = m.create_entity("IfcPerson", Id="test", FamilyName="Test")
        org = m.create_entity("IfcOrganization", Name="Test")
        m.create_entity("IfcPersonAndOrganization", ThePerson=person, TheOrganization=org)
        m.create_entity(
            "IfcApplication",
            ApplicationDeveloper=org,
            Version="1",
            ApplicationFullName="clifc tests",
            ApplicationIdentifier="clifc-tests",
        )

    def run(self, usecase: str, **kwargs: Any):
        return ifcopenshell.api.run(usecase, self.model, **kwargs)

    def set_units(self, unit: str) -> None:
        prefix = {"METRE": None, "MILLIMETRE": "MILLI"}[unit]
        length = self.run("unit.add_si_unit", unit_type="LENGTHUNIT", prefix=prefix)
        self.run("unit.assign_unit", units=[length])

    def add_storey(self, name: str, elevation: float = 0.0):
        storey = self.run("root.create_entity", ifc_class="IfcBuildingStorey", name=name)
        self.run("aggregate.assign_object", products=[storey], relating_object=self.building)
        self.place(storey, 0.0, 0.0, elevation)
        return storey

    def place(self, element, x: float, y: float, z: float = 0.0) -> None:
        matrix = np.eye(4)
        matrix[0][3], matrix[1][3], matrix[2][3] = x, y, z
        self.run("geometry.edit_object_placement", product=element, matrix=matrix)

    def add_psets(self, element, psets: dict[str, dict[str, Any]] | None) -> None:
        for pset_name, props in (psets or {}).items():
            pset = self.run("pset.add_pset", product=element, name=pset_name)
            self.run("pset.edit_pset", pset=pset, properties=props)

    def add_element(
        self,
        ifc_class: str = "IfcWall",
        name: str = "Element",
        x: float = 0.0,
        y: float = 0.0,
        size: float = 1.0,
        geometry: bool = True,
        placement: bool = True,
        psets: dict[str, dict[str, Any]] | None = None,
        container=None,
        type_element=None,
    ):
        """Create a product. `geometry=False` gives an element without Representation."""
        element = self.run("root.create_entity", ifc_class=ifc_class, name=name)
        if placement:
            self.place(element, x, y)
        if geometry:
            representation = self.run(
                "geometry.add_wall_representation",
                context=self.body,
                length=size,
                height=size,
                thickness=0.2,
            )
            self.run("geometry.assign_representation", product=element, representation=representation)
        self.add_psets(element, psets)
        if container is not False:
            self.run(
                "spatial.assign_container",
                products=[element],
                relating_structure=container or self.storey,
            )
        if type_element is not None:
            self.run("type.assign_type", related_objects=[element], relating_type=type_element)
        return element

    def add_list_property(self, element, pset_name: str, prop_name: str, values: list[str]) -> None:
        """IfcPropertyListValue (edit_pset can't create these without a template)."""
        pset = self.run("pset.add_pset", product=element, name=pset_name)
        prop = self.model.create_entity(
            "IfcPropertyListValue",
            Name=prop_name,
            ListValues=[self.model.create_entity("IfcLabel", v) for v in values],
        )
        pset.HasProperties = list(pset.HasProperties or []) + [prop]

    def add_qto(self, element, name: str, quantities: dict[str, float]) -> None:
        qto = self.run("pset.add_qto", product=element, name=name)
        self.run("pset.edit_qto", qto=qto, properties=quantities)

    def add_type(self, ifc_class: str = "IfcWallType", name: str = "Type", psets=None):
        type_element = self.run("root.create_entity", ifc_class=ifc_class, name=name)
        self.add_psets(type_element, psets)
        return type_element

    def add_assembly(
        self,
        parts: Iterable,
        name: str = "Assembly",
        psets: dict[str, dict[str, Any]] | None = None,
        contain: bool = True,
    ):
        """Representation-less IfcElementAssembly aggregating `parts`.

        `contain=False` for assemblies that are themselves parts of another assembly.
        """
        assembly = self.run("root.create_entity", ifc_class="IfcElementAssembly", name=name)
        self.run("aggregate.assign_object", products=list(parts), relating_object=assembly)
        self.add_psets(assembly, psets)
        if contain:
            self.run("spatial.assign_container", products=[assembly], relating_structure=self.storey)
        return assembly

    def add_layer(self, name: str, products: list, on_items: bool = False) -> Any:
        """Assign a presentation layer to the products' representations (or to their items)."""
        layer = self.run("layer.add_layer", name=name)
        items = []
        for product in products:
            for rep in product.Representation.Representations:
                items.extend(rep.Items if on_items else [rep])
        self.run("layer.assign_layer", items=items, layer=layer)
        return layer

    def add_opening(self, host, x: float = 0.0, y: float = 0.0):
        opening = self.run("root.create_entity", ifc_class="IfcOpeningElement", name="Opening")
        self.place(opening, x, y)
        representation = self.run(
            "geometry.add_wall_representation", context=self.body, length=0.5, height=0.5, thickness=0.3
        )
        self.run("geometry.assign_representation", product=opening, representation=representation)
        self.run("feature.add_feature", feature=opening, element=host)
        return opening

    def set_map_conversion(self, eastings: float, northings: float) -> None:
        self.run("georeference.add_georeferencing")
        self.run(
            "georeference.edit_georeferencing",
            projected_crs={"Name": "EPSG:25832"},
            coordinate_operation={"Eastings": eastings, "Northings": northings, "OrthogonalHeight": 0.0},
        )

    def write(self, path) -> str:
        self.model.write(str(path))
        return str(path)
