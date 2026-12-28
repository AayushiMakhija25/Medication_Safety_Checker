"""Resolve medication product names to normalized ingredients."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Optional

from src.data.models import IngredientIdentity
from src.data.rxnorm_client import RxNormClient
from src.database.ingredient_repository import IngredientRepository
from src.database.medication_repository import MedicationRepository
from src.exceptions import ExternalSourceError
from src.models.ingredient import StoredIngredient
from src.utils.app_logging import get_logger
from src.utils.validators import validate_product_name


@dataclass(frozen=True)
class IngredientMapping:
    name: str
    rxcui: Optional[str] = None
    is_mapped: bool = False


class IngredientResolver:
    def __init__(
        self, connection: sqlite3.Connection, rxnorm: Optional[RxNormClient] = None
    ):
        self.ingredients = IngredientRepository(connection)
        self.medications = MedicationRepository(connection)
        self.rxnorm = rxnorm or RxNormClient()

    def resolve(self, product_name: str) -> IngredientMapping:
        cleaned = validate_product_name(product_name)
        local = self.find_local(cleaned)
        if local is not None:
            return IngredientMapping(local.name, local.rxcui, is_mapped=True)

        identity = self._look_up_remote(cleaned)
        return IngredientMapping(
            identity.name, identity.rxcui, is_mapped=identity.rxcui is not None
        )

    def find_local(self, product_name: str) -> Optional[StoredIngredient]:
        catalog = self.medications.find_catalog_by_product_name(product_name)
        if catalog and catalog.ingredient_id:
            ingredient = self.ingredients.find_by_id(catalog.ingredient_id)
            if ingredient is not None:
                return ingredient
        return self.ingredients.find_by_name(product_name)

    def store(self, mapping: IngredientMapping) -> Optional[int]:
        if not mapping.is_mapped:
            return None
        return self.ingredients.ensure(mapping.name, mapping.rxcui)

    def _look_up_remote(self, product_name: str) -> IngredientIdentity:
        try:
            return self.rxnorm.resolve_ingredient(product_name)
        except ExternalSourceError as error:
            get_logger().warning(
                "Ingredient lookup failed for %s: %s", product_name, error
            )
            return IngredientIdentity(name=product_name, rxcui=None)
