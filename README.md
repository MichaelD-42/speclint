<h1 align="center">speclint</h1>

<p align="center"><b>A linter for requirements in English and German.</b><br>
It finds the weak spots in a customer specification that need clarifying, grades each requirement from A to F, and drafts the questions to ask the customer.</p>

<p align="center">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a><br>
<a href="schema/results.schema.json">Results schema</a> ·
<a href="src/speclint/rules.toml">Rules</a> ·
<a href="examples/lastenheft.md">Example spec</a>
</p>

## Why speclint

A Lastenheft or a customer spec in ReqIF often has hundreds of requirements. The expensive ones are the ones nobody asked about: "schnell", "ggf.", "z. B. … usw.", a voltage with no tolerance. speclint reads the spec in the format it comes in and flags each of those weak spots with its exact position in the text. For each finding it names the matching rule from the INCOSE Guide to Writing Requirements, which inspired the rules. Then it grades every requirement, so the worst ones get reviewed first.

The rules are deterministic: the same spec always gives the same grades, and the word lists sit in one TOML file you can read and change. On top of that, speclint ships a Claude Code skill. Haiku subagents confirm or dismiss each finding and write a clarification question and a rewrite for each requirement. They never set grades.

It is not a requirements management tool and it does not edit your files. It also only finds what its rules look for. A requirement without findings is shown as "no findings", not as a top grade, and no stage reviews it again.

## What you get

```text
$ speclint check examples/lastenheft.md
LH-003  [D]  Im Fehlerfall sollen die Daten ggf. gespeichert werden.
    info    undefined-condition    R27       "Im Fehlerfall"  Condition that is rarely defined; check it is specified (glossary or definition)
    error   escape-clause          R8        "ggf."  Escape clause makes the requirement non-binding
    info    passive-no-actor       R2        "gespeichert werden"  Passive voice without actor; who is responsible?
LH-004  [B]  Das Türsteuergerät muss Signale wie z. B. Türstatus, Fensterposition usw. auf dem CAN-Bus senden.
    warning open-ended             R9        "z. B."  Open-ended list; enumerate the complete set
    warning open-ended             R9        "usw."  Open-ended list; enumerate the complete set
…
11 graded items, 7 need clarification.
  Grades: B:5  C:1  D:1  no findings:4
  Findings per category:
    Accuracy       3
    Completeness   4
    Non-ambiguity  3
    Realism        1
```

With `-o results.json`, the same goes to one JSON file defined by [`schema/results.schema.json`](schema/results.schema.json). Every finding carries `start`/`end` character offsets with `match == text[start:end]`, so a viewer can highlight it.

## What it checks

- **Vague terms:** fast, sufficient, user-friendly, approximately; schnell, ausreichend, zeitnah, ca.
- **Escape clauses:** where possible, if necessary, as appropriate; ggf., möglichst, nach Bedarf.
- **Open-ended lists:** etc., such as, including but not limited to; usw., z. B., insbesondere.
- **Missing tolerances:** a value with a unit and no bound, range or ±. "12 V" is flagged; "max. 16 V", "9 V bis 16 V", "200 ms ± 20 ms" and "12 V +10 %/-5 %" are not.
- **Ambiguous combinators:** and/or; und/oder, bzw.
- **Unresolved references:** it, this, the above; dies, o. g., vorgenannte.
- **Passives without an actor:** "Data shall be encrypted", "Die Daten müssen gespeichert werden".
- **Absolutes:** always, never, at all times; immer, jederzeit, ausnahmslos.
- **Undefined conditions:** in case of failure, in normal operation; im Fehlerfall, bei Bedarf.
- **Vague timing:** immediately, promptly; sofort, unverzüglich, rechtzeitig.
- **Weak obligations:** should, will, may; sollte, kann, wird (future). Binding is shall/must, muss.

Across the whole spec, each finding goes on every item it affects and names up to five of the others as `related`, with their total in `related_count`:

