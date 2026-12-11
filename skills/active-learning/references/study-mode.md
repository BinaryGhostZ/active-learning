# Study mode

Research before building something big: a game engine, a server architecture, a new subsystem, a rewrite.
The goal is decisions, not reading. Every subsystem ends with one approved decision stored in memory,
and the study ends with a vertical slice that proves the decisions work together.

## 0. Recall and scope

1. `memory.py search "<project / subsystem>" --kind decision` and `--kind technique`. Decisions already made are
   binding: build on them, don't reopen them unless the user asks or new evidence breaks one (then say so).
2. Pin the constraints in 3-6 lines: language, platforms, target scale (players, entities, FPS, latency),
   licensing of the product (closed or open source), team size, what must not change (e.g. "keep the 6609 look").
3. Split the project into subsystems (an engine: platform/window, renderer, assets, ECS/scene, physics, audio,
   scripting, networking, tools). Ask the user to confirm or trim the list before researching. Study only what
   the current milestone needs.

## 1. Gather, per subsystem

Budget per subsystem: about 8 candidates scored, 3-4 studied in depth, at most 3 Context7 queries.

| Source | Command / tool | Age rule |
|---|---|---|
| Library docs, current API and versions | Context7 `resolve-library-id` → `query-docs` | always current |
| Reference implementations | `research.py repos` → `repo` → `tree` → `file` | freshness tiers + COMPLETE test |
| Dependencies to adopt | `repo` verdict + registries (`nuget`/`npm`/`crates`/`pypi`) | strict: ACTIVE, AGING or COMPLETE only |
| How others solved one specific thing | `research.py code "<symbol, technique, magic>"` | n/a |
| Techniques: papers, books, talks | `research.py papers`, web search (GDC Vault, GPU Gems, Real-Time Rendering, SIGGRAPH courses) | **no age limit**, but search for what replaced it |

Finding candidates: GitHub search, code search for the technique itself, awesome-* lists (as a source of names
only), and the libraries that strong candidates already depend on (three engines using the same physics library
is a signal).

Reading a repo without cloning:
```
research.py tree owner/repo --depth 2            # layout and where the subsystem lives
research.py tree owner/repo --path src/renderer --depth 3
research.py file owner/repo src/renderer/RenderGraph.h --lines 1-200
```
Read structure and the few files that define the design (interfaces, the main loop, the core data structures),
not the whole codebase.

## 2. Select

**Freshness** (from `repos`/`repo`): <3 months ×1.0 · 3-6 ×0.8 · 6-9 ×0.5 `AGING` · older → COMPLETE test.
**COMPLETE** needs all five: maintainer replied <6 months, widely used, stable, no published advisories,
a focused library (an idle engine/framework is never complete). Otherwise `ABANDONED`: exclude it.
`max_age_months` (default 9) is configurable. A classic the user names explicitly may be read as `STUDY ONLY`,
never proposed as a dependency.

**Score** what survives, in this order of weight:
1. Fit: same language, platform, scale and genre as the constraints.
2. Proven: shipped products, dependents, downloads.
3. Health: freshness, release cadence, issues answered, more than one active maintainer.
4. Learnability: architecture docs, clear modules, tests. A small well-designed codebase can teach more than a giant one.
5. Stars: log-scaled and last. `HYPE?` (many stars, 1-2 contributors) counts against.

**License** is a gate, shown next to every candidate:
permissive (MIT/BSD/Apache/Zlib) → code may be reused · weak copyleft (LGPL/MPL) → use as a library, don't paste ·
GPL/AGPL → learn ideas only, never copy code into a closed product · none → read only.

**Diversity:** pick candidates from different schools (e.g. scene-tree OOP, pure ECS, data-oriented renderer
library), so the comparison shows real trade-offs instead of three variations of one design.

## 3. Report and decide

Write one report per study (in Claude Code: `docs/study/<topic>.md` in the project; in the Claude app: a Docs
artifact). Per subsystem:

```
## <Subsystem>
Constraints that matter here: ...
| Candidate | School / approach | Verdict | License | Fit | Proven | Why in / why out |
Complete libraries we can rely on: <COMPLETE entries, e.g. single-file loaders>
Techniques: <paper/book/talk> (year) - what it gives us; newer alternative checked: <name or "none found">
Recommendation: <one choice> because <2-3 facts>. Rejected: <alt> - <reason>.
Sources: <links>
```

Ask the user to approve each recommendation with the question tool if one exists (one question per subsystem, recommended option first; they may approve all at once). A recommendation waiting for a measurement can be stored with `--status proposed`. Only after approval:
```
memory.py add --kind decision --scope project --title "<subsystem>: <choice>" \
  --problem "<the question this decides>" --solution "<choice + why>" \
  --rejected "<alt> - <reason>" --rejected "..." --source "<links>" --tags "<subsystem>,<project>"
memory.py add --kind technique --title "<technique>" --problem "<what it solves>" \
  --solution "<the idea in 2-3 lines>" --source "<paper/book/talk>" --tags "..."
```
A decision later reversed: `fail <id> --note "<why>"`, then store the new one.

## 4. Vertical slice

Propose the smallest end-to-end build that exercises the decisions together (e.g. window → load one glTF →
render it lit → move it with input → one networked entity). It goes through the normal approval gate
(every install or clone listed). Whatever breaks becomes a normal learning; whatever it disproves reopens
that one decision.

## Don'ts

- Don't recommend from memory of how a library "used to" work: Context7 or the repo's current files.
- Don't let stars, a famous name or one blog post decide.
- Don't paste code from GPL or unlicensed repos.
- Don't study subsystems the current milestone doesn't need.
- Don't skip the report: a decision without rejected alternatives and sources isn't stored.
