# Project Generator — Design Spec

Date: 2026-09-11
Status: Approved by user, pending plan

## 1. Problem

`multitenant-core-template` is currently a single, fixed stack: FastAPI +
SQLAlchemy/PostgreSQL + Authentik + OpenBao, hardwired for multitenancy,
organized DDD/hexagonal with a "package by feature" layout (bounded
context at the top, `domain/application/infrastructure` nested inside).

We want to turn this into a general-purpose **project generator**: a
wizard that asks a series of questions and scaffolds a new backend
project, of which "multitenant FastAPI kernel" (today's `src/`) is just
one possible output. The generator must also support incrementally
adding new bounded contexts/entities to an already-generated project,
consistent with the choices made at generation time.

## 2. Goals

- A single portable CLI tool (Go binary, templates embedded via
  `go:embed`) that runs an interactive wizard, or accepts a config
  file / flags for non-interactive use.
- Three question tiers:
  1. Multitenant or not.
  2. Framework (FastAPI, Django+DRF, Flask, Litestar, Robyn) and
     DB/ORM (SQLAlchemy+PostgreSQL, SQLAlchemy+MySQL, MongoDB, Django
     ORM variants, none/in-memory), auth adapter (self-hosted vs
     Authentik), secrets adapter (none vs OpenBao), Temporal
     (on/off).
  3. Code layout style: feature-first (today's layout) or
     layer-first (`domain/application/infrastructure` at the top,
     entities nested inside).
- Generates a working base project: base files (README, pyproject or
  framework-equivalent, docker-compose, `.env.example`, docs) plus
  only the code relevant to the chosen options.
- After generation, the same binary can add a new bounded
  context/entity to an existing generated project, using the choices
  recorded at generation time, via a smaller follow-up
  questionnaire — this replaces today's `generator/new_context.py`.
- DDD/hexagonal layering (`domain/application/infrastructure` per
  bounded context) is applied uniformly across all frameworks,
  including Django and Flask, even where it isn't their native idiom.
  Only the inbound HTTP adapter and DI wiring are framework-specific.
- Auth, secrets, and Temporal are **ports** the domain depends on;
  Authentik/OpenBao are one adapter implementation each, swappable
  for a self-hosted/no-op adapter without consequences to domain code.
  This applies independent of whether the project is multitenant.

## 3. Non-goals (for this spec)

- Implementing every framework/DB combination with equal depth on day
  one is in scope for the plan, but this spec does not pin exact
  per-framework feature parity beyond: bootable app, DDD layering,
  one demo bounded context, DI wiring, auth+secrets+temporal ports
  wired to their chosen adapters.
- Web UI for the wizard — CLI/TUI only.
- Migrating existing already-generated projects between profiles
  after the fact (e.g. FastAPI → Django) — out of scope.

## 4. Repository Layout

One repository (this one), restructured:

```
/cmd/generator/            Go entrypoint (main.go)
/internal/wizard/          interactive questionnaire
/internal/engine/          template composition engine
/internal/engine/layout/   path-resolution strategies (feature-first, layer-first)
/internal/manifest/        project-manifest schema + (de)serialization
/internal/compat/          framework x db x auth x ... compatibility table
/templates/
  base/                    universal files + their fragments
  framework/{fastapi,django,flask,litestar,robyn}/
  db/{sqlalchemy-postgres,sqlalchemy-mysql,mongodb,django-orm-postgres,django-orm-mysql,django-orm-sqlite,none}/
  auth/{self-hosted,authentik}/
  secrets/{none,openbao}/
  temporal/{on,off}/
  tenancy/{on,off}/
  entities/<name>/         framework-agnostic domain+application templates
  entities/_scaffold/      empty-context scaffold used by add-entity
/docs/                     existing architecture docs, extended
```

Today's `src/` is decomposed (not copied wholesale) into:
`templates/framework/fastapi/`, `templates/db/sqlalchemy-postgres/`,
`templates/auth/authentik/` (+ a new `templates/auth/self-hosted/`),
`templates/secrets/openbao/` (+ new `templates/secrets/none/`),
`templates/tenancy/on/` (+ new `templates/tenancy/off/`),
`templates/temporal/{on,off}/` (the `NullTemporalTenancyAdapter`
pattern already existing in the codebase generalizes directly to
`temporal/off`), and `templates/entities/{team,secrets}/`.

`generator/new_context.py` is retired; its role is fully absorbed by
`generator add-entity` in the new Go tool.

## 5. Project Manifest

Written to `.generator/manifest.yaml` at the root of every generated
project:

```yaml
generator_version: "0.1.0"
framework: fastapi
db: sqlalchemy-postgres
tenancy: true
layout: feature-first
auth_adapter: authentik
secrets_adapter: openbao
temporal: false
entities: [team, secrets]
```

`generator add-entity` requires this file to exist in the current
directory (or fails with a clear error: "not a project created by
this generator") and never re-asks questions already answered here —
only entity-specific ones.

## 6. Compatibility Matrix

An explicit allow-list in `internal/compat`, not a free N×M grid:

| framework | valid db options | DI mechanism |
|---|---|---|
| fastapi | sqlalchemy-postgres, sqlalchemy-mysql, mongodb, none | Dishka |
| flask | sqlalchemy-postgres, sqlalchemy-mysql, mongodb, none | Dishka |
| litestar | sqlalchemy-postgres, sqlalchemy-mysql, mongodb, none | Dishka |
| robyn | sqlalchemy-postgres, sqlalchemy-mysql, mongodb, none | manual (no official Dishka integration) |
| django | django-orm-postgres, django-orm-mysql, django-orm-sqlite, mongodb (mongoengine) | manual (no official Dishka integration) |

`auth`, `secrets`, `temporal`, `tenancy`, `layout` are independent of
`framework`/`db`. The wizard filters step-2 DB options by the
already-chosen framework using this table, so an invalid combination
can never be selected — it is not merely rejected after the fact.

## 7. Template Composition Engine

Rendering a project is a pipeline:

1. **Build a `BuildContext`** from wizard answers (or from the
   manifest, for add-entity) plus derived variables (package names,
   module paths, etc.).
2. **Per-axis render**: for each selected axis value, render its
   `templates/<axis>/<value>/` tree through Go `text/template`
   (conditionals like `{{if .Tenancy}}`) into memory.
3. **File assembler**: shared files that multiple axes must
   contribute to (`pyproject.toml`/framework-equivalent,
   `docker-compose.yml`, `.env.example`, `README.md`) are not owned by
   a single axis. Each active axis instead drops a named fragment
   (`fragment.deps.toml`, `fragment.compose.yml`, `fragment.env`,
   `fragment.readme.md`) in its own directory; the assembler merges
   all active fragments into the final file at named insertion points
   (generalizing the `# --- section ---` marker convention already
   used in today's `.env.example`).
4. **Layout resolver**: `internal/engine/layout` exposes two
   `PathResolver` implementations — `FeatureFirstResolver(entity,
   layer, filename)` → `src/<entity>/<layer>/<filename>` (today's
   layout) and `LayerFirstResolver(entity, layer, filename)` →
   `src/<layer>/<entity>/<filename>`. Entity templates
   (`templates/entities/<name>/`) describe files logically as
   (layer, filename); the concrete path is computed by whichever
   resolver matches the chosen layout — one template set serves both
   layouts.
5. **Write to disk**, atomically: render into a temp directory, then
   one `os.Rename` into the target — no partially-generated project on
   failure.
6. **Post-process** (best-effort, non-blocking): run `ruff format` /
   `gofmt` on generated code if the tool is found on `PATH`; skip
   silently otherwise.
7. **Write `.generator/manifest.yaml`.**

Fragment name collisions (two axes writing the same named insertion
point of the same file) are a build-time error, caught by a
template-validation step (`go generate` / CI check) run when templates
change — never a runtime failure during generation.

## 8. Add-Entity Flow

`generator add-entity <name>` run inside a generated project:

1. Read `.generator/manifest.yaml`; fail with a clear message if
   absent.
2. Ask only entity-specific questions (mirrors today's `--use-case`
   flag in `generator/new_context.py`): scaffold empty context only,
   or also scaffold one full vertical slice for a named use case.
3. Render `templates/entities/_scaffold/` (and, if requested, the
   vertical-slice use-case templates) through the same engine, using
   `framework`/`db`/`layout` from the manifest — these are never
   re-asked.
4. Append the new entity to `entities:` in the manifest.
5. Print the same "next steps" guidance as today's generator (register
   the Provider in DI, wire the router) — steps the generator cannot
   safely automate, same limitation as today.

## 9. Non-Interactive Mode

- `generator new --config project.yaml` — same `BuildContext`, sourced
  from a YAML file instead of prompts.
- `generator new --framework fastapi --db sqlalchemy-postgres
  --tenancy=true --layout=feature-first --auth=authentik
  --secrets=openbao --temporal=false` — same fields via flags.
- Both paths run through the same compatibility validation as the
  interactive wizard; an invalid combination is a validation error,
  not a silently-accepted config.

## 10. Error Handling

- Invalid combinations are unselectable in the interactive wizard
  (filtered by the compat table) and rejected with a specific error
  in non-interactive mode.
- Generation is atomic at the project level (temp dir + rename).
- Fragment insertion-point collisions are caught at template-authoring
  time (CI/build-time check), not at generation time.

## 11. Testing Strategy

- **Golden-file tests**: for a representative, pairwise-covering set
  of combinations (every axis value exercised at least once, not all
  80+ combinations), generate into a temp dir and diff against
  committed golden fixtures.
- **Smoke tests** for Python profiles: generated project at least
  imports/lints cleanly (`ruff check`, `python -c "import ..."`) in
  CI; full docker-compose boot-up per combination is a separate,
  lower-frequency CI job, not run on every change.
- **Unit tests** for the file assembler (fragment merge) and for both
  layout resolvers, independent of full-project generation.

## 12. Open Items Carried Into Planning

- Exact list of demo bounded contexts scaffolded by default in a
  freshly generated project (today's `team`/`secrets`/`tenancy` are
  multitenant-specific; a non-multitenant project needs its own
  minimal demo entity).
- Exact fragment-file format (YAML vs TOML vs a small custom DSL) for
  `fragment.deps`/`fragment.compose`/`fragment.env` — to be settled in
  the implementation plan, not this spec.
