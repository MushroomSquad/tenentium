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

## 14. Second Amendment (2026-09-12, post second-round review of Rev 2 of the plan)

Rev 2 of the implementation plan (built against §13) was itself reviewed
by `oh-my-claudecode:critic` and `oh-my-claudecode:architect`. Both
independently reached the same next-level diagnosis: §13's composition-root
mechanism is the right *concept*, but two things underneath it were still
wrong, and both are design gaps, not implementation slips — they recur in
the plan wherever code is written, so they belong here rather than as
plan-only fixes.

**14.1 — Composition fragments are keyed on the wrong dimension.**
§13 keyed contributions on `framework` (`templates/<axis>/<value>/framework/<fw>/fragment.<marker>.tmpl`).
But the actual thing that varies is the **composition protocol** a
framework speaks — Dishka DI registration, FastAPI's `APIRouter.include_router`,
Flask's `Blueprint` registration, Litestar's `route_handlers` list, Django's
`INSTALLED_APPS`/`urls.py`, Robyn's manual `register(app)` calls — and
three of the five frameworks in scope (FastAPI, Flask, Litestar) share the
*same* DI protocol (Dishka) while differing only in routing protocol. Keying
on `framework` forces byte-identical fragments to be hand-cloned per
framework (verified during review: Rev 2's plan did this with literal `cp`
loops), which is exactly the copy-paste-drift risk §13 was written to
eliminate, just relocated one level down.

**Fix:** `internal/compat.FrameworkInfo` gains `CompositionProtocols
[]string` — the ordered list of protocols that framework speaks, e.g.
`fastapi: ["dishka", "fastapi-router", "fastapi-exceptions"]`,
`flask: ["dishka", "flask-blueprint"]`, `litestar: ["dishka", "litestar-routes"]`,
`django: ["django-apps", "django-urls"]`, `robyn: ["robyn-register"]`.
Composition fragments move to `templates/<axis>/<value>/contrib/<protocol>/fragment.<marker>.tmpl`,
collected for whichever protocols the active framework declares — so a
`di-import`/`di-provide` fragment pair written once under `contrib/dishka/`
serves FastAPI, Flask, and Litestar with no duplication, and a 6th
Dishka-based framework needs no new fragments on any existing kernel axis,
only a `CompositionProtocols` entry naming `"dishka"`.

**14.2 — Kernel axes still carry framework-coupled inbound code, not just
their composition fragments.** §13 only carved out composition-*root*
files (`providers.py`, `router.py`, ...) as framework-scoped. It implicitly
assumed everything else inside `tenancy/on`, `auth/authentik`, and
`secrets/openbao` was framework-neutral. It is not: their inbound HTTP
adapters (route handlers, per-context routers) import the web framework
directly, and moving those trees into a kernel axis wholesale (as §13's own
examples showed) ships FastAPI-only code into every framework's project
regardless of which framework was chosen — the identical failure class §13
exists to prevent, one layer further in.

**Fix:** a kernel axis's directory gains a third reserved subtree,
alongside its ordinary content and its `contrib/<protocol>/` fragments:
`templates/<axis>/<value>/protocol/<protocol>/<same-relative-paths-as-ordinary-content>`.
Files here are rendered **only** when the active framework declares that
protocol, at the same output paths ordinary axis content would use (the
`protocol/<protocol>/` prefix is stripped, not preserved). `tenancy/on`'s
FastAPI-specific router and route handlers move to
`templates/tenancy/on/protocol/fastapi-router/src/tenancy/infrastructure/adapters/inbound/http/**`;
its framework-agnostic domain/application/outbound code stays as ordinary
axis content. The renderer that walks an axis's ordinary content
(`RenderAxis`) must skip both `contrib/` and `protocol/` as reserved
subtrees — walking them unfiltered was the concrete mechanism by which
Rev 2's implementation broke (verified: it caused `{{INSERT:...}}` markers
to be parsed as literal Go templates and produced spurious
"unknown fragment marker" errors on every real axis combination).

**14.3 — An entity must not import a kernel axis's concrete type; it may
depend only on a `core`-defined shape.** The `team` demo entity's
framework-agnostic domain/application code imported `TenantContext`
directly from `tenancy/on` and Authentik client types directly from
`auth/authentik` — so `--tenancy=false` or `--auth self-hosted` broke
`team`'s own import graph, independent of any composition-root or protocol
fix. This is the same class of error as 14.1/14.2 (an axis assuming another
specific axis is active) but at the entity layer.

**Fix:** `core` (§13's always-active axis) defines a structural
`AuthContext` type — a `typing.Protocol` (or an equivalent minimal
dataclass) exposing exactly `sub`, `org_slug`, `roles`, `grants` — the
common shape every auth adapter's context object already has. Entity
domain/application code depends on `core`'s `AuthContext`, never on
`tenancy/on`'s `TenantContext` or any concrete auth adapter's context
class directly; `TenantContext` and `SelfHostedAuthContext` satisfy
`AuthContext` structurally, requiring no inheritance and no change to
either adapter. This makes `--entities team` valid under every
tenancy/auth combination, closing the gap without a declarative
"entity requires axis X" gate (which would only make the failure loud
instead of removing it).

**14.4 — Package `__init__.py` files are derived, not enumerated.**
§13's `core` axis was given earlier as a place to move all of `src/`'s
(empty) `__init__.py` files wholesale. That ships package-marker files for
axes that were never selected (e.g. `src/shared/db/__init__.py` in a
`db=none` project) and is blind to `layout`'s effect on directory shape.
**Fix:** the generation pipeline itself ensures an `__init__.py` exists in
every directory that ends up containing a rendered `.py` file, as a final
step after all axes/entities are rendered and before the atomic write —
derived from the actual output file set, never from a static list.

**14.5 — A fragment that lands inside a Python block body must degrade
gracefully to zero contributions.** A composition template with a marker
as the sole content of a function body (e.g. Flask's
`register_blueprints`) is syntactically invalid Python when nothing
contributes to that marker. **Fix:** any such template must open the
block with a bare `pass` statement before the marker, so an empty render
stays valid regardless of contribution count — a "zero contributions is
default behavior, not an error" is not a corner case here; `db=none`,
`secrets=none`, and `--entities` (empty) are all first-class, encouraged
choices per §2.

**14.6 — `add-entity` should use the mechanism §13 built, not stay at
parity with the tool it replaces.** Composition fragments are now
data collected from axis/entity templates, not a hand-maintained Python
file — so unlike `generator/new_context.py`'s equivalent limitation
(a real, load-bearing constraint under the old design), regenerating a
project's composition-root files after `add-entity` is a re-run of the
same pure assembly step `generate` already performs, over the manifest's
already-recorded axis choices plus the updated entity list. The one real
risk is clobbering a hand-edited composition-root file. **Fix:**
`add-entity` regenerates composition-root files by default, guarded by a
content hash of each composition-root file recorded in the manifest at
`new`/`add-entity` time — if the on-disk file's hash no longer matches the
recorded hash (meaning a human edited it since), `add-entity` leaves it
untouched and prints the specific lines the entity would have
contributed, rather than silently overwriting a hand edit or silently
leaving the registration undone.

Everything else the second review round found — the Django composition
registry referencing a path no task creates, the reverted (and wrong)
`DomainError` import "correction," incorrect provider names/missing
provider imports in cloned fragments, an unconditional `temporal_settings`
import in tenancy's own provider, an oversimplified router/exception-map
composition template that drops real, already-existing behavior (the
`/api/v1` prefix, the health-check route, the four base domain exception
categories), golden fixtures polluted by running the smoke check inside
the fixture directory itself, and several smaller issues — are plan-level
defects with concrete, narrow fixes, addressed directly in the plan's
next revision rather than requiring further spec changes.

## 15. Third Amendment (2026-09-12, post third-round review)

A third review round, against the plan revision implementing §14, found
the protocol-keyed composition mechanism itself sound (neither reviewer
asked for it to be reopened) but surfaced one more layer of the same
"an axis assumes another axis is active" defect family, now at
**kernel-axis-to-kernel-axis** and **framework-axis-to-kernel-axis**
granularity rather than the composition-root or kernel-axis-to-framework
granularity §13/§14 already closed:

**15.1 — `tenancy`'s real outbound adapters are not actually
axis-independent; they are the tenant registry's fixed implementation.**
Reading the live code (again, during this amendment, not from memory):
`TenantProvisioner`'s outbound adapters call Authentik directly (identity
groups), write to a Postgres-backed tenant registry, and reference
OpenBao's tenant secret namespace — this is not incidental coupling to be
engineered away, it is what tenant provisioning *is* in this codebase
(consistent with `docs/ARCHITECTURE.md`'s own description of the
Tenant Zero bootstrap). **Fix:** `tenancy=true` is a compat-enforced
combination, not an independently swappable axis: it requires
`auth=authentik`, `db` to be a `sqlalchemy-*` variant, and
`secrets=openbao`. `temporal` remains genuinely independent (the
`NullTemporalTenancyAdapter` precedent already existing in the codebase
is real optionality, not simulated). This is the same enforcement
pattern §14's `EntityRequirements` already established for `team`,
applied one level up, to an axis rather than an entity.

**15.2 — A framework-owned file that only makes sense combined with a
specific kernel axis belongs under that axis's `protocol/<protocol>/`
subtree, not under the framework's ordinary content — even when the file
originated inside the framework's own directory tree in the source
codebase.** `src/shared/web/bootstrap.py` (Tenant Zero provisioning) is
physically located under `shared/web/` in the current repository, which
made it look like ordinary FastAPI-axis content; it is tenancy-specific
in every way that matters (imports `TenantContext` and every tenancy
use-case module) and must move to
`tenancy/on/protocol/fastapi-router/src/shared/web/bootstrap.py`, with
`application.py`'s import of it (not just its call site) guarded by
`{{if .Tenancy}}`. The general rule: classify a file by what it actually
imports, never by which top-level source directory it currently lives
under.

**15.3 — A guarded call site is not sufficient; the corresponding import
must be guarded identically, and a module split may be required when one
file mixes an always-needed export with a conditionally-needed one.**
`temporal_tenancy_adapter.py` exports both `TemporalTenancyAdapter` (real,
`temporalio`-dependent) and `NullTemporalTenancyAdapter` (no dependency)
from one module with a module-level `temporalio` import — so importing
*either* class pulls in the dependency regardless of which one is
selected by `{{if .Temporal}}`. **Fix:** split into two files so the
null adapter's module has no `temporalio` import at all, and guard the
`AsyncEngine`/`init_models` import in `application.py`'s `_lifespan` the
same way its call site is already guarded, not just the call site alone.

**15.4 — `add-entity`'s composition-root regeneration must render a
freshly-added entity from its scaffold template, not from a template
directory named after the entity.** A newly added entity has no
`templates/entities/<name>/` directory — only `templates/entities/_scaffold/`
does. Regeneration must check whether an entity-named template directory
exists and fall back to `_scaffold` when it does not, and every
framework's `_scaffold` must itself carry the composition fragments
(`di-import`/`di-provide` or that framework's equivalent) that make a
freshly-scaffolded entity's registration actually appear in the
regenerated composition root — without this, §14.6's headline capability
has no working entity to demonstrate it on.

This amendment does not change §13 or §14's mechanism; it is the same
"classify by real import, never by convenience or historical location"
principle, applied one layer further than §14 reached. It also resolves
an internal contradiction the previous revision introduced: §14.3's
"no declarative gate" preference is superseded by 15.1 and by §14's own
`EntityRequirements` implementation for `team` — an enforced compatibility
constraint is the correct answer whenever the coupling is a genuine,
unavoidable feature of a concrete implementation (Authentik as the
identity/group backend, Postgres as the tenant registry, OpenBao as the
secret namespace), not a bug to be abstracted away.

## 16. Fourth Amendment (2026-09-13, post fourth-round review): the tenancy constraint is a biconditional

A fourth review round found §15.1's enforcement one-directional:
`tenancy=true ⇒ auth=authentik ∧ db=sqlalchemy-* ∧ secrets=openbao` was
enforced, but not the reverse. Reading the live code confirms the
reverse is equally required: `src/secrets/domain/policies.py` inherits
from `TenantRolePolicy`, every `src/secrets/application/*/dto.py`
imports `TenantContext`, and `src/shared/auth/http/dependencies.py`
does too — `auth=authentik` and `secrets=openbao` are themselves
tenant-scoped in their own ordinary content, not merely tenancy's
dependencies. `compat.ValidateTenancyConsistency` is therefore a true
biconditional: `tenancy=false` now also rejects `auth=authentik` and
`secrets=openbao`, not just the reverse. `temporal` is unaffected — it
remains the one genuinely independent axis in this combination, per
`NullTemporalTenancyAdapter`'s real optionality.

## 17. Fifth Amendment (2026-09-14, post fifth and sixth-round review): `dishka` is a protocol-gated dependency, and tenancy carries its own framework constraint

A fifth review round found the same recurring defect — "axis A's shipped
content assumes axis B is active" — one layer further out than any prior
round: at the *third-party dependency* level, not the import-graph level.
`src/shared/db/provider.py`, `src/shared/authentik/provider.py`,
`src/secrets/infrastructure/adapters/outbound/openbao/provider.py`, and
`src/shared/temporal/provider.py` all import `dishka` at module level
and nothing else framework-specific — no `fastapi`, no `flask`. Because
none of them import a web framework, an earlier revision of the plan
classified them as axis-agnostic "ordinary content," rendered
unconditionally whenever their axis is selected, regardless of
framework. But `dishka` itself is only installed when the active
framework declares the `dishka` composition protocol (fastapi/flask/
litestar); Django and Robyn are manually wired and never install it.
The result: any Django or Robyn project selecting `db=sqlalchemy-*`,
`auth=authentik`, `secrets=openbao`, or `temporal=on` would render a
module importing a package `pyproject.toml` never lists.

**Generalization:** "does this file import the active framework
directly" is not the test for whether a file belongs under
`protocol/<protocol>/` instead of an axis's ordinary content. The
correct test is "does this file depend on anything that is only
guaranteed present because a specific composition protocol is declared"
— `dishka` itself is exactly such a dependency, imported the same way by
every DI-registration file regardless of which web framework (if any)
ultimately uses it. **Fix:** each of the four provider files above moves
from ordinary content to `protocol/dishka/<same relative path>`, next to
its own `di-import`/`di-provide` fragments (mirroring the pattern
`tenancy/on`'s `TenancyProvider` already used for `protocol/fastapi-router/`).
No dedicated `dishka` dependency fragment is needed for any of them:
`framework/fastapi`, `framework/flask`, and `framework/litestar` each
already contribute `dishka>=1.10.1` unconditionally from their own
`fragment.deps.toml.tmpl`, and a `protocol/dishka/` file only ever
renders when one of those three frameworks is active.

A sixth review round, in the same pass, found that `tenancy=true` itself
has an analogous but distinct gap: `tenancy/on`'s domain/application/
outbound-adapter content is genuinely framework-agnostic ordinary
content and renders correctly for any framework, but the HTTP
routes/provider/bootstrap that make a tenant reachable exist only under
`protocol/fastapi-router/` (§15.2) — so a Flask/Litestar/Robyn project
with `tenancy=true` would render all of tenancy's domain logic with
**no way to reach it**, the same "syntactically valid but silently
unregistered" failure §15.4 names for entities, just one level up: an
axis, not only an entity, can require a specific framework. **Fix:**
`compat.ValidateTenancyFrameworkSupport(tenancy bool, framework string)`
rejects `tenancy=true` for any framework other than `fastapi` in this
revision, called alongside `compat.ValidateTenancyConsistency` at every
input mode (config file, flags, interactive wizard, `Generate`,
Task 36's combination validator) — the same "wire it into all N
call sites, listed explicitly" discipline §14.6/Amendment Four already
established for `ValidateEntities`.
