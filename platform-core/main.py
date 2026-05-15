from __future__ import annotations

import sys
import yaml
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from collector import load_collector
from ontology import OntologyEngine, configure_neo4j
from processor import JsonProcessor, load_mapping

PACKAGE_DIR = Path(__file__).parent.parent / "packages" / "chainwatch"


def load_source(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def main() -> None:
    configure_neo4j("bolt://neo4j:neo4j@localhost:7687")

    collector = load_collector(PACKAGE_DIR / "sources" / "mempool_blocks.yaml")
    processor = JsonProcessor()
    engine    = OntologyEngine(PACKAGE_DIR / "schemas")

    block_mapping    = load_mapping(PACKAGE_DIR / "mappings" / "block.yaml")
    price_mapping    = load_mapping(PACKAGE_DIR / "mappings" / "price_point.yaml")
    mempool_source   = load_source(PACKAGE_DIR / "sources" / "mempool_blocks.yaml")
    coingecko_source = load_source(PACKAGE_DIR / "sources" / "coingecko_btc.yaml")

    print("Collecte des derniers blocs Bitcoin (mempool.space)...")
    block_doc     = collector.fetch(mempool_source["url"], event_type=mempool_source["event_type"])
    block_records = processor.process(block_doc, block_mapping)
    print(f"  {len(block_records)} blocs collectés")

    print("Collecte du prix BTC (CoinGecko)...")
    price_doc     = collector.fetch(coingecko_source["url"], event_type=coingecko_source["event_type"])
    price_records = processor.process(price_doc, price_mapping)
    print(f"  1 PricePoint collecté")

    print("\nPasse 1 — écriture des nœuds...")
    for record in block_records:
        engine.write(record)
        print(f"  ✓  Block #{record.fields.get('height')} — {str(record.fields.get('hash', ''))[:16]}...")

    for record in price_records:
        engine.write(record)
        print(f"  ✓  PricePoint — {record.fields.get('price_eur')} EUR")

    print("\nTerminé. Requêtes de validation dans Neo4j browser :")
    print("""
    MATCH (b:Block)
    RETURN b.height, b.avg_fee_rate, b.tx_count
    ORDER BY b.height DESC LIMIT 5

    MATCH (p:PricePoint)
    RETURN p.price_eur, p.price_usd, p.collected_at
    """)


if __name__ == "__main__":
    main()