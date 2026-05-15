from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import jmespath
import yaml

from collector import RawDocument


@dataclass
class MappedRecord:
    """Enregistrement structuré prêt pour l'ontologie."""
    target_type: str
    source_id: str
    collected_at: str
    fields: dict


class JsonProcessor:
    """
    Transforme un RawDocument application/json en un ou plusieurs MappedRecords
    selon un fichier de mapping YAML.

    Si le mapping déclare un champ `iterate`, chaque élément de la collection
    retournée par JMESPath produit un MappedRecord distinct.
    Sans `iterate`, le mapping s'applique à la racine du payload.
    """

    def process(self, doc: RawDocument, mapping: dict) -> list[MappedRecord]:
        """Applique le mapping à doc.data et retourne les MappedRecords produits."""
        target_type = mapping["target_type"]
        rules = mapping["maps"]

        if "iterate" in mapping:
            items = jmespath.search(mapping["iterate"], doc.data) or []
            return [
                self._map_item(item, target_type, rules, doc)
                for item in items
            ]

        return [self._map_item(doc.data, target_type, rules, doc)]

    def _map_item(
        self,
        data: dict,
        target_type: str,
        rules: list[dict],
        doc: RawDocument,
    ) -> MappedRecord:
        fields = {}
        for rule in rules:
            value = jmespath.search(rule["from"], data)
            if value is not None:
                fields[rule["to"]] = value

        return MappedRecord(
            target_type=target_type,
            source_id=doc.source,
            collected_at=doc.time,
            fields=fields,
        )


def load_mapping(mapping_yaml_path: str | Path) -> dict:
    """Charge un fichier de mapping YAML."""
    with open(mapping_yaml_path) as f:
        return yaml.safe_load(f)