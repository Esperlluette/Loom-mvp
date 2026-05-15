from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests
import yaml


@dataclass
class RawDocument:
    """Enveloppe standard transportant une donnée brute depuis sa source."""
    id: str
    source: str
    type: str
    time: str
    datacontenttype: str
    data: dict


class HttpCollector:
    """Collecteur HTTP qui produit des RawDocuments depuis n'importe quelle URL JSON."""

    def __init__(self, config: dict) -> None:
        self.source_id: str = config["id"]
        self.default_event_type: str = config.get("event_type", "resource.collected")
        self.content_type: str = config.get("content_type", "application/json")

    def fetch(self, url: str, event_type: str | None = None) -> RawDocument:
        """Appelle l'URL et retourne le payload dans une enveloppe RawDocument."""
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        return RawDocument(
            id=str(uuid.uuid4()),
            source=self.source_id,
            type=event_type or self.default_event_type,
            time=datetime.now(timezone.utc).isoformat(),
            datacontenttype=self.content_type,
            data=response.json(),
        )


def load_collector(source_yaml_path: str | Path) -> HttpCollector:
    """Instancie un HttpCollector depuis un fichier de configuration source."""
    with open(source_yaml_path) as f:
        config = yaml.safe_load(f)
    return HttpCollector(config)