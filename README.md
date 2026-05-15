# Loom - mvp
> This is only the MVP, this project will be rewritten.

A domain-agnostic data collection and graph modeling platform. Connect any data source, map it to an ontology, store it in a graph database — with zero domain-specific code in the core engine.

Inspired by Palantir Foundry's ontology-first paradigm, built for individuals and homelabs.

---

## How it works

Loom separates two concerns that most pipelines conflate:

**platform-core** — the generic engine. It knows nothing about any specific domain. It reads YAML config, collects data, applies field mappings, and writes nodes and relationships to Neo4j.

**packages/** — domain knowledge. Pure YAML. No Python. Adding a new data source means writing config files, not touching the engine.

```
Source (API, file, stream)
  → Collector        — wraps raw data in a standard envelope (RawDocument)
  → Processor        — extracts fields via JMESPath mapping (MappedRecord)
  → Ontology Engine  — writes nodes and resolves links in Neo4j
```

---

## Project structure

```
loom/
  platform-core/
    collector.py      # HTTP adapter → RawDocument envelope
    processor.py      # JsonProcessor + JMESPath → MappedRecord
    ontology.py       # schema-driven MERGE + link resolution in Neo4j
    main.py           # orchestration entry point
  packages/
    your-domain/      # your sources, mappings, schemas — YAML only
  docker-compose.yml
  requirements.txt
```

---

## The envelope

Every source produces a `RawDocument` with a fixed structure, regardless of what it contains. The payload (`data`) is opaque at this stage — typed but not interpreted.

```json
{
  "id": "f3a9c2...",
  "source": "my-source",
  "type": "resource.collected",
  "time": "2026-01-01T10:00:00Z",
  "datacontenttype": "application/json",
  "data": { "..." }
}
```

Spec inspired by [CloudEvents](https://cloudevents.io/).

---

## Adding a domain

No Python required. Create a directory under `packages/` with four types of YAML files.

**`sources/mysource.yaml`** — where to collect
```yaml
id: my-source
adapter: http
url: https://api.example.com/endpoint
content_type: application/json
event_type: resource.collected
```

**`mappings/myobject.yaml`** — how to extract fields from the payload
```yaml
target_type: MyObject
maps:
  - from: "id"
    to: "id"
  - from: "nested.field"
    to: "label"
  - from: "items[*].name"    # JMESPath — handles arrays
    to: "item_names"
```

**`schemas/myobject.yaml`** — what the object is in the ontology
```yaml
type: MyObject
unique_key: id
properties:
  id:         { type: string,  required: true }
  label:      { type: string,  required: false }
  item_names: { type: list,    required: false }
links:
  - type: RELATED_TO
    target: OtherObject
    strategy: match_list
    source_field: item_names
    target_key: name
```

Point `main.py` to your package directory. The engine handles the rest.

---

## Getting started

**Prerequisites:** Docker, Python 3.11+

```bash
# Start Neo4j
docker run -d \
  --name loom-neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=none \
  neo4j:5-community

# Install dependencies
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run
cd platform-core
python main.py
```

Open `localhost:7474` to browse the graph.

---

## Roadmap

- [ ] `closest_before` link resolution strategy — temporal linking between nodes
- [ ] Computation layer — derived properties on the graph
- [ ] Scheduling — asyncio event loop with periodic, on-demand, and file-watch adapters
- [ ] `motor.yaml` — package discovery, making `main.py` domain-agnostic
- [ ] Additional adapters — HTML scraper, PDF extractor, EXIF reader

---

## Philosophy

Every data integration tool is built for teams with budgets. Loom is built for one person with a homelab and a curiosity about how the world moves.

The platform knows nothing about your domain. Your domain knows nothing about the platform. The only thing connecting them is YAML.