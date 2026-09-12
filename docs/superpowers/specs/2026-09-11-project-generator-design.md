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

## 13. Amendment (2026-09-12, post critic/architect review of the plan)

A planning-stage review (`oh-my-claudecode:critic` + `oh-my-claudecode:architect`
against `docs/superpowers/plans/2026-09-11-project-generator.md`) found that
§7's two-file-kind model (axis-owned / fragment-assembled) is incomplete: it
has no representation for **composition-root files** — files that must
aggregate a contribution from every active axis and every active entity,
not just splice independent text fragments. In the current `src/` tree these
are `src/shared/di/providers.py` (imports a Provider class from every axis:
db, auth, secrets, temporal, tenancy, and every entity), `src/shared/web/routes/router.py`
(includes every entity's router), and `src/shared/web/exception_handling/exception_map.py`
(maps every axis's exception classes to HTTP statuses). Treating these as
ordinary axis-owned files (as an earlier plan draft did) breaks every
non-default axis combination with an unrunnable, syntactically-valid
generated project — a failure mode the golden-diff/`Generate()==nil` test
strategy cannot detect.

**Third file kind: composition-root files.** A composition-root file lives
under a **framework** axis (`templates/framework/<fw>/composition/<file>.tmpl`,
e.g. `providers.py.tmpl`, `router.py.tmpl` for FastAPI; `urls.py.tmpl`,
`settings.py.tmpl`'s `INSTALLED_APPS` block for Django) and contains one or
more `{{INSERT:<marker>}}` points, exactly like a shared file — the
difference is *who may contribute to its markers*. Any axis value or entity
that needs representation in a given framework's composition root supplies
a **composition fragment** at
`templates/<axis>/<value>/framework/<fw>/fragment.<marker>.tmpl` (for
kernel axes: db, auth, secrets, temporal, tenancy) or, for entities, inside
the entity's own framework-specific inbound tree
(`templates/framework/<fw>/entity-inbound/<entity>/fragment.<marker>.tmpl`).
This makes DI wiring, router/URL registration, and exception-map entries
framework-*and*-axis-scoped instead of copy-pasted into one hand-maintained
file — a `--secrets none` project's `providers.py` simply has no
`OpenBaoProvider` contribution to insert, because `secrets/none` supplies
none.

Composition fragments are collected the same way shared-file fragments are
(§7 step 3), except keyed by `(framework, marker)` instead of just
`marker`, and assembled against `templates/framework/<fw>/composition/*`
instead of the universal `BaseTemplateFiles`. An unrecognized fragment
marker name is a **build-time error** (a typo'd marker must fail loudly,
not silently vanish) — this is also the correct, narrower reading of §7's
"fragment insertion-point collision is a build-time error": the error case
is an *unknown or duplicate-owner* marker, not two fragments legitimately
appending to the same open marker (`deps`, `di-provide`, etc. are
explicitly multi-contributor markers; a hypothetical single-owner marker
would need its own enforcement, but none is currently needed).

**Core axis.** `src/shared/exceptions.py` (generic exception base classes),
`src/shared/enums.py`, and package `__init__.py` files are **not**
tenancy-specific — they are referenced by the framework's own exception
handling and by every entity scaffold regardless of `tenancy`. These move
to a new, always-active `core` axis (`templates/core/default/`), not into
`tenancy/on`. `shared_kernel/value_object.py` (`TenantContext`) and
`shared_kernel/policies.py` (RBAC ordering) remain tenancy-specific and
stay in `tenancy/on`; only `shared_kernel/exceptions.py`'s `DomainError`
base moves to `core`, since it is imported by the framework-agnostic
entity scaffold regardless of tenancy.

**Layout applies to entities, not to kernel axes.** The feature-first /
layer-first choice (§7 step 4) relocates *entity* bounded contexts (`team`,
and anything added via `add-entity`) — it does not relocate `tenancy`,
`auth`, `secrets`, `db`, or `core`, whose paths are fixed regardless of
layout. Because Python import statements are literal text, an entity's own
files (framework-agnostic layer and framework-specific inbound layer)
that import from the entity's *other* layers must render those import
paths through a `modpath` template function bound to the active
`layout.PathResolver`, rather than hardcoding
`from src.team.application....`. `modpath(entity, layer, dotted_module)`
returns the correct dotted Python import path for the current layout —
available wherever entity/composition-fragment templates are executed.
**Layout compatibility is per-framework**: Django cannot express
`layer-first` without an app-per-layer story it doesn't have, so
`internal/compat.FrameworkInfo` gains `ValidLayouts`, filtered by the
wizard exactly like `ValidDBs`. Django starts with `ValidLayouts:
["feature-first"]` only; other frameworks support both.

**Everything else this review found is a plan-level defect, not a
design gap**, and is fixed directly in the revised implementation plan
without a spec change: `go:embed`/test-FS path conventions, running
`text/template` over assembled file content and over rendered file paths
(fixes the literal `{{.ProjectName}}` bug and Django's `{{.ProjectName}}`
directory), atomic-rename using a temp directory on the same filesystem as
the target (fixes `EXDEV`), a symmetric golden-file diff, a real Python
import/boot smoke test (not just "no error" and not swallowed by `|| true`)
run as part of the normal test suite rather than only in CI, restoring
`add-entity`'s skip-if-exists/`--force`/identifier-validation/`--use-case`
behavior from today's `generator/new_context.py` (dropping these was a
regression, not a simplification), and completing the Phase-3 port
inventory (`src/shared/temporal/`, `src/shared/enums.py`,
`src/shared/exceptions.py` were missed by the first plan draft).
