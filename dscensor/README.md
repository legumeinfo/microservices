# DSCensor
Provide Web Facing RESTFUL API of LIS-Datastore Formatted Nodes

# Setup

Generate a set of DSCensor nodes using LIS-autocontent. This will be in "./autocontent" by default.

[Generate DSCensor Nodes](https://github.com/legumeinfo/LIS-autocontent)

The default output of the `lis-autocontent dscensor` subcommand is the `"./autocontent"` directory. This will be read by the app when docker compose is run.

## Catalog (library use)

`dscensor.catalog` is a library module for projects that use DSCensor's node code
directly. It answers "what exists across the whole store, and how does it
relate?" -- the complement to the per-object node lookups. The DSCensor
microservice does not load or serve it.

Build one with LIS-autocontent (offline, ~1s for the whole store). Keep
`catalog.json` **outside** the nodes directory: every `*.json` there is parsed as
a node, and the catalog is not one.

```
lis-autocontent populate-catalog --from_github ./datastore-metadata \
                                 --catalog_out ./catalog.json
```

```python
from dscensor.catalog import CatalogController

catalog = CatalogController("./catalog.json")
catalog.species_with(["diversity", "expression"])
catalog.lineage("Wm82.gnm4.ann1.T8TQ")
```

Two behaviours to preserve:

* **Schema is checked, not guessed.** A catalog declaring an unsupported schema is
  refused. Fields move between versions, and a silently mis-read catalog is worse
  than no catalog.
* **`index_status` is tri-state.** `"unknown"` (the collection published no
  CHECKSUM) is reported as itself, never folded into "no indexes" -- the two mean
  different things and roughly 45% of collections are `"unknown"`.

# Docker

Run local development build from cwd.

`docker compose -f compose.yaml -f compose.dev.yaml up`

Run production build from tagged image.

`docker compose -f compose.yaml -f compose.prod.yaml up`

# Development

## Install Pre-commit Hooks

Install pre-commit hooks before developing. The github will force you to subscribe on PR if you don't so please do!

`pre-commit install`

## Install DScensor

`pip install .`

`dscensor --help`
