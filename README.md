# cslab - semantic layer between gold, BI tools and AI agents

Lab of a five-part article on the semantic layer. Every number shown in the article comes from `output/`, written by
the tests, the examples and the bench transcripts of this repository.

## Run

```sh
./validate.sh        # from scratch, every phase below; exit 0 = every test passes
./validate.sh 1      # the demos of one part; ./validate.sh 1.3: one demo; ./validate.sh --list
```

## Demos by hand

`demo.sh` shows and replays the demos of the article; it checks nothing (`validate.sh` does).
Each demo is a file in `demos/`: a card (`#@` lines: question, prerequisites, services, access,
output, validation) and the commands the article shows, in `# region:` blocks.
Comments in `demos/` are in French, like the article.

```sh
./demo.sh              # the demos and the validation commands
./demo.sh setup --run  # build the warehouse, start Cube and the BI tools (part 1, "Mode opératoire")
./demo.sh governance --run  # stop the BI tools, start OpenMetadata and Oxigraph, ingest, project (demos 3.3 to 3.5)
./demo.sh 1.3          # the card of demo 1.3
./demo.sh 1.3 --run    # run its commands; what they print goes to output/demos/demo_1_3.log
./demo.sh stop         # stop every service, keep the data (reset: drop the volumes too)
./demo.sh serie --run  # the whole series (part 5): ./validate.sh --list, then ./validate.sh; log in output/demos/serie.log
```

A demo has its own test (`tests/test_demo_<part>_<n>_*.py`) and its own output (`output/demo_<part>_<n>_*.json`);
`./validate.sh <n>` runs that test from scratch. The logs in `output/demos/` are quoted by the article as the
result of each command; `--run` drops the terminal colour codes from them.
A line `#$ …` in `demos/` is a command shown on the card and left out of `--run`: a psql call that asks for a
password from `.env`, an interactive session, or a bench session that costs model calls (it writes
under `output/replay/`; only `REFERENCE=1` replaces the reference transcripts). Type it by hand, without the `#$ ` prefix.

`validate.sh` runs, in order:

1. reset: `init_dirs.sh`, `docker compose down -v` on every profile (the PostgreSQL volume is dropped), build;
2. data: `postgres`, then `dbt-pipeline` (Faker dataset, load into raw, `dbt build`);
3. semantic layer, BI and MCP servers: `cube`, `semantic-preagg`, Superset, Metabase, Streamlit, DBHub,
   `mcp-cube`, `mcp-contracts`, then `metabase/init_metabase.py`;
4. pytest on `tests/` except the governance files (one `tests/test_demo_<n>_*.py` per demo; several of them run
   the matching `examples/demo_<n>_*.py`, whose JSON lands in `output/`);
5. governance: the BI, MCP and pre-aggregation services stop first (Cube stays, demo 3.5 needs it), then
   OpenMetadata and Oxigraph, `om-ingest`, `governance/sync_to_oxigraph.py`, pytest on the tests of
   demos 3.3 to 3.5 (`GOV` in `validate.sh`);
6. `docker compose down`, exit status of the two pytest runs.

Prerequisites: Docker with Compose v2, `curl` and `jq` for the demos, Claude Code to replay the bench,
~6 GB of free memory for phases 2 to 4, about 6 GiB for the governance
phase alone. The `governance` profile never runs together with the BI profiles. Every service uses the host network
(`network_mode: host`): the bridge network was blocked on the author's machine.

Ports used:

| Port | Service |
|---|---|
| 5432 | PostgreSQL |
| 4000, 15432 | Cube REST and SQL API |
| 4001, 4002 | Cube with pre-aggregations, Cube rollup-only |
| 3030, 13306 | Cube Store (HTTP; MySQL protocol, unused, kept off 3306 for OpenMetadata) |
| 8088 · 3000 · 8501 | Superset · Metabase · Streamlit |
| 8080 | DBHub (MCP over PostgreSQL) |
| 8081 · 8082 | MCP Cube · MCP contracts |
| 8585 (admin 8586) | OpenMetadata, with MySQL 3306 and Elasticsearch 9200 behind it |
| 7878 | Oxigraph (SPARQL) |

Passwords live in `.env`, created from `.env.example` by `init_dirs.sh`. Lab values, never for production:
every login password is `admin` and every admin e-mail is `admin@cslab.org` (Superset, Metabase, OpenMetadata).
Two exceptions: the signing keys `CUBEJS_API_SECRET` and `SUPERSET_SECRET_KEY`, which are not passwords, and
`openmetadata_user`, whose password is set by the OpenMetadata database image.

## Profiles

| Profile | Services | Role | Part |
|---|---|---|---|
| (none) | postgres | warehouse (raw, silver, gold), Superset and Metabase metadata | 01 |
| `data` | dbt-pipeline | Faker dataset (seed 42), load into raw, `dbt build` | 01 |
| `semantic` | cube | Cube Core, REST and SQL API | 02 |
| `semantic-preagg` | cubestore, cube-preagg, cube-rollup-only | pre-aggregations in Cube Store; 4002 never queries PostgreSQL | 02 |
| `bi-superset`, `bi-metabase`, `bi-streamlit` | superset, metabase, streamlit | consumers | 01, 03 |
| `mcp-postgres` | dbhub | MCP over PostgreSQL, three sources: `gold_ro` (read-only), `gold_open`, `silver_ro` (bench, revision 4) | 03, 04 |
| `mcp-cube` | mcp-cube | MCP over Cube, tools `cube_meta` and `cube_load`, no SQL | 04 |
| `mcp-contracts` | mcp-contracts | MCP over the three fictional SLA contracts (`data/unstructured_docs`) | 04 |
| `governance` | om-mysql, om-elasticsearch, om-migrate, om-server, oxigraph | catalogue and ontology | 03 |
| `governance-run` | om-ingest | dbt and PostgreSQL ingestion into OpenMetadata (`governance/ingest.sh`) | 03 |
| every profile but `governance-run` | tests | pytest runner (`tests/`), examples (`examples/`) | all |

## Agent bench (part 04)

The bench is run by hand: a human drives the client, the lab only scores the transcripts. The protocol,
the questions and the scoring are committed before each run; any change after a run is a new revision of
`bench/PROTOCOL.md`, never a silent edit.

- `bench/questions.py` (15 questions, Q01 to Q15) and `bench/score.py` (tolerance 0.01, against `tests/truth.py`);
  `bench/rules.md` is the text of business rules given to the SQL arm.
- `bench/run_arm.sh mcp-postgres|mcp-postgres-norules|mcp-cube|mcp-silver|mcp-silver-norules`, `MODEL` optional:
  one Claude Code session per question, empty working directory, built-in tools off. The `mcp-postgres-norules` arm
  uses the same server and tools as `mcp-postgres`, without `rules.md` (revision 3). The two `mcp-silver` arms
  (revision 4) query the `silver` schema through the DBHub source `silver_ro`, as `role_bench_silver`, which cannot
  read `gold` or `raw`; one with `bench/rules_silver.md`, one without any rules text.
- `bench/run_contracts.sh claude-code` and `bench/contracts.py`: the contract arm (demo 4.5, five questions K01 to K05).
- Both runners use `claude-haiku-5-5` unless `MODEL` is set, and write a replayed run under `output/replay/` (ignored
  by git); `REFERENCE=1` writes the reference transcripts under `output/demo_4_4_transcripts/` or `output/demo_4_5_transcripts/`.
- `bench/mcp-*.json`: the MCP client configurations.
- Transcripts: `output/demo_4_4_transcripts/<client>/<arm>/` for the bench (demo 4.4), `output/demo_4_5_transcripts/<client>/mcp-contracts/` for the contract arm (demo 4.5) (`Qnn.jsonl` full stream, `Qnn.txt` final answer, `meta.json`:
  model and date, with the server and the Claude Code version for the bench, the client and its version for the contract arm). `output/demo_4_4_transcripts/_discarded/` keeps the defective first run (revision 2);
  `output/demo_4_4_transcripts/_runs/mcp-cube/` the two other runs of the `mcp-cube` arm (note of 2026-12-16), scored
  into `output/demo_4_4_runs.json`.
  `validate.sh` never runs a session: it scores the committed transcripts
  (`tests/test_demo_4_4_bench.py`, `tests/test_demo_4_5_contracts.py`); the protocol itself is checked
  by `tests/test_demo_4_1_protocol.py`.

## Layout

`dbt/` (generator, loader, dbt project, Ossie export in `dbt/project/osi/`) · `postgres/init/` (databases, login roles)
· `cube/` (model, `cube.js`) · `superset/` · `metabase/` · `streamlit/` (app, test image)
· `scenario_a/` (`v1`, `v2`: the copied definitions of scenario A, demo 3.2) · `dbhub/` (`dbhub.toml`)
· `mcp_cube/` (`server.py`, `contracts_server.py`, image `cslab-mcp:1`) · `bench/` (above)
· `governance/` (`ingest.sh`, `workflows/`, `ontology.ttl`, `queries/*.rq`, `sync_to_oxigraph.py`)
· `data/` (`raw/`, `dbt-artifacts/`, `unstructured_docs/`) · `tests/` (`truth.py`, one file per demo, named like its output; what it checks is in its docstring)
· `examples/` (scripts a demo runs by hand; tests replay them) · `output/` (results quoted by the article, bench transcripts).

Every file in `output/` is named after the demo that quotes it: `demo_<part>_<n>_<subject>` (for example
`demo_1_3_ratio_cube.json`, written by `./validate.sh 1.3`); `output/demos/` holds the logs of `./demo.sh <n> --run`.
Only `tests/test_part_1_dataset.py` (section "Le jeu de données") belongs to no demo and writes no output.

## Pinned versions

PostgreSQL `postgres:19.0-alpine` · dbt-core 1.12.8, dbt-postgres 1.11.0 · Faker 40.69.0
· Cube `cubejs/cube:v1.8.37`, Cube Store `cubejs/cubestore:v1.8.37` · Superset `apache/superset:6.1.0`
(+ psycopg2-binary 2.9.13) · Metabase `metabase/metabase:v0.65.8` · Python 3.12.16 · Streamlit 1.68.0 · pytest 9.2.0
· DBHub `bytebase/dbhub:2.1.0` · fastmcp 4.2.7, mcp 2.3.0, requests 2.34.2
· OpenMetadata 2.1.1 (`db`, `server`, `ingestion`) · Elasticsearch 9.3.0 · Oxigraph `ghcr.io/oxigraph/oxigraph:0.5.13`.
Python dependencies are hash-locked (`dbt/requirements.txt`, `streamlit/requirements.txt`, `mcp_cube/requirements.txt`).