- **Unexpanded acronyms:** an acronym that is never written out ("Electronic Control Unit (ECU)", or a glossary line "ECU: …") anywhere in the run.
- **Duplicates:** near-identical requirements (same words, at least five).

The `system` profile adds:

- **Purpose phrases:** in order to, so that; um … zu, damit, sodass.
- **Superfluous infinitives:** be able to, be capable of; in der Lage sein.
- **Clause combinators:** unless, except, otherwise; es sei denn, sondern, andernfalls.
- **One thought per requirement:** a second shall/must, muss/soll in the same item.
- **Slashes:** speed/position, Drehzahl/Position. Units (km/h), numbers (12/05), paths and URLs are allowed.
- **Long parentheticals:** more than three words in parentheses; "(ECU)" is fine.
- **Mixed decimal format:** "1,5 V" and "1.5 V" in the same language. Only numbers with a unit count, so "Abschnitt 4.1" is not a decimal.
- **Mixed unit systems:** metric and imperial (mm and inch, °C and °F).
- **"soll" as non-binding:** many house styles use muss = mandatory, soll = desired. In `customer`, "soll" counts as binding.

Each finding caps the grade of its item: an error at D, a warning at B, an info at A. The item gets the worst cap, then one letter lower for each further distinct warning or error rule, down to F. Infos and repeated hits of the same rule don't lower it further. An item without findings gets "no findings". The caps live in `rules.toml` under `[grading]`. The language is detected for each item; an item too short to tell takes the language of most items in the run. You can also set it with `--lang`.

## Profiles

A profile decides which rules run and how severe each one is. Since severity caps the grade, it also decides how strict the grades are. Pick one with `--profile`:

- `customer` (default): for customer specifications and Lastenhefte. Its rules find what to ask the customer.
- `system`: for system and software requirements. It runs everything in `customer` plus the style rules, and passives without an actor become warnings.

Your own profile is a TOML file with a `[profile]` table, passed as `--profile acme.toml`:

```toml
[profile]
extends = "system"
disable = ["passive-no-actor"]
severity = { vague-term = "error" }
```

`rules` replaces the inherited rule list, `enable` and `disable` add and remove rules, and `severity` overrides them. An unknown rule, severity or profile exits 2. The results JSON records the profile, because grades from different profiles aren't comparable.

## EARS mode

`--ears` adds a conformance check for the EARS templates on top of any profile (`--profile system --ears`). Each item gets one of six patterns, and the summary shows the mix:

| Pattern | English | German |
|---|---|---|
| ubiquitous | The <system> shall <response> | Das <System> muss <Reaktion> |
| event | When <trigger>, the <system> shall … | Wenn <Auslöser>, muss das <System> … |
| state | While <state>, the <system> shall … | Solange <Zustand>, muss das <System> … |
| unwanted | If <trigger>, then the <system> shall … | Falls <Auslöser>, dann muss das <System> … |
| optional | Where <feature>, the <system> shall … | Sofern <Merkmal>, muss das <System> … |
| complex | several preambles: While …, when …, the <system> shall … | Solange …, wenn …, muss das <System> … |

Anything else gets an `ears-nonconforming` warning naming the problem: no "shall"/"muss" (EARS accepts no other modal verb), a condition after the response, "If" without "then", more than one response, or a preamble that doesn't start with a keyword. There is no standard German EARS keyword set; these keywords are speclint's own choice and sit in `rules.toml` under `[ears.de]`.

## How a review runs

Two stages run in this order; only the first always runs.

1. **Rules** (`speclint check`) produce every finding and every grade.
2. **Reviewers** (`batches` → `speclint:req-reviewer` → `merge`, optional): Haiku subagents confirm or dismiss each finding and draft a question and a rewrite. Dismissed findings stop counting and the item is regraded. Items where Haiku is unsure about the requirement/information call or a label go to Sonnet once (`batches --unsure`, `merge --model sonnet`); what Sonnet is still unsure about is left for you.

Information items (headings, notes, explanations) are not graded or reviewed. What counts as information is decided in this order:

