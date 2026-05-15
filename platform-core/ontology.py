from __future__ import annotations

from pathlib import Path

import yaml
from neomodel import config as neo_config, db

from processor import MappedRecord


def configure_neo4j(bolt_url: str = "bolt://neo4j:neo4j@localhost:7687") -> None:
    """Configure la connexion Neo4j."""
    neo_config.DATABASE_URL = bolt_url


def load_schema(schema_yaml_path: str | Path) -> dict:
    """Charge un fichier de schéma YAML."""
    with open(schema_yaml_path) as f:
        return yaml.safe_load(f)


class OntologyEngine:
    """
    Écrit des MappedRecords dans Neo4j selon les schémas de domaine.

    Deux passes distinctes :
      1. write()         — MERGE de chaque nœud (idempotent)
      2. resolve_links() — création des arêtes une fois tous les nœuds présents
    """

    def __init__(self, schema_dir: str | Path) -> None:
        self.schema_dir = Path(schema_dir)
        self._schemas: dict[str, dict] = {}
        self._load_schemas()

    def _load_schemas(self) -> None:
        for path in self.schema_dir.glob("*.yaml"):
            schema = load_schema(path)
            self._schemas[schema["type"]] = schema

    def write(self, record: MappedRecord) -> None:
        """Crée ou met à jour le nœud correspondant au MappedRecord."""
        schema = self._get_schema(record.target_type)
        unique_key = schema["unique_key"]

        # collected_at est toujours injecté depuis l'enveloppe
        # — utile pour les nœuds dont le unique_key est collected_at (ex. PricePoint)
        props = dict(record.fields)
        if "collected_at" not in props:
            props["collected_at"] = record.collected_at

        unique_val = props.get(unique_key)
        if unique_val is None:
            raise ValueError(
                f"Champ unique_key '{unique_key}' absent dans les fields de {record.target_type}"
            )

        label = record.target_type
        db.cypher_query(
            f"MERGE (n:{label} {{{unique_key}: $key}}) SET n += $props",
            {"key": unique_val, "props": props},
        )

    def resolve_links(self, record: MappedRecord) -> None:
        """Crée les arêtes déclarées dans le schéma pour ce MappedRecord."""
        schema = self._get_schema(record.target_type)
        if "links" not in schema:
            return

        unique_key = schema["unique_key"]
        unique_val = record.fields.get(unique_key) or record.collected_at

        for link in schema["links"]:
            if link["strategy"] == "match_list":
                targets = record.fields.get(link["source_field"], []) or []
                self._resolve_match_list(record, link, unique_key, unique_val, targets)

    def _resolve_match_list(
        self,
        record: MappedRecord,
        link: dict,
        source_key: str,
        source_val,
        targets: list,
    ) -> None:
        """
        Relie le nœud source à chaque nœud cible via UNWIND —
        une seule requête atomique pour toute la liste.
        """
        source_label = record.target_type
        target_label = link["target"]
        rel_type     = link["type"]
        target_key   = link["target_key"]

        if not targets:
            return

        db.cypher_query(
            f"MATCH (s:{source_label} {{{source_key}: $source_val}}) "
            f"UNWIND $targets AS target_val "
            f"MATCH (t:{target_label} {{{target_key}: target_val}}) "
            f"MERGE (s)-[:{rel_type}]->(t) "
            f"RETURN count(*) AS n",
            {"source_val": source_val, "targets": targets},
        )

    def _get_schema(self, target_type: str) -> dict:
        schema = self._schemas.get(target_type)
        if schema is None:
            raise ValueError(f"Schéma inconnu : {target_type}")
        return schema