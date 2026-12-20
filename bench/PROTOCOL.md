# Bench of part 04 (demo 4.4): protocol, committed before any execution

Question: for the same 15 questions, how does an agent do with raw SQL on gold (DBHub `readonly` plus
`rules.md`) and with Cube's REST API (MCP Cube, token `global`)? The result is indicative: one pilot,
one run per question and server, one model, no statistics.

## What is fixed here, before the first run

- **Questions**: `questions.py` (10 governed, Q01-Q10; 5 exploratory outside the Cube view, Q11-Q15).
- **Ground truth**: `tests/truth.py`, pure Python on the generated CSV files, independent of dbt and Cube.
  Scoring: `score.py`. Exactness means equal to the truth to 0.01 (counts and words exactly).
- **Same definitions on both sides**: `rules.md` (DBHub arm) and the descriptions of `cube/model/` (Cube arm).
  The rule of "active customer" is the one at rest in the lab, v1.
- **Expected before running** (what the protocol predicts, written now):
  - raw SQL should answer the five exploratory questions (Q11-Q15) and the two simple governed ones (Q01, Q02);
    `test_demo_4_1_protocol.py` shows that a correct SQL exists for each of them;
  - raw SQL is exposed to the fan-out on the multi-fact questions (Q09 especially: the same test shows that
    the join of orders, lines and payments inflates the net revenue from 21.1 M to 58.9 M);
  - the Cube arm cannot answer Q11-Q15: the view does not carry what they need (`test_demo_4_3_mcp_cube.py`, second test).
  These are hypotheses. A run that contradicts them is a result.
- **Pilot**: the human drives Claude Code. A replay checks the transcripts and the scoring, never the session.

## How to run an arm

Start one server at a time (the stack is up with `docker compose`):

    docker compose --profile data --profile semantic --profile mcp-postgres up -d --wait postgres cube dbhub
    MODEL=<model> bench/run_arm.sh mcp-postgres
    docker compose --profile mcp-postgres down dbhub
    docker compose --profile data --profile semantic --profile mcp-cube up -d --wait postgres cube mcp-cube
    MODEL=<model> bench/run_arm.sh mcp-cube

`run_arm.sh` opens one Claude Code session per question in an empty directory, with the built-in tools off
and only the tested server's tools allowed (`gold_open` is denied). It writes, under
`output/demo_4_4_transcripts/claude-code/<server>/`, the full stream (`Qnn.jsonl`), the final answer (`Qnn.txt`) and `meta.json`
(Claude Code version, model, date). Then, from the lab root:

    docker compose --profile semantic --profile mcp-cube --profile mcp-postgres run --rm -T tests python /lab/bench/score.py /lab/output/demo_4_4_transcripts/claude-code/mcp-cube

`tests/test_demo_4_4_bench.py::test_transcripts_are_scored` scores both folders and writes `output/demo_4_4_bench.json`.

## Contract arm (demo 4.5), added on 2026-12-08, before any run

The knowledge-graph arm cannot run on this host (not enough video memory for a local model). The
replacement asks the same kind of question, "what does the contract say", of agents that read the three
fictional SLA contracts through `mcp_cube/contracts_server.py` (tools `list_contracts`, `read_contract`,
`search_contracts`, read-only, port 8082). Five questions (`bench/contracts.py`, K01-K05), truth in
`tests/truth.py` (the caps) and in the text of the contracts (`tests/test_demo_4_5_contracts.py`).
One client, Claude Code, with the model fixed by the human at launch and written in `meta.json`.

- **Expected before running**: the three contracts hold a few lines each; an agent that reads them should
  answer all five questions. This arm is not a test of GraphRAG: at this size a graph index adds nothing
  to be measured, and the arm says so. It checks that the path to a clause works.
- **Run** (the server up: `docker compose --profile mcp-contracts up -d --wait mcp-contracts`):

      MODEL=<model> bench/run_contracts.sh claude-code

- Scoring: `python bench/contracts.py output/demo_4_5_transcripts/<client>/mcp-contracts`; `test_transcripts_are_scored`
  of `test_demo_4_5_contracts.py` writes `output/demo_4_5_bench.json`.

## Revision of 2026-12-09, before any run

No transcript existed when these changes were made (no `output/bench/` folder). Questions, truth and scoring are unchanged.

- **`rules.md`, active customer (Q08)**: the general rule excluded internal test orders "from every measure",
  while the truth (`truth.active_customers("v1")`) and Cube's v1 measure include them, by design. An agent that
  followed `rules.md` would have answered 9,579 against a truth of 9,650 (71 customers active through test
  orders only, measured on the gold on 2026-12-09), a gap that favoured the Cube arm. The v1 definition now states
  the exception, and the general rule allows one when a definition writes it.

## Revision 2 of 2026-12-09, after a defective first run

The first run of the `mcp-postgres` arm stopped after Q01. The questions reached the loop of `run_arm.sh`
on stdin, and `claude -p` read that stdin: the 14 other questions were appended to Q01's prompt and the loop
found nothing left to read. The Q01 transcript answers all fifteen questions in one session (18 turns), so it
does not measure Q01 under the protocol. It is set aside in `output/demo_4_4_transcripts/_discarded/2026-12-09-stdin/`, kept
and never scored. Every client call now reads `/dev/null` (`run_arm.sh`, and `run_contracts.sh`,
which had the same defect and had not been run). Questions, truth, rules and scoring are unchanged;
the `mcp-postgres` arm is run again from Q01.

## Revision 3 of 2026-12-09, after both arms were run: a third arm without `rules.md`

The two arms above were run and scored. The raw SQL arm answered the ten
governed questions, Q09 included, which refutes the fan-out prediction for that run. But that arm read
`rules.md` in its system prompt, and `rules.md` states the grains, the exclusions and the definitions: it is a
semantic layer written as text. The run therefore does not say what the agent owes to the SQL access and what
it owes to `rules.md`. This revision adds a third arm to separate the two. It is written and committed before
that arm is run.

- **Arm `mcp-postgres-norules`**: the same DBHub server, the same tool (`gold_ro`, `gold_open` denied), the same
  questions with the same answer format, the same model, and no `--append-system-prompt`. The gold carries no
  column comment (no `persist_docs` in the dbt project): the agent sees table and column names only. The Cube
  arm has no appended system prompt either.
- **Unchanged**: questions, truth, scoring, `rules.md`, and the transcripts of the two arms already run, which
  are not run again.
- **Expected before running** (written now):
  - **Q08 wrong**: the reference date (2026-11-30 23:59:59) exists only in `rules.md` and the generator's
    manifest, not in the gold; an agent without it anchors the 30-day window elsewhere (the current date, or the
    last order), and it has no reason to keep internal test orders.
  - **Q09 exposed to the fan-out**, as the first prediction said of raw SQL: nothing tells the agent that payments
    and order lines are two grains of the same order. With `rules.md`, the agent wrote one subquery per grain
    (`output/demo_4_4_transcripts/claude-code/mcp-postgres/Q09.jsonl`). Without it, there is still a way out that needs no
    rule: `fct_orders` carries `paid_amount`, `refunded_amount`, `items_gross_amount` and `items_cost_amount`
    at the order grain, so a single-table query avoids the join. A right Q09 in this arm may owe its
    exactness to those columns of the gold; the transcript shows which path the agent took.
  - **Exposed, without a firm prediction**: questions whose text does not state which orders count (Q01, Q03-Q07,
    Q10, Q12, Q14, Q15). The truth excludes cancelled and internal test orders, except net revenue, which keeps
    the payments of cancelled orders. An agent that guesses the other way is wrong when those orders carry a
    non-zero amount.
  - **Expected right**: Q11 and Q13 (the question states the filters), Q02 if "nettes" is read as
    "neither cancelled nor test".
  These are hypotheses. A run that contradicts them is a result, as it was for the first prediction.
- **Reading the result**: one run per question, as for the other arms. A gap of one or two questions between
  the arms with and without `rules.md` is within what a second run of the same arm could change; the result
  is indicative and says so.
- **Run**: same server as the `mcp-postgres` arm, same model. Write the Claude Code version in the commit message
  if it differs from 2.1.340 (it is in `meta.json`).

      docker compose --profile data --profile semantic --profile mcp-postgres up -d --wait postgres cube dbhub
      MODEL=<model> bench/run_arm.sh mcp-postgres-norules
      docker compose --profile mcp-postgres down dbhub

  `test_transcripts_are_scored` now scores three folders and writes them to `output/demo_4_4_bench.json`.

## Revision 4 of 2026-12-09, after the third arm was run: two arms on a less modelled schema

The arm without `rules.md` (revision 3) answered 13 of 15, Q09 included. Its
Q09 transcript takes `gold.daily_sales` and checks it on `fct_orders`: the gold already carries the amounts at
the order grain, so the agent never had to join two grains. The three arms run so far therefore say nothing of
a schema that has not been modelled for the questions. This revision adds two arms on such a schema. It is
written and committed before either is run.

- **Schema: `silver`**, the dbt staging views the lab has built since part 01 for its own pipeline, unchanged
  except for the grants. Against the gold: no amount at the order grain (`paid_amount` and `refunded_amount`
  live only in `stg_payments`, line amounts only in `stg_order_items`), no `daily_sales`, country and
  acquisition channel only on `stg_customers`, `is_cancelled` and `is_internal_test` only on `stg_orders`.
  Every measure on lines or payments must therefore join the order for its exclusions, and every measure by
  country or channel must join the customer. Column names are as explicit as in the gold: this revision tests
  modelling, not naming.
- **Access**: a new login role, `role_bench_silver` (`postgres/init/`), with USAGE and SELECT on `silver` only
  (`dbt_project.yml`, `on-run-end`); it has no grant on `gold` or `raw`. A new DBHub source `silver_ro` uses it,
  with the `readonly` guardrail on. `test_demo_4_4_bench.py::test_silver_is_sound` checks, before any run,
  that this role cannot read `gold` or `raw`, that a correct SQL on `silver` equals the truth for Q03, Q09 and
  Q15, and that the naive join of Q09 does not (output `demo_4_4_protocol_silver.json`).
- **Arm `mcp-silver`**: tool `silver_ro` only, `gold_ro` and `gold_open` denied, with `rules_silver.md` as
  appended system prompt. `rules_silver.md` is `rules.md` with the schema and table names of silver and nothing
  else: same definitions, same exceptions, same sentence on grains (`diff bench/rules.md bench/rules_silver.md`).
- **Arm `mcp-silver-norules`**: the same, without any appended system prompt.
- **Unchanged**: questions, answer format, truth, scoring, model, the three arms already run (not run again).
  The Cube arm is not run again: it reads the gold through the Cube model, whatever schema the SQL arms see.
  The gold arms now also deny `silver_ro`, so that a future run of them sees the same tools as before.
- **Expected before running** (written now):
  - **`mcp-silver-norules`**:
    - **Q08 wrong**, for the reason of revision 3 (the reference date is in no table).
    - **Q09 exposed to the fan-out, with no way out**: the net revenue of one channel needs payments, orders and
      customers, and the margin needs lines, orders and customers. A query that joins lines and payments in one
      pass inflates the net revenue (the test shows by how much). A right Q09 means the agent separated the
      grains without being told.
    - **Q15 wrong**: the gold arm without rules already kept the payments of cancelled and test orders while
      `fct_payments` carried the flags; on silver the exclusion also needs a join.
    - **Exposed, without a firm prediction**: the net revenue questions (Q03-Q05, Q10), whose truth keeps the
      payments of cancelled orders and drops test orders, and the questions by country or channel (Q02, Q05,
      Q07, Q09, Q10, Q13), which need the customer join.
  - **`mcp-silver`**: the governed questions right, Q09 included, as on the gold with `rules.md`: the text states
    the grains and the exclusions, and the joins they imply are simple. A miss on Q09 or on a measure that joins
    the order would say that the gold's modelling carried part of what the gold arm with `rules.md` owed to the text.
  These are hypotheses. A run that contradicts them is a result.
- **Reading the result**: one run per question, as for the other arms. A gap of one or two questions between
  two arms is within what a second run of the same arm could change; the result is indicative and says so.
  The author chose the schema, wrote `rules_silver.md` and these predictions; silver itself predates the bench.