1. Any item with an obligation verb (shall, must, should; muss, soll, darf) is a requirement.
2. Otherwise the input file decides when it says what an item is: a ReqIF object type ("Anforderung", "Information", "Überschrift", …) or a heading. The attribute names and values it recognizes are in `rules.toml` under `[input]`, and so is the list of sphinx-needs types that are read (`need_types`; `test` or `impl` needs are skipped).
3. Otherwise the Haiku reviewer labels the item during the review stage. Without a review, such items are graded like requirements.

## Labels

During the review, the Haiku reviewer also labels each requirement. Labels describe a requirement and never change its grade. The profile picks which labels it asks for (`labels = [...]`); the names, allowed values and definitions live in `rules.toml` under `[labels]`:

| Label | Values | `customer` | `system` |
|---|---|---|---|
| domain | ME, EE, SW, SYS (one or more) | ✓ | ✓ |
| safety | yes / no / unclear: functional-safety relevant | ✓ | ✓ |
| security | yes / no / unclear: cybersecurity relevant | ✓ | ✓ |
| type | functional, performance, interface, design constraint, other constraint, safety, security | | ✓ |
| level | stakeholder, system, component | | ✓ |
| verification | test, analysis, inspection, demonstration, not verifiable | | ✓ |
| solution | free / prescribed (INCOSE R31) | | ✓ |

Safety and security are relevance flags only. An ASIL comes from the hazard analysis and a CAL from the TARA, not from the requirement text, so the reviewer never assigns one. speclint does read a level the text states ("ASIL B", "ASIL B(D)", "SIL 2") into `integrity`, and `merge` reports how many safety-relevant items state none. With labels on, `batches` sends every requirement to review, not only those with findings.

## Quick start

You need [uv](https://docs.astral.sh/uv/). In Claude Code:

```text
/plugin marketplace add MichaelD-42/speclint
/plugin install speclint@speclint
```

Then ask Claude to check a spec. The skill runs both stages and answers with how many items need clarification, the grade distribution and the worst requirements.

From a clone, the CLI works on its own:

```sh
uv sync
uv run speclint check spec.reqifz export.csv -o results.json
uv run speclint batches results.json --out review/       # batch files for reviewer agents
uv run speclint merge results.json review/*.review.json  # apply reviews, regrade
```

It reads ReqIF and ReqIFz in document order (the SPEC-HIERARCHY), with headings kept as information items. It also reads sphinx-needs `needs.json` builder output, in document order, skipping external needs. Plus CSV or TSV, where the ID and text columns are found by their headers or set with `--id-col` / `--text-col`. It also reads RST or Markdown with sphinx-needs directives (`.. req::` or MyST `{req}` with `:id:`) or `ID: text` lines. `--fail-on D` exits 1 when any graded item is D or worse, for CI. Input it cannot read exits 2, and so does input whose items are all information, since nothing was graded.

## Benchmarks

On PROMISE_exp (969 English requirements), the rules run at about 950 requirements/s: `uv run python bench/promise.py` prints the hits per rule and random samples to check precision by hand, because PROMISE has no quality labels. Requirement vs information for items without an obligation verb is measured by `bench/classify_eval.py` on 70 EN/DE items. A Haiku subagent scores 97% there, against 51% for the plain rule "no obligation verb → information". A local zero-shot model (GLiClass) was tried and dropped: it scored 50% on this task, and 38% on PROMISE's 12 type classes. A local strands-decider 2B classifier scored 87% at 38 items/s on an RTX 4070 Ti SUPER; most of its misses were headings, chapter introductions and notes it called requirements. Haiku stays, with escalation to Sonnet for the items it is unsure about. `uv run python bench/timing.py` times each stage (read, rules, whole-spec rules, report, batches and merge) at 100, 1,000 and 10,000 items. The rules run at about 1,100 items/s under `system`.

## Development

```sh
uv run pytest
uv run ruff check . && uv run ruff format src tests bench
```

The tests validate every output the CLI produces against the schema.

## License

[MIT](LICENSE) © Michael Dold