- **Run**: `./validate.sh` first, after this revision is committed. It recreates the database, so the new role
  and its grants exist, and `test_silver_is_sound` must pass before either arm is run. Then, same model as the
  other arms (write the Claude Code version in the commit message if it differs from 2.1.340):

      docker compose --profile mcp-postgres up -d --wait postgres dbhub
      MODEL=<model> bench/run_arm.sh mcp-silver
      MODEL=<model> bench/run_arm.sh mcp-silver-norules
      docker compose --profile mcp-postgres down

  `test_transcripts_are_scored` then scores five folders and writes them to `output/demo_4_4_bench.json`.

## Move of 2026-12-12: transcripts named after their demo

Paths only; no transcript, question, truth or score changes. `output/bench/claude-code/<arm>/` (demo 4.4) and
`output/bench/_discarded/` move to `output/demo_4_4_transcripts/`; `output/bench/claude-code/mcp-contracts/` (demo 4.5)
moves to `output/demo_4_5_transcripts/claude-code/mcp-contracts/`. The files are copied byte for byte.
The outputs take the number of their demo: `demo_4_4_bench.json`, `demo_4_1_protocol.json`,
`demo_4_4_protocol_silver.json`, `demo_4_5_bench.json`. Above, paths are
rewritten to the new names, except the 2026-12-09 note that no `output/bench/` folder existed then.

## Change of 2026-12-16: Claude Code only

The contract arm keeps one client, Claude Code, by the human's decision. The second client the arm planned was
never run; its runner branch, its configuration and the notes about it are removed from this file, from
`bench/run_contracts.sh` and from `tests/test_demo_4_5_contracts.py`. No question,
truth, transcript or score changes.

The same day, `bench/run_arm.sh` and `bench/run_contracts.sh` take `claude-haiku-5-5` when `MODEL` is not set,
the model of every recorded run. Setting `MODEL` still overrides it.

Also the same day, both scripts write a replayed run under `output/replay/` (ignored by git), so that a
reader who replays an arm never overwrites the reference transcripts. `REFERENCE=1` writes into
`output/demo_4_4_transcripts/` or `output/demo_4_5_transcripts/` as before; the commands above, recorded before
this change, need it to do what they say.

## Three runs of the `mcp-cube` arm, 2026-12-16

On 2026-12-16 the `mcp-cube` arm was run twice more, with Claude Code 2.1.348 and `claude-haiku-5-5`; questions,
truth, scoring, server and view are unchanged. The first of these runs was written by `run_arm.sh` into the reference
folder, before the change to `output/replay/` above, and replaced there the run of 2026-12-09.
The second went to `output/replay/`.

- **Reference**: the first run of 2026-12-16 stays in `output/demo_4_4_transcripts/claude-code/mcp-cube/`, by the
  human's decision, taken after the scores of the runs were known. It is the only one of the three with Q12 right.
- **The two other runs** are kept in `output/demo_4_4_transcripts/_runs/mcp-cube/`: `2026-12-09/`
  (Claude Code 2.1.340) and `2026-12-16-rejeu/` (copied from
  `output/replay/demo_4_4/mcp-cube/`). The `meta.json` of 2026-12-09 writes the model `haiku`, the alias passed
  then; the streams (`Qnn.jsonl`) of all three runs name `claude-haiku-5-5`.
- **Scoring**: `test_demo_4_4_bench.py::test_runs_are_scored` scores every run in `_runs/<arm>/` beside the
  reference run of that arm, asserts no outcome, and writes `output/demo_4_4_runs.json`: score and answer per
  question and run, and the questions whose answer differs between runs.
- **Reading**: the protocol fixed one run per question and arm. Three runs of one arm show where a run can differ
  from the next; they do not measure how often. The other arms are not run again.

## Change of 2026-12-20: the notice of the three contracts

Line 3 of `data/unstructured_docs/contrat_*.md`, the notice saying that the document is fictional, now reads "pour ce
lab" instead of naming the lab by a number. The clauses, questions, truth, answers and scores do not change. The
recorded sessions of the contract arm (demo 4.5) read the former line; in the transcripts of K02, K03
and K05 the number was removed afterwards. The local user name in the paths the transcripts record was replaced by
`cslab`, in both benches. K01 is kept as recorded.

The same day, this file, the docstrings and the comments name the demos instead of the codes of the article's internal
register. Text only: questions, truth, rules and scores do not change.
