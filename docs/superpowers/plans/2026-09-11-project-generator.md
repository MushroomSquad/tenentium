# Project Generator Implementation Plan (Rev 6 — post sixth critic/architect review round)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the fixed FastAPI+SQLAlchemy multitenant template with a
single portable Go binary that scaffolds backend projects across multiple
frameworks/DBs/tenancy-modes/layouts via a wizard, and can add new bounded
contexts to an already-generated project.

**Architecture:** A template-composition engine (`internal/engine`) renders
independent axes (framework, db, auth, secrets, temporal, tenancy, core).
Each axis directory has up to three parts: ordinary content (rendered
always, once its axis value is selected), `contrib/<protocol>/` fragments
(collected only for protocols the active framework declares — spec §14.1),
and `protocol/<protocol>/` framework-specific full files (rendered only for
protocols the active framework declares — spec §14.2) — placement in
`protocol/<protocol>/` is required not just for files that import a web
framework directly, but for any file depending on something only a
declared protocol guarantees is installed, `dishka` included (spec §17).
Composition-root files (a framework's `providers.py`, `router.py`,
exception map) are assembled from the fragments every active axis/entity
contributed for that framework's protocols. Entity file paths resolve
through a pluggable layout strategy; entities depend on `core`'s
structural `AuthContext` type, never on a concrete tenancy/auth class
(spec §14.3). Generation is atomic, and package `__init__.py` files are
derived from the actual rendered file set (spec §14.4, `engine.DeriveInitFiles`),
never enumerated — `add-entity` reuses the same derivation against an
on-disk project. A wizard (interactive, config-file, or flags) builds
the `BuildContext`; the same engine, driven by an existing project's
`.generator/manifest.yaml`, powers `add-entity`, including regenerating
composition-root files (hash-guarded against hand edits — spec §14.6).
An axis, not only an entity, can carry its own framework requirement —
`tenancy=true` is fastapi-only in this revision, enforced by
`compat.ValidateTenancyFrameworkSupport` (spec §17) the same way
`compat.EntityRequirements` restricts `team`.

**Tech Stack:** Go 1.22+, `text/template`, `embed`, `github.com/AlecAivazis/survey/v2`, `gopkg.in/yaml.v3`. Generated projects remain Python (FastAPI/Django/Flask/Litestar/Robyn).

**Spec:** `docs/superpowers/specs/2026-09-11-project-generator-design.md` (§13-§17 are all load-bearing for this revision).

## Revision Note (Rev 6, current)

A sixth review round (critic and architect run in parallel against Rev
5) both rejected it, and between them found a wider set of issues than
any prior round — see spec §17 for the two design-level additions this
uncovered. Fixed in this revision:

- **Critic Critical #1 / spec §17**: `dishka` is a protocol-gated
  dependency, not framework-agnostic — `DbProvider`, `AuthentikProvider`,
  `OpenBAOProvider`, and `TemporalProvider` (Tasks 19/22/23/33) all
  imported `dishka` at module level from what was classified as ordinary
  content, rendering unconditionally into Django/Robyn projects that
  never install `dishka`. All four move to `protocol/dishka/`.
- **Critic Critical #2**: Task 31 (`framework/django`) never contributed
  a `django` dependency at all — fixed, plus a `DJANGO_SECRET_KEY` env
  fragment.
- **Critic Critical #3**: Task 33 (`db/sqlalchemy-mysql`) copied a
  `base.py.tmpl` that never existed and omitted the real `base/`
  *package* (`models.py`/`repository.py`/`scpecifications.py`) entirely —
  every `sqlalchemy-mysql` project was broken. Fixed, including the
  drift test's file list.
- **Critic Critical #4**: the round-5 regression test for the
  `_use_case_scaffold`/`AuthContext` fix could not itself pass (`Generate`
  called with an already-existing directory, and no
  `RegisterFastAPIComposition` call). Fixed.
- **Architect B1/B2**: Task 21's own round-5 fix was self-contradictory —
  its render-time assertion could never pass on the configuration it was
  written for, because `temporal_tenancy_adapter.py.tmpl` stayed
  ordinary content with an unconditional `temporalio` dependency backing
  it. Fixed by wrapping the whole file body in `{{if .Temporal}}` instead
  and dropping the unconditional dependency.
- **Architect B3/B4 (Django)**: the smoke check's whole-module walk
  (round 5) surfaced a real `src.{{.ProjectName}}` vs `{{.ProjectName}}`
  module-path mismatch in `wsgi.py`/`manage.py`/`ROOT_URLCONF` that the
  task's own `manage.py`-based verification command couldn't see; and
  the Files list still listed `settings.py`/`urls.py` as ordinary
  content alongside their composition-template versions, which would
  collide. Both fixed, with one path convention stated once and used
  consistently.
- **Architect B5 / spec §17**: `tenancy=true` was selectable (and
  generated by Task 36's validator) for Flask/Litestar/Robyn, none of
  which get tenancy's HTTP routes/provider/bootstrap — rendering dead,
  unreachable domain logic. Fixed via a new
  `compat.ValidateTenancyFrameworkSupport`, wired into all five input
  modes plus the validator, mirroring how `ValidateEntities` was wired
  in Rev 4.
- **Architect B6 / Critic Major #5**: Tasks 24/29 explicitly said
  Litestar/Django/Robyn's generic `_scaffold` needed the same
  composition-fragment treatment Flask got, then Tasks 30-32 didn't do
  it — `add-entity` on those three frameworks wrote files and reported
  success while registering nothing reachable. Fixed for all three.
- **Critic Major #1**: `RunInteractive` (Task 14) called
  `compat.ValidateEntities` before Task 24 defines it — a compile error
  at Task 14's own test step. Fixed by moving the call to Task 24, where
  the other four call sites already live.
- **Critic Major #4**: `--secrets` and every field of `LoadConfig` (auth,
  secrets, project name) were unvalidated, unlike `--auth`'s round-5
  fix — fixed via one shared `validateAdapters` helper plus
  `ValidateIdentifier` wired into `LoadConfig`.
- **Critic Major #6**: `AddEntity` never derived `__init__.py` for a
  freshly scaffolded entity's directories, unlike `Generate` — fixed by
  extracting `Generate`'s derivation into exported `engine.DeriveInitFiles`
  and calling it from `AddEntity` too, seeded from the on-disk tree.
- A self-inflicted instance of the same class the critic just found:
  `temporal/on`'s own `provider.py` (`TemporalProvider`) had the
  identical unconditional-`dishka`-import defect and had not been named
  by either reviewer — caught and fixed while applying the db/auth/secrets
  fixes, using the same `protocol/dishka/` treatment.
- A round of smaller fixes: stale `contrib/dishka` cross-references
  throughout the plan updated to `protocol/dishka`; Task 29's Files list
  claimed a compat change Task 24 already made and cited a test name
  that doesn't exist; a `flag` import missing from `cmd/generator/main.go`
  once Task 27 needs it; `core/default`'s env fragment carried
  FastAPI-only settings into every framework, moved to `framework/fastapi`;
  `secrets/openbao` was missing an explicit `requests` pin and the
  `import asyncio` in `application.py` stayed unconditional despite its
  only call site being `{{if .Tenancy}}`-guarded; `pkgutil.walk_packages`
  had no `onerror` handler, so a broken `__init__.py` could silently hide
  an entire subtree from Task 25's smoke check; a dead `func init(){}`
  in Task 18; and an explicit `git rm -r src/` step was missing, so the
  fully-ported `src/` tree and the retired `generator/new_context.py`
  would otherwise linger in the repository forever.

All of the above are fixed in this revision. A seventh review round is
the next step.

## Prior Revision Note (Rev 4 → Rev 5)

A fifth review round (after Rev 4's "final patch pass") found: a compile
error introduced by that patch pass itself (`interactive.go` called an
undefined `contains()`; fixed to `slices.Contains`); `internal/engine/validate.go`'s
`combinationsToValidate()` cycling `Auth`/`Secrets` independently for
non-tenant combinations, which the newly-biconditional
`ValidateTenancyConsistency` (added in the same patch pass) now rejects
for roughly half of them — fixed by fixing `Auth`/`Secrets` to
`self-hosted`/`none` for every non-tenant combination instead of cycling;
Task 21's Temporal split was incomplete — a **module-level statement**
(`_temporal_settings = get_temporal_settings()`), not just an import,
remained unguarded, and the step's own render-time assertion checked only
for the substring `temporalio`, missing `temporal_settings`/
`get_temporal_settings` — both fixed (and revisited again in Rev 6 — see
above — once the fix itself turned out to be self-contradictory);
and a sixth layer of the plan's recurring defect class, found by the
critic: `_use_case_scaffold` (Task 24's `add-entity --use-case` template)
hardcoded `tenancy/on`'s concrete `TenantContext` instead of `core`'s
`AuthContext`, breaking on any non-tenant project — fixed, with a new
regression test (also revisited in Rev 6 — the test itself didn't work).
Task 25's smoke check was also strengthened from importing only
`src.shared.web.main` to importing every module under `src/`, closing
the general case of "a module nothing on the active import chain reaches
still has a broken import" rather than relying on review rounds to keep
finding one instance at a time — see that task's stated scope boundary
for why this still stops short of invoking `_lifespan` for real.

## Prior Revision Note (Rev 3 → Rev 4)

A third review round (after Rev 3 introduced protocol-keyed fragments,
spec §14) confirmed the protocol mechanism itself is sound and should not
be reopened, but found one more layer of "axis assumes another axis is
active": `framework/fastapi`'s ordinary content hard-imported `tenancy`
(`bootstrap.py`, and `application.py`'s unguarded `AsyncEngine`/
`provision_tenant_zero` imports), `tenancy/on`'s ordinary content
hard-imported `temporalio` regardless of the `Temporal` flag, and
`add-entity` was found completely non-functional — it looked for a
template directory named after the newly-added entity, which never
exists (spec §15, Tasks 18/21/23/27 below). A fourth review round, after
those fixes landed, found the enforcement was one-directional (`tenancy
⇒ auth=authentik/db=sqlalchemy-*/secrets=openbao` was enforced, but not
the reverse — `auth=authentik` and `secrets=openbao` are themselves
tenant-scoped in their own ordinary content, verified by reading
`src/secrets/**`/`src/shared/auth/**` directly), plus several smaller
inconsistencies (a destructive `git mv`+`git rm` sequence for
`bootstrap.py`, a stale 3-argument `ValidateEntities` call in
`wizard.AddEntity`, and the interactive wizard asking `tenancy` before
`framework` so an ineligible combination was still asked-then-rejected
rather than unselectable, per spec §10). `ValidateTenancyConsistency` is
now a true biconditional, the wizard asks `framework` first and
conditions the `tenancy` question on it, `bootstrap.py`'s move is
non-destructive, and the `AddEntity` call site is fixed. Both review
rounds agreed the remaining risk is narrow enough that no fifth review
round is needed — see spec §16 for the biconditional's rationale.

## Prior Revision Note (Rev 2 → Rev 3)

Rev 2 fixed Rev 1's core defect (composition-root files moved verbatim)
but its own implementation of the fix was reviewed a second time and found
broken at the mechanism level: `RenderAxis` walked reserved subtrees
unfiltered (causing `{{INSERT:...}}` markers to be parsed as real Go
templates and fragments to be mis-routed), a kernel axis's own inbound
HTTP code was still framework-coupled (just one layer deeper than the
composition roots Rev 2 fixed), the `team` demo entity imported a concrete
tenancy type so `--tenancy=false --entities team` broke independent of any
composition fix, and per-framework fragment cloning (Task 29/30's `cp`
loops) was both incomplete and factually wrong in places (verified against
the real `src/` tree: wrong provider class name, missing provider,
FastAPI-coupled code cloned into Flask). Rev 3 fixes the mechanism itself
(spec §14): fragments are keyed by **composition protocol**, not
framework, which is also what collapses most of Rev 2's per-framework
cloning into a single shared contribution; kernel axes gain a
`protocol/<protocol>/` subtree for their genuinely framework-specific
inbound files; entities depend on a `core`-defined structural type instead
of a concrete kernel-axis class; and `__init__.py` files are derived by
the pipeline instead of enumerated. This also **shrinks** Phase 5-8's
scope honestly: Flask/Litestar automatically inherit DI wiring for every
kernel axis (shared `dishka` protocol fragments, authored once in Phase 3)
but do **not** get kernel axes' own HTTP routes (tenancy/secrets CRUD) in
this iteration — only their own demo-entity route, which is explicitly
authored per framework same as before. This is a stated scope boundary
(spec §2's baseline bar: bootable, DDD layering, one demo entity, DI
wiring, ports wired — not full route parity with the FastAPI reference
profile), not a silent gap.

## Global Constraints

- Single Go binary; templates embedded via `templates/embed.go`
  (`//go:embed all:.`, package `templates`, exported as `templates.FS`).
  Every renderer takes an `fs.FS` **already rooted at the templates
  directory** — no `"templates"` path prefix is added internally.
- An axis directory (`templates/<axis>/<value>/`) has three parts: (1)
  ordinary content, rendered for every project that selects this axis
  value; (2) `contrib/<protocol>/fragment.<marker>.tmpl`, collected only
  when the active framework's `compat.FrameworkInfo.CompositionProtocols`
  includes `<protocol>`; (3) `protocol/<protocol>/<relpath>`, rendered
  (as ordinary output files, `protocol/<protocol>/` prefix stripped) only
  under the same condition. The renderer that walks part (1) must
  explicitly skip `contrib/` and `protocol/` as reserved top-level names —
  this was Rev 2's concrete breakage and must have a test proving the skip
  (Spec §14.1, §14.2).
- Composition-root files (`templates/framework/<fw>/composition/*.tmpl`)
  are assembled from `contrib/<protocol>/` fragments across every active
  axis and entity. A marker with no matching `{{INSERT:marker}}` in any
  assembled template is a build-time error. A marker whose sole content
  in a template is inside a Python block body (e.g. a function) must be
  preceded by a bare `pass` so zero contributions stays valid Python
  (Spec §14.5).
- `core` (always active) holds framework/tenancy-agnostic Python source
  (exceptions, enums) and the structural `AuthContext` type; entities
  depend on `AuthContext`, never on a concrete tenancy/auth class (Spec
  §14.3). `core` does **not** enumerate package `__init__.py` files —
  the pipeline derives them from the rendered file set (Spec §14.4).
- Layout (feature-first/layer-first) relocates **entities only**; kernel
  axes keep fixed paths. An entity's own cross-layer imports render
  through a `modpath` template function bound to the active
  `layout.PathResolver`. Framework→DB and framework→layout compatibility
  are explicit allow-lists in `internal/compat`.
- Manifest is `.generator/manifest.yaml`, includes `project_name`,
  `generator_version`, and a content hash per composition-root file.
  `add-entity` requires the manifest, never re-asks answered questions,
  regenerates composition-root files by default (skipping any whose
  on-disk hash no longer matches the recorded one — spec §14.6), and
  preserves `generator/new_context.py`'s skip-if-exists/`--force`/
  identifier-validation/`--use-case` UX for scaffolded (non-composition)
  files.
- Generation is atomic: temp dir **on the same filesystem as the target**
  (sibling directory), then one `os.Rename`.
- Every generated project must pass a real Python import/boot check, not
  swallowed by `|| true`; smoke checks copy the project to a scratch
  directory before installing a venv into it, so committed golden
  fixtures are never polluted with `.venv/`.

---

## Phase 0: Go Foundation

### Task 1: Go module, CLI skeleton, subcommand dispatch

**Files:**
- Create: `go.mod`, `go.sum`
- Create: `cmd/generator/main.go`
- Test: `cmd/generator/main_test.go`

**Interfaces:**
- Produces: `main()` dispatching to `run(args []string, stdout, stderr io.Writer) int`, which dispatches `args[1]` to `"new"`/`"add-entity"`, passing `args[2:]` (subcommand name already consumed) to each handler.

- [ ] **Step 1: Initialize the module**

```bash
cd /mnt/Soft/Work/Projects/multitenant-core-template
go mod init projectgen
```

- [ ] **Step 2: Write the failing test**

```go
// cmd/generator/main_test.go
package main

import "bytes"
import "testing"

func TestRun_UnknownCommand_PrintsUsageAndReturnsNonZero(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run([]string{"generator", "bogus"}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit code for unknown command")
	}
	if errOut.Len() == 0 {
		t.Fatalf("expected usage message on stderr")
	}
}

func TestRun_NoArgs_PrintsUsageAndReturnsNonZero(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run([]string{"generator"}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit code when no subcommand given")
	}
}
```

- [ ] **Step 3: Run test to verify it fails**

Run: `go test ./cmd/generator/...`
Expected: FAIL — `run` undefined.

- [ ] **Step 4: Write minimal implementation**

```go
// cmd/generator/main.go
package main

import (
	"fmt"
	"io"
	"os"
)

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) < 2 {
		fmt.Fprintln(stderr, "usage: generator <new|add-entity> [flags]")
		return 1
	}
	switch args[1] {
	case "new":
		fmt.Fprintln(stderr, "not implemented yet")
		return 1
	case "add-entity":
		fmt.Fprintln(stderr, "not implemented yet")
		return 1
	default:
		fmt.Fprintf(stderr, "unknown command %q\nusage: generator <new|add-entity> [flags]\n", args[1])
		return 1
	}
}

func main() {
	os.Exit(run(os.Args, os.Stdout, os.Stderr))
}
```

- [ ] **Step 5: Run test to verify it passes, then commit**

Run: `go test ./cmd/generator/...` — expect PASS.

```bash
git add go.mod go.sum cmd/generator/main.go cmd/generator/main_test.go
git commit -m "Add Go CLI skeleton for the project generator"
```

---

### Task 2: Manifest schema (project name, generator version, composition-root hashes)

**Files:**
- Create: `internal/manifest/manifest.go`
- Test: `internal/manifest/manifest_test.go`

**Interfaces:**
- Produces: `manifest.Manifest{GeneratorVersion, ProjectName, Framework, DB, Layout, AuthAdapter, SecretsAdapter string; Tenancy, Temporal bool; Entities []string; CompositionHashes map[string]string}`; `manifest.Load(path string) (*Manifest, error)`; `(*Manifest) Save(path string) error`.

`CompositionHashes` maps a composition-root file's project-relative path
to a hex-encoded SHA-256 of its content at the time the generator last
wrote it — this is what lets `add-entity` (Task 27) tell a hand-edited
composition-root file apart from an untouched one (spec §14.6).

- [ ] **Step 1: Write the failing test**

```go
// internal/manifest/manifest_test.go
package manifest

import (
	"path/filepath"
	"reflect"
	"testing"
)

func TestSaveThenLoad_RoundTrips(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, ".generator", "manifest.yaml")

	m := &Manifest{
		GeneratorVersion: "0.1.0", ProjectName: "acme", Framework: "fastapi",
		DB: "sqlalchemy-postgres", Tenancy: true, Layout: "feature-first",
		AuthAdapter: "authentik", SecretsAdapter: "openbao", Temporal: false,
		Entities: []string{"team"},
		CompositionHashes: map[string]string{
			"src/shared/di/providers.py": "deadbeef",
		},
	}

	if err := m.Save(path); err != nil {
		t.Fatalf("Save() error = %v", err)
	}
	loaded, err := Load(path)
	if err != nil {
		t.Fatalf("Load() error = %v", err)
	}
	if !reflect.DeepEqual(m, loaded) {
		t.Fatalf("round-trip mismatch:\nwant %+v\ngot  %+v", m, loaded)
	}
}

func TestLoad_MissingFile_ReturnsError(t *testing.T) {
	_, err := Load(filepath.Join(t.TempDir(), "nope", "manifest.yaml"))
	if err == nil {
		t.Fatalf("expected error for missing manifest")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/manifest/...` — FAIL, package undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/manifest/manifest.go
package manifest

import (
	"fmt"
	"os"
	"path/filepath"

	"gopkg.in/yaml.v3"
)

type Manifest struct {
	GeneratorVersion  string            `yaml:"generator_version"`
	ProjectName       string            `yaml:"project_name"`
	Framework         string            `yaml:"framework"`
	DB                string            `yaml:"db"`
	Tenancy           bool              `yaml:"tenancy"`
	Layout            string            `yaml:"layout"`
	AuthAdapter       string            `yaml:"auth_adapter"`
	SecretsAdapter    string            `yaml:"secrets_adapter"`
	Temporal          bool              `yaml:"temporal"`
	Entities          []string          `yaml:"entities"`
	CompositionHashes map[string]string `yaml:"composition_hashes"`
}

func Load(path string) (*Manifest, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("reading manifest at %s: %w", path, err)
	}
	var m Manifest
	if err := yaml.Unmarshal(data, &m); err != nil {
		return nil, fmt.Errorf("parsing manifest at %s: %w", path, err)
	}
	return &m, nil
}

func (m *Manifest) Save(path string) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("creating manifest dir: %w", err)
	}
	data, err := yaml.Marshal(m)
	if err != nil {
		return fmt.Errorf("encoding manifest: %w", err)
	}
	if err := os.WriteFile(path, data, 0o644); err != nil {
		return fmt.Errorf("writing manifest at %s: %w", path, err)
	}
	return nil
}
```

- [ ] **Step 4: Run test to verify it passes, then commit**

```bash
go get gopkg.in/yaml.v3
go test ./internal/manifest/...
git add go.mod go.sum internal/manifest/
git commit -m "Add project manifest with project_name and composition-root content hashes"
```

---

### Task 3: Compatibility table — DB, layout, and composition protocols per framework

**Files:**
- Create: `internal/compat/compat.go`
- Test: `internal/compat/compat_test.go`

**Interfaces:**
- Produces: `compat.DIMechanism` (`DIDishka`, `DIManual`); `compat.FrameworkInfo{Name string; ValidDBs, ValidLayouts, CompositionProtocols []string; DI DIMechanism}`; `compat.Frameworks map[string]FrameworkInfo`; `compat.ValidDBsFor`, `compat.ValidLayoutsFor`, `compat.ProtocolsFor(framework string) ([]string, error)`; `compat.Validate(framework, db, layout string) error`.

Protocol assignment (spec §14.1) — this is the table both review rounds
converged on needing: FastAPI/Flask/Litestar share the `dishka` DI
protocol (so a `contrib/dishka/` fragment written once serves all three);
routing/registration protocols (`fastapi-router`, `fastapi-exceptions`)
are FastAPI-only in this iteration, per this revision's stated scope
boundary — Flask/Litestar/Django/Robyn get their own demo-entity route
wired directly (Tasks 29-32), not through a shared kernel-axis routing
protocol, because no kernel axis in this plan declares a
`flask-blueprint`/`litestar-routes`/`django-urls`/`robyn-register`
contribution (that is future work, not required by spec §2's baseline
bar).

- [ ] **Step 1: Write the failing test**

```go
// internal/compat/compat_test.go
package compat

import "testing"

func TestProtocolsFor_SharedDishkaAcrossThreeFrameworks(t *testing.T) {
	for _, fw := range []string{"fastapi", "flask", "litestar"} {
		protocols, err := ProtocolsFor(fw)
		if err != nil {
			t.Fatalf("ProtocolsFor(%q) error: %v", fw, err)
		}
		found := false
		for _, p := range protocols {
			if p == "dishka" {
				found = true
			}
		}
		if !found {
			t.Errorf("%q should declare the dishka protocol, got %v", fw, protocols)
		}
	}
}

func TestProtocolsFor_ManualFrameworksDeclareNoDishka(t *testing.T) {
	for _, fw := range []string{"django", "robyn"} {
		protocols, _ := ProtocolsFor(fw)
		for _, p := range protocols {
			if p == "dishka" {
				t.Errorf("%q should not declare dishka (DI is manual)", fw)
			}
		}
	}
}

func TestProtocolsFor_OnlyFastAPIHasRoutingProtocols(t *testing.T) {
	fastapiProtocols, _ := ProtocolsFor("fastapi")
	if !contains(fastapiProtocols, "fastapi-router") || !contains(fastapiProtocols, "fastapi-exceptions") {
		t.Errorf("fastapi protocols = %v, want fastapi-router and fastapi-exceptions", fastapiProtocols)
	}
	for _, fw := range []string{"flask", "litestar", "django", "robyn"} {
		protocols, _ := ProtocolsFor(fw)
		if contains(protocols, "fastapi-router") {
			t.Errorf("%q should not declare fastapi-router", fw)
		}
	}
}

func TestValidLayoutsFor_Django_FeatureFirstOnly(t *testing.T) {
	layouts, _ := ValidLayoutsFor("django")
	if len(layouts) != 1 || layouts[0] != "feature-first" {
		t.Errorf("django layouts = %v, want [feature-first]", layouts)
	}
}

func TestValidate_DjangoWithSQLAlchemy_Rejected(t *testing.T) {
	if err := Validate("django", "sqlalchemy-postgres", "feature-first"); err == nil {
		t.Fatalf("expected django+sqlalchemy-postgres to be rejected")
	}
}

func TestValidate_FastAPIWithSQLAlchemyFeatureFirst_Accepted(t *testing.T) {
	if err := Validate("fastapi", "sqlalchemy-postgres", "feature-first"); err != nil {
		t.Fatalf("expected valid combination, got %v", err)
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/compat/...` — FAIL, package undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/compat/compat.go
package compat

import "fmt"

type DIMechanism string

const (
	DIDishka DIMechanism = "dishka"
	DIManual DIMechanism = "manual"
)

var bothLayouts = []string{"feature-first", "layer-first"}
var featureFirstOnly = []string{"feature-first"}
var sqlOrNoDB = []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"}

type FrameworkInfo struct {
	Name                 string
	ValidDBs             []string
	ValidLayouts         []string
	CompositionProtocols []string
	DI                   DIMechanism
}

var Frameworks = map[string]FrameworkInfo{
	"fastapi": {
		Name: "fastapi", DI: DIDishka, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"dishka", "fastapi-router", "fastapi-exceptions"},
	},
	"flask": {
		Name: "flask", DI: DIDishka, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"dishka"},
	},
	"litestar": {
		Name: "litestar", DI: DIDishka, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"dishka"},
	},
	"robyn": {
		Name: "robyn", DI: DIManual, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"robyn-register"},
	},
	"django": {
		Name: "django", DI: DIManual, ValidLayouts: featureFirstOnly,
		ValidDBs:             []string{"django-orm-postgres", "django-orm-mysql", "django-orm-sqlite", "mongodb"},
		CompositionProtocols: []string{"django-apps", "django-urls"},
	},
}

func ValidDBsFor(framework string) ([]string, error) {
	info, ok := Frameworks[framework]
	if !ok {
		return nil, fmt.Errorf("unknown framework %q", framework)
	}
	return info.ValidDBs, nil
}

func ValidLayoutsFor(framework string) ([]string, error) {
	info, ok := Frameworks[framework]
	if !ok {
		return nil, fmt.Errorf("unknown framework %q", framework)
	}
	return info.ValidLayouts, nil
}

func ProtocolsFor(framework string) ([]string, error) {
	info, ok := Frameworks[framework]
	if !ok {
		return nil, fmt.Errorf("unknown framework %q", framework)
	}
	return info.CompositionProtocols, nil
}

func Validate(framework, db, layout string) error {
	dbs, err := ValidDBsFor(framework)
	if err != nil {
		return err
	}
	if !contains(dbs, db) {
		return fmt.Errorf("db %q is not valid for framework %q (valid: %v)", db, framework, dbs)
	}
	layouts, _ := ValidLayoutsFor(framework)
	if !contains(layouts, layout) {
		return fmt.Errorf("layout %q is not valid for framework %q (valid: %v)", layout, framework, layouts)
	}
	return nil
}

// ValidateTenancyConsistency enforces spec §15.1/§16: tenancy=true is not
// an independently swappable axis in this codebase — TenantProvisioner's
// outbound adapters ARE Authentik (identity groups), a sqlalchemy-backed
// tenant registry, and OpenBao (tenant secret namespace). The relationship
// is a true biconditional, not one-directional: auth=authentik and
// secrets=openbao are THEMSELVES tenant-scoped in their own ordinary
// content (verified by reading the live src/secrets/**, src/shared/auth/**
// — both import TenantContext/TenantRolePolicy directly), so selecting
// either without tenancy=true is equally broken as the reverse. temporal
// stays genuinely independent (NullTemporalTenancyAdapter is real
// optionality) and is not part of this constraint.
func ValidateTenancyConsistency(tenancy bool, db, authAdapter, secretsAdapter string) error {
	if !tenancy {
		if authAdapter == "authentik" {
			return fmt.Errorf("auth=authentik requires tenancy=true in this revision")
		}
		if secretsAdapter == "openbao" {
			return fmt.Errorf("secrets=openbao requires tenancy=true in this revision")
		}
		return nil
	}
	if authAdapter != "authentik" {
		return fmt.Errorf("tenancy=true requires auth=authentik, got %q", authAdapter)
	}
	if db != "sqlalchemy-postgres" && db != "sqlalchemy-mysql" {
		return fmt.Errorf("tenancy=true requires a sqlalchemy-* db, got %q", db)
	}
	if secretsAdapter != "openbao" {
		return fmt.Errorf("tenancy=true requires secrets=openbao, got %q", secretsAdapter)
	}
	return nil
}

// tenancySupportedFrameworks lists frameworks whose FastAPI-router-shaped
// protocol subtree tenancy/on actually renders into (TenancyProvider,
// tenancy's inbound HTTP routes, bootstrap.py — Task 21) in this
// revision. tenancy/on's ordinary content (domain/application/outbound
// adapters) renders for any framework regardless, but without this check
// a Flask/Litestar/Robyn project with tenancy=true would render all of
// that with no way to reach it — the same "syntactically valid but
// silently unregistered" failure spec §15.4 exists to prevent for
// entities, one level up: an axis, not just an entity, can have a
// framework requirement. Round-6 architect review, finding B5.
var tenancySupportedFrameworks = []string{"fastapi"}

func ValidateTenancyFrameworkSupport(tenancy bool, framework string) error {
	if !tenancy {
		return nil
	}
	if !contains(tenancySupportedFrameworks, framework) {
		return fmt.Errorf("tenancy=true is only supported for framework=fastapi in this revision (tenancy's HTTP routes/provider/bootstrap have no protocol subtree for %q yet), got framework=%q", framework, framework)
	}
	return nil
}

func contains(xs []string, x string) bool {
	for _, v := range xs {
		if v == x {
			return true
		}
	}
	return false
}
```

- [ ] **Step 4: Write the failing test for the new consistency check, then run and commit**

```go
// internal/compat/compat_test.go (append)
func TestValidateTenancyConsistency_TenancyOffAllowsSelfHostedAndNone(t *testing.T) {
	if err := ValidateTenancyConsistency(false, "none", "self-hosted", "none"); err != nil {
		t.Fatalf("expected no error when tenancy=false, got %v", err)
	}
}

func TestValidateTenancyConsistency_TenancyOffRejectsAuthentikOrOpenbao(t *testing.T) {
	if err := ValidateTenancyConsistency(false, "sqlalchemy-postgres", "authentik", "none"); err == nil {
		t.Fatalf("expected error: auth=authentik requires tenancy=true")
	}
	if err := ValidateTenancyConsistency(false, "sqlalchemy-postgres", "self-hosted", "openbao"); err == nil {
		t.Fatalf("expected error: secrets=openbao requires tenancy=true")
	}
}

func TestValidateTenancyConsistency_TenancyOnRequiresAuthentikSQLAlchemyOpenbao(t *testing.T) {
	if err := ValidateTenancyConsistency(true, "sqlalchemy-postgres", "authentik", "openbao"); err != nil {
		t.Fatalf("expected valid combination, got %v", err)
	}
	if err := ValidateTenancyConsistency(true, "none", "authentik", "openbao"); err == nil {
		t.Fatalf("expected error: tenancy=true with db=none")
	}
	if err := ValidateTenancyConsistency(true, "sqlalchemy-postgres", "self-hosted", "openbao"); err == nil {
		t.Fatalf("expected error: tenancy=true with auth=self-hosted")
	}
	if err := ValidateTenancyConsistency(true, "sqlalchemy-postgres", "authentik", "none"); err == nil {
		t.Fatalf("expected error: tenancy=true with secrets=none")
	}
}

func TestValidateTenancyFrameworkSupport(t *testing.T) {
	if err := ValidateTenancyFrameworkSupport(true, "fastapi"); err != nil {
		t.Fatalf("expected fastapi to support tenancy, got %v", err)
	}
	if err := ValidateTenancyFrameworkSupport(false, "flask"); err != nil {
		t.Fatalf("expected no error when tenancy=false regardless of framework, got %v", err)
	}
	for _, fw := range []string{"flask", "litestar", "django", "robyn"} {
		if err := ValidateTenancyFrameworkSupport(true, fw); err == nil {
			t.Fatalf("expected tenancy=true with framework=%q to be rejected", fw)
		}
	}
}
```

```bash
go test ./internal/compat/...
git add internal/compat/
git commit -m "Add compatibility table with composition protocols per framework and tenancy consistency enforcement"
```

**Wire `ValidateTenancyConsistency` into every place `compat.Validate` is
already called** (`wizard.ParseFlags`, `wizard.LoadConfig`,
`wizard.RunInteractive`, `engine.Generate`) — one additional call
alongside the existing one at each of the four sites, added when each is
written (Tasks 12, 14, 15) rather than retrofitted later, to avoid the
signature-churn pattern the third review round flagged in the entity
version of this same idea.

---

## Phase 1: Template Composition Engine Core

### Task 4: BuildContext and active-axes computation

**Files:**
- Create: `internal/engine/context.go`
- Test: `internal/engine/context_test.go`

**Interfaces:**
- Produces: `engine.BuildContext{ProjectName, Framework, DB, Layout, AuthAdapter, SecretsAdapter string; Tenancy, Temporal bool; Entities []string}`; `engine.AxisSelection{Axis, Value string}`; `(BuildContext) ActiveAxes() []AxisSelection` (always includes `core`).

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/context_test.go
package engine

import "testing"

func TestActiveAxes_IncludesCoreAndAllAxes(t *testing.T) {
	bc := BuildContext{
		Framework: "fastapi", DB: "sqlalchemy-postgres",
		AuthAdapter: "authentik", SecretsAdapter: "openbao",
		Tenancy: true, Temporal: false,
	}
	want := map[string]string{
		"core": "default", "framework": "fastapi", "db": "sqlalchemy-postgres",
		"auth": "authentik", "secrets": "openbao", "tenancy": "on", "temporal": "off",
	}
	axes := bc.ActiveAxes()
	if len(axes) != len(want) {
		t.Fatalf("got %d axes, want %d: %+v", len(axes), len(want), axes)
	}
	for _, a := range axes {
		if want[a.Axis] != a.Value {
			t.Errorf("axis %q = %q, want %q", a.Axis, a.Value, want[a.Axis])
		}
	}
}

func TestActiveAxes_TenancyOffTemporalOn(t *testing.T) {
	bc := BuildContext{Tenancy: false, Temporal: true}
	found := map[string]string{}
	for _, a := range bc.ActiveAxes() {
		found[a.Axis] = a.Value
	}
	if found["tenancy"] != "off" || found["temporal"] != "on" {
		t.Errorf("got tenancy=%q temporal=%q", found["tenancy"], found["temporal"])
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/...` — FAIL, package undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/context.go
package engine

type BuildContext struct {
	ProjectName    string
	Framework      string
	DB             string
	Layout         string
	AuthAdapter    string
	SecretsAdapter string
	Tenancy        bool
	Temporal       bool
	Entities       []string
}

type AxisSelection struct {
	Axis  string
	Value string
}

func (bc BuildContext) ActiveAxes() []AxisSelection {
	tenancy, temporal := "off", "off"
	if bc.Tenancy {
		tenancy = "on"
	}
	if bc.Temporal {
		temporal = "on"
	}
	return []AxisSelection{
		{Axis: "core", Value: "default"},
		{Axis: "framework", Value: bc.Framework},
		{Axis: "db", Value: bc.DB},
		{Axis: "auth", Value: bc.AuthAdapter},
		{Axis: "secrets", Value: bc.SecretsAdapter},
		{Axis: "tenancy", Value: tenancy},
		{Axis: "temporal", Value: temporal},
	}
}
```

- [ ] **Step 4: Run test to verify it passes, then commit**

```bash
go test ./internal/engine/...
git add internal/engine/context.go internal/engine/context_test.go
git commit -m "Add BuildContext and active-axes computation"
```

---

### Task 5: `renderTree` primitive with explicit reserved-subtree skipping

**Files:**
- Create: `internal/engine/render.go`
- Create: `internal/engine/testdata/framework/demo/main.py.tmpl`
- Create: `internal/engine/testdata/framework/demo/fragment.deps.toml.tmpl`
- Create: `internal/engine/testdata/framework/demo/composition/providers.py.tmpl` (must NOT be swept into `RenderAxis("framework","demo",...)`'s output — this is the exact defect the second review found)
- Create: `internal/engine/testdata/framework/demo/entity-inbound/x/infrastructure/route.py.tmpl` (same — must not leak into ordinary axis output)
- Create: `internal/engine/testdata/db/demo-db/contrib/demo-protocol/fragment.di-import.py.tmpl` (must not leak into `RenderAxis("db","demo-db",...)`'s output either)
- Test: `internal/engine/render_test.go`

**Interfaces:**
- Produces: `engine.RenderedFile{RelPath string; Content []byte}`; `engine.RenderedFragment{Name string; Content []byte}`; `engine.AxisOutput{Files []RenderedFile; Fragments []RenderedFragment}`; `engine.renderTree(templatesFS fs.FS, root string, bc any, skipTopLevel []string) (AxisOutput, error)` (unexported — the shared walker); `engine.RenderAxis(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, error)` — calls `renderTree` with `root=path.Join(axis,value)` and `skipTopLevel=["contrib","protocol","composition","entity-inbound"]` (the last two only matter for the `framework` axis, but skipping them unconditionally is harmless and simpler than branching on axis name).

This is the fix for the second review's most severe finding: Rev 2's
`RenderAxis` walked every subtree with no exclusions, so composition
templates (containing literal `{{INSERT:...}}`, which Go's
`text/template` parses as a call to an undefined function `INSERT`, not
inert text — verified during review) were parsed and either crashed or
were mis-classified as ordinary fragments.

- [ ] **Step 1: Create the test fixtures**

```bash
mkdir -p internal/engine/testdata/framework/demo/composition
mkdir -p internal/engine/testdata/framework/demo/entity-inbound/x/infrastructure
mkdir -p internal/engine/testdata/db/demo-db/contrib/demo-protocol
```

```python
# internal/engine/testdata/framework/demo/main.py.tmpl
# Generated for {{.ProjectName}}
print("hello from {{.Framework}}")
```

```toml
# internal/engine/testdata/framework/demo/fragment.deps.toml.tmpl
demo-framework = "1.0.0"
```

```python
# internal/engine/testdata/framework/demo/composition/providers.py.tmpl
providers = [
{{INSERT:di-provide}}
]
```

```python
# internal/engine/testdata/framework/demo/entity-inbound/x/infrastructure/route.py.tmpl
# would only be reached via entity rendering (Task 8), never via RenderAxis
```

```python
# internal/engine/testdata/db/demo-db/contrib/demo-protocol/fragment.di-import.py.tmpl
from src.shared.db.provider import DbProvider
```

- [ ] **Step 2: Write the failing test**

```go
// internal/engine/render_test.go
package engine

import (
	"os"
	"testing"
)

func TestRenderAxis_RendersFilesAndFragments(t *testing.T) {
	fsys := os.DirFS("testdata")
	bc := BuildContext{ProjectName: "acme", Framework: "demo"}

	out, err := RenderAxis(fsys, "framework", "demo", bc)
	if err != nil {
		t.Fatalf("RenderAxis error: %v", err)
	}
	if len(out.Files) != 1 || out.Files[0].RelPath != "main.py" {
		t.Fatalf("Files = %+v, want exactly main.py", out.Files)
	}
	if len(out.Fragments) != 1 || out.Fragments[0].Name != "deps" {
		t.Fatalf("Fragments = %+v, want exactly one 'deps' fragment", out.Fragments)
	}
}

func TestRenderAxis_SkipsCompositionAndEntityInboundSubtrees(t *testing.T) {
	fsys := os.DirFS("testdata")
	out, err := RenderAxis(fsys, "framework", "demo", BuildContext{Framework: "demo"})
	if err != nil {
		t.Fatalf("RenderAxis error: %v", err)
	}
	for _, f := range out.Files {
		if f.RelPath == "composition/providers.py" {
			t.Fatalf("composition/ subtree leaked into ordinary axis output: %+v", out.Files)
		}
	}
	for _, f := range out.Files {
		if f.RelPath == "entity-inbound/x/infrastructure/route.py" {
			t.Fatalf("entity-inbound/ subtree leaked into ordinary axis output: %+v", out.Files)
		}
	}
	// The composition template's {{INSERT:di-provide}} must not have been
	// parsed at all (it would error, since INSERT is not a template func) —
	// reaching this line without an error from RenderAxis already proves
	// the skip happened before parsing, not just after.
}

func TestRenderAxis_SkipsContribSubtree(t *testing.T) {
	fsys := os.DirFS("testdata")
	out, err := RenderAxis(fsys, "db", "demo-db", BuildContext{})
	if err != nil {
		t.Fatalf("RenderAxis error: %v", err)
	}
	for _, f := range out.Fragments {
		if f.Name == "di-import" {
			t.Fatalf("contrib/ fragment leaked into RenderAxis's ordinary fragment output: %+v", out.Fragments)
		}
	}
}

func TestRenderAxis_MissingAxisValue_Errors(t *testing.T) {
	fsys := os.DirFS("testdata")
	if _, err := RenderAxis(fsys, "framework", "does-not-exist", BuildContext{}); err == nil {
		t.Fatalf("expected error for missing axis directory")
	}
}
```

- [ ] **Step 3: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestRenderAxis`
Expected: FAIL — `RenderAxis` undefined.

- [ ] **Step 4: Write minimal implementation**

```go
// internal/engine/render.go
package engine

import (
	"bytes"
	"fmt"
	"io/fs"
	"path"
	"strings"
	"text/template"
)

type RenderedFile struct {
	RelPath string
	Content []byte
}

type RenderedFragment struct {
	Name    string
	Content []byte
}

type AxisOutput struct {
	Files     []RenderedFile
	Fragments []RenderedFragment
}

// renderPath executes `rel` itself as a text/template, then strips ".tmpl".
func renderPath(rel string, data any) (string, error) {
	tmpl, err := template.New("path").Parse(rel)
	if err != nil {
		return "", fmt.Errorf("parsing path template %q: %w", rel, err)
	}
	var buf bytes.Buffer
	if err := tmpl.Execute(&buf, data); err != nil {
		return "", fmt.Errorf("executing path template %q: %w", rel, err)
	}
	return strings.TrimSuffix(buf.String(), ".tmpl"), nil
}

// renderTree walks `root` inside templatesFS, skipping any top-level
// child of `root` whose name is in skipTopLevel, and classifies every
// remaining file as a fragment (basename starts with "fragment.") or an
// ordinary output file. `.gitkeep` files are skipped entirely (they exist
// only so an otherwise-empty axis directory survives in git).
func renderTree(templatesFS fs.FS, root string, bc BuildContext, funcs template.FuncMap, skipTopLevel []string) (AxisOutput, error) {
	var out AxisOutput
	entries, err := fs.ReadDir(templatesFS, root)
	if err != nil {
		return AxisOutput{}, fmt.Errorf("reading %s: %w", root, err)
	}

	skip := map[string]bool{}
	for _, s := range skipTopLevel {
		skip[s] = true
	}

	for _, entry := range entries {
		if entry.IsDir() && skip[entry.Name()] {
			continue
		}
		childRoot := path.Join(root, entry.Name())
		err := fs.WalkDir(templatesFS, childRoot, func(p string, d fs.DirEntry, err error) error {
			if err != nil || d.IsDir() {
				return err
			}
			if d.Name() == ".gitkeep" {
				return nil
			}
			rel := strings.TrimPrefix(strings.TrimPrefix(p, root), "/")

			raw, err := fs.ReadFile(templatesFS, p)
			if err != nil {
				return fmt.Errorf("reading %s: %w", p, err)
			}
			tmpl, err := template.New(p).Funcs(funcs).Parse(string(raw))
			if err != nil {
				return fmt.Errorf("parsing template %s: %w", p, err)
			}
			var buf bytes.Buffer
			if err := tmpl.Execute(&buf, bc); err != nil {
				return fmt.Errorf("executing template %s: %w", p, err)
			}

			outPath, err := renderPath(rel, bc)
			if err != nil {
				return err
			}
			base := path.Base(outPath)
			if strings.HasPrefix(base, "fragment.") {
				name := strings.SplitN(strings.TrimPrefix(base, "fragment."), ".", 2)[0]
				out.Fragments = append(out.Fragments, RenderedFragment{Name: name, Content: buf.Bytes()})
			} else {
				out.Files = append(out.Files, RenderedFile{RelPath: outPath, Content: buf.Bytes()})
			}
			return nil
		})
		if err != nil {
			return AxisOutput{}, err
		}
	}
	return out, nil
}

func RenderAxis(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, error) {
	root := path.Join(axis, value)
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return AxisOutput{}, fmt.Errorf("axis %s/%s not found: %w", axis, value, err)
	}
	return renderTree(templatesFS, root, bc, nil, []string{"contrib", "protocol", "composition", "entity-inbound"})
}
```

- [ ] **Step 5: Run test to verify it passes, then commit**

```bash
go test ./internal/engine/...
git add internal/engine/render.go internal/engine/render_test.go internal/engine/testdata/
git commit -m "Add renderTree with explicit skipping of contrib/protocol/composition/entity-inbound subtrees"
```

---

### Task 6: Fragment assembler (renders `text/template` over the merged result; rejects unknown fragment names)

**Files:**
- Create: `internal/engine/assemble.go`
- Test: `internal/engine/assemble_test.go`

**Interfaces:**
- Produces: `engine.Assemble(fragmentsByName map[string][]RenderedFragment, templates map[string]string, data any) (map[string][]byte, error)`. Composition-root file **paths** may themselves be templated (needed by Django, whose `settings.py`/`urls.py` live under a `{{.ProjectName}}`-named package) — `Assemble` runs `renderPath` over each template map key before writing to the result, exactly as `renderTree` already does for ordinary file paths, so this is one mechanism, not two.

Any template registered here whose sole marker content sits inside a
Python block body (a function, a loop) must open that block with a bare
`pass` statement before the marker — this is a template-authoring rule
(spec §14.5), not an `Assemble` code path; `Assemble` itself only ever
joins contributed lines with `\n`, it does not know about Python syntax.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/assemble_test.go
package engine

import (
	"strings"
	"testing"
)

func TestAssemble_MergesFragmentsAndRendersTemplate(t *testing.T) {
	base := map[string]string{
		"pyproject.toml": "[project]\nname = \"{{.ProjectName}}\"\ndependencies = [\n{{INSERT:deps}}\n]\n",
	}
	fragments := map[string][]RenderedFragment{
		"deps": {
			{Name: "deps", Content: []byte(`  "fastapi==0.115.5",`)},
			{Name: "deps", Content: []byte(`  "sqlalchemy==2.0.36",`)},
		},
	}
	out, err := Assemble(fragments, base, BuildContext{ProjectName: "acme"})
	if err != nil {
		t.Fatalf("Assemble error: %v", err)
	}
	content := string(out["pyproject.toml"])
	if !strings.Contains(content, `name = "acme"`) {
		t.Errorf("ProjectName not rendered:\n%s", content)
	}
	if !strings.Contains(content, `"fastapi==0.115.5",`) || !strings.Contains(content, `"sqlalchemy==2.0.36",`) {
		t.Fatalf("fragments not merged:\n%s", content)
	}
}

func TestAssemble_TemplatesTheOutputPathKey(t *testing.T) {
	base := map[string]string{
		"src/{{.ProjectName}}/settings.py": "INSTALLED_APPS = [\n{{INSERT:installed-app}}\n]\n",
	}
	out, err := Assemble(map[string][]RenderedFragment{}, base, BuildContext{ProjectName: "acme"})
	if err != nil {
		t.Fatalf("Assemble error: %v", err)
	}
	if _, ok := out["src/acme/settings.py"]; !ok {
		t.Fatalf("expected templated key 'src/acme/settings.py', got keys %v", keysOf(out))
	}
}

func keysOf(m map[string][]byte) []string {
	ks := make([]string, 0, len(m))
	for k := range m {
		ks = append(ks, k)
	}
	return ks
}

func TestAssemble_UnknownFragmentName_Errors(t *testing.T) {
	base := map[string]string{"README.md": "# {{.ProjectName}}\n{{INSERT:readme-sections}}\n"}
	fragments := map[string][]RenderedFragment{"typo-marker": {{Name: "typo-marker", Content: []byte("oops")}}}
	if _, err := Assemble(fragments, base, BuildContext{}); err == nil {
		t.Fatalf("expected error for fragment name with no matching marker")
	}
}

func TestAssemble_NoFragmentsForMarker_LeavesEmpty(t *testing.T) {
	base := map[string]string{"README.md": "# Project\n{{INSERT:readme-sections}}\n"}
	out, err := Assemble(map[string][]RenderedFragment{}, base, BuildContext{})
	if err != nil {
		t.Fatalf("Assemble error: %v", err)
	}
	if strings.Contains(string(out["README.md"]), "INSERT") {
		t.Fatalf("marker not cleared: %s", out["README.md"])
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestAssemble`
Expected: FAIL — `Assemble` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/assemble.go
package engine

import (
	"bytes"
	"fmt"
	"regexp"
	"strings"
	"text/template"
)

var insertMarkerPattern = regexp.MustCompile(`\{\{INSERT:([a-zA-Z0-9_-]+)\}\}`)

func Assemble(fragmentsByName map[string][]RenderedFragment, templates map[string]string, data any) (map[string][]byte, error) {
	knownMarkers := map[string]bool{}
	for _, tmpl := range templates {
		for _, m := range insertMarkerPattern.FindAllStringSubmatch(tmpl, -1) {
			knownMarkers[m[1]] = true
		}
	}
	for name := range fragmentsByName {
		if !knownMarkers[name] {
			return nil, fmt.Errorf("fragment name %q has no matching {{INSERT:%s}} marker in any assembled template", name, name)
		}
	}

	result := make(map[string][]byte, len(templates))
	for filePath, tmpl := range templates {
		content := insertMarkerPattern.ReplaceAllStringFunc(tmpl, func(marker string) string {
			name := insertMarkerPattern.FindStringSubmatch(marker)[1]
			frags := fragmentsByName[name]
			parts := make([]string, len(frags))
			for i, f := range frags {
				parts[i] = string(f.Content)
			}
			return strings.Join(parts, "\n")
		})

		t, err := template.New(filePath).Parse(content)
		if err != nil {
			return nil, fmt.Errorf("parsing assembled template %s: %w", filePath, err)
		}
		var buf bytes.Buffer
		if err := t.Execute(&buf, data); err != nil {
			return nil, fmt.Errorf("executing assembled template %s: %w", filePath, err)
		}

		renderedPath, err := renderPath(filePath+".tmpl", data) // reuse renderPath's ".tmpl" strip convention
		if err != nil {
			return nil, fmt.Errorf("templating assembled file path %q: %w", filePath, err)
		}
		result[renderedPath] = buf.Bytes()
	}
	return result, nil
}
```

- [ ] **Step 4: Run test to verify it passes, then commit**

```bash
go test ./internal/engine/...
git add internal/engine/assemble.go internal/engine/assemble_test.go
git commit -m "Add fragment assembler with templated output paths and unknown-marker rejection"
```

---

### Task 7: Layout resolvers (feature-first / layer-first), scoped to entities only

**Files:**
- Create: `internal/engine/layout/resolver.go`
- Create: `internal/engine/layout/feature_first.go`
- Create: `internal/engine/layout/layer_first.go`
- Test: `internal/engine/layout/resolver_test.go`

**Interfaces:**
- Produces: `layout.PathResolver` interface (`Resolve(entity, layer, filename string) string`, `ModulePath(entity, layer, dotted string) string`); `layout.FeatureFirstResolver{SrcRoot string}`; `layout.LayerFirstResolver{SrcRoot string}`; `layout.For(name, srcRoot string) (PathResolver, error)`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/layout/resolver_test.go
package layout

import "testing"

func TestFeatureFirstResolver_Resolve(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	if got, want := r.Resolve("team", "domain", "team_member.py"), "src/team/domain/team_member.py"; got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestLayerFirstResolver_Resolve(t *testing.T) {
	r := LayerFirstResolver{SrcRoot: "src"}
	if got, want := r.Resolve("team", "domain", "team_member.py"), "src/domain/team/team_member.py"; got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestResolve_PreservesNestedFilenamePaths(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	got := r.Resolve("team", "infrastructure", "adapters/inbound/http/invite_team_member/route.py")
	want := "src/team/infrastructure/adapters/inbound/http/invite_team_member/route.py"
	if got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestFeatureFirstResolver_ModulePath(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	if got, want := r.ModulePath("team", "application", "list_team_members.use_case"), "src.team.application.list_team_members.use_case"; got != want {
		t.Errorf("ModulePath() = %q, want %q", got, want)
	}
}

func TestLayerFirstResolver_ModulePath(t *testing.T) {
	r := LayerFirstResolver{SrcRoot: "src"}
	if got, want := r.ModulePath("team", "application", "list_team_members.use_case"), "src.application.team.list_team_members.use_case"; got != want {
		t.Errorf("ModulePath() = %q, want %q", got, want)
	}
}

func TestFor_KnownAndUnknownLayouts(t *testing.T) {
	if _, err := For("feature-first", "src"); err != nil {
		t.Errorf("For(feature-first) error: %v", err)
	}
	if _, err := For("layer-first", "src"); err != nil {
		t.Errorf("For(layer-first) error: %v", err)
	}
	if _, err := For("bogus", "src"); err == nil {
		t.Errorf("expected error for unknown layout")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/layout/...` — FAIL, package undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/layout/resolver.go
package layout

import "fmt"

type PathResolver interface {
	Resolve(entity, layer, filename string) string
	ModulePath(entity, layer, dotted string) string
}

func For(name, srcRoot string) (PathResolver, error) {
	switch name {
	case "feature-first":
		return FeatureFirstResolver{SrcRoot: srcRoot}, nil
	case "layer-first":
		return LayerFirstResolver{SrcRoot: srcRoot}, nil
	default:
		return nil, fmt.Errorf("unknown layout %q", name)
	}
}
```

```go
// internal/engine/layout/feature_first.go
package layout

import (
	"path"
	"strings"
)

type FeatureFirstResolver struct{ SrcRoot string }

func (r FeatureFirstResolver) Resolve(entity, layer, filename string) string {
	return path.Join(r.SrcRoot, entity, layer, filename)
}

func (r FeatureFirstResolver) ModulePath(entity, layer, dotted string) string {
	return strings.Join([]string{r.SrcRoot, entity, layer, dotted}, ".")
}
```

```go
// internal/engine/layout/layer_first.go
package layout

import (
	"path"
	"strings"
)

type LayerFirstResolver struct{ SrcRoot string }

func (r LayerFirstResolver) Resolve(entity, layer, filename string) string {
	return path.Join(r.SrcRoot, layer, entity, filename)
}

func (r LayerFirstResolver) ModulePath(entity, layer, dotted string) string {
	return strings.Join([]string{r.SrcRoot, layer, entity, dotted}, ".")
}
```

- [ ] **Step 4: Run test to verify it passes, then commit**

```bash
go test ./internal/engine/layout/...
git add internal/engine/layout/
git commit -m "Add layout resolvers with ModulePath for cross-layer import rendering"
```

---

### Task 8: Entity renderer — `modpath` func, templated layer-relative paths, fragment collection

**Files:**
- Create: `internal/engine/entity.go`
- Create: `internal/engine/testdata/entities/demo_entity/domain/thing.py.tmpl`
- Create: `internal/engine/testdata/entities/demo_entity/application/uses_domain.py.tmpl`
- Create: `internal/engine/testdata/framework/demo/entity-inbound/demo_entity/infrastructure/route.py.tmpl`
- Create: `internal/engine/testdata/framework/demo/entity-inbound/demo_entity/fragment.di-provide.py.tmpl`
- Create: `internal/engine/testdata/entities/_use_case_demo/application/{{.UseCaseName}}/dto.py.tmpl` (models the path-templating fix this task adds)
- Test: `internal/engine/entity_test.go`

**Interfaces:**
- Produces: `engine.RenderEntityNamed(templatesFS fs.FS, templateDirName, targetEntityName, useCaseName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error)`; `RenderFrameworkEntityNamed` with the same added `useCaseName` parameter; thin wrappers `RenderEntity`/`RenderFrameworkEntity` passing `useCaseName=""`; `toPascalCase(name string) string`.

Fix vs Rev 2: `renderEntityTree` now runs the same `renderPath` (Task 5)
over the **layer-relative** portion of each file's path (using
`entityTemplateData`, which gains `UseCaseName`/`UseCaseClassName`) before
resolving it through the layout resolver — this is what makes Task 27's
`--use-case` vertical slice possible: a template at
`application/{{.UseCaseName}}/dto.py.tmpl` produces
`application/create_invoice/dto.py` when `UseCaseName: "create_invoice"`,
with no new engine primitive beyond what `renderPath` already does for
axis file paths (fixing the previous revision's asymmetry, where axis
paths were templated but entity paths were not).

Renamed the demo entity fixture from `demo-entity` to `demo_entity`
(hyphens are invalid in a Python module path, and `ValidateIdentifier`,
Task 13, would reject a real entity name shaped like this anyway — the
previous revision's fixture baked in a name its own validator would
never allow).

- [ ] **Step 1: Create the test fixtures**

```bash
mkdir -p internal/engine/testdata/entities/demo_entity/{domain,application}
mkdir -p internal/engine/testdata/framework/demo/entity-inbound/demo_entity/infrastructure
mkdir -p "internal/engine/testdata/entities/_use_case_demo/application/{{.UseCaseName}}"
```

```python
# internal/engine/testdata/entities/demo_entity/domain/thing.py.tmpl
class Thing:
    """Demo entity for {{.ProjectName}}."""
```

```python
# internal/engine/testdata/entities/demo_entity/application/uses_domain.py.tmpl
from {{modpath .EntityName "domain" "thing"}} import Thing
```

```python
# internal/engine/testdata/framework/demo/entity-inbound/demo_entity/infrastructure/route.py.tmpl
# {{.Framework}} route for {{.EntityName}}
from {{modpath .EntityName "application" "uses_domain"}} import Thing
```

```python
# internal/engine/testdata/framework/demo/entity-inbound/demo_entity/fragment.di-provide.py.tmpl
  {{.EntityClassName}}Provider(),
```

```python
# internal/engine/testdata/entities/_use_case_demo/application/{{.UseCaseName}}/dto.py.tmpl
class {{.UseCaseClassName}}InputDTO:
    pass
```

- [ ] **Step 2: Write the failing test**

```go
// internal/engine/entity_test.go
package engine

import (
	"os"
	"strings"
	"testing"

	"projectgen/internal/engine/layout"
)

func TestRenderEntity_FeatureFirst_FileLayout(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, _, err := RenderEntity(fsys, "demo_entity", BuildContext{ProjectName: "acme"}, resolver)
	if err != nil {
		t.Fatalf("RenderEntity error: %v", err)
	}
	paths := map[string]string{}
	for _, f := range files {
		paths[f.RelPath] = string(f.Content)
	}
	if _, ok := paths["src/demo_entity/domain/thing.py"]; !ok {
		t.Errorf("missing domain file: %+v", paths)
	}
	appContent, ok := paths["src/demo_entity/application/uses_domain.py"]
	if !ok || !strings.Contains(appContent, "from src.demo_entity.domain.thing import Thing") {
		t.Errorf("modpath not rendered correctly: %q (ok=%v)", appContent, ok)
	}
}

func TestRenderFrameworkEntity_ResolvesNestedPathAndCollectsFragment(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, frags, err := RenderFrameworkEntity(fsys, "demo", "demo_entity", BuildContext{Framework: "demo"}, resolver)
	if err != nil {
		t.Fatalf("RenderFrameworkEntity error: %v", err)
	}
	if len(files) != 1 || files[0].RelPath != "src/demo_entity/infrastructure/route.py" {
		t.Fatalf("Files = %+v", files)
	}
	if len(frags) != 1 || frags[0].Name != "di-provide" || !strings.Contains(string(frags[0].Content), "DemoEntityProvider") {
		t.Fatalf("Fragments = %+v", frags)
	}
}

func TestRenderEntity_UseCaseName_TemplatesLeafDirectory(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, _, err := RenderEntityNamed(fsys, "_use_case_demo", "billing", "create_invoice", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderEntityNamed error: %v", err)
	}
	if len(files) != 1 {
		t.Fatalf("Files = %+v", files)
	}
	want := "src/billing/application/create_invoice/dto.py"
	if files[0].RelPath != want {
		t.Errorf("RelPath = %q, want %q", files[0].RelPath, want)
	}
	if !strings.Contains(string(files[0].Content), "class CreateInvoiceInputDTO") {
		t.Errorf("UseCaseClassName not rendered: %q", files[0].Content)
	}
}

func TestToPascalCase(t *testing.T) {
	cases := map[string]string{"team": "Team", "billing_plan": "BillingPlan", "create_invoice": "CreateInvoice"}
	for in, want := range cases {
		if got := toPascalCase(in); got != want {
			t.Errorf("toPascalCase(%q) = %q, want %q", in, got, want)
		}
	}
}
```

- [ ] **Step 3: Run test to verify it fails**

Run: `go test ./internal/engine/... -run 'TestRenderEntity|TestRenderFrameworkEntity|TestToPascalCase'`
Expected: FAIL — types undefined.

- [ ] **Step 4: Write minimal implementation**

```go
// internal/engine/entity.go
package engine

import (
	"bytes"
	"fmt"
	"io/fs"
	"path"
	"strings"
	"text/template"

	"projectgen/internal/engine/layout"
)

type entityTemplateData struct {
	BuildContext
	EntityName       string
	EntityClassName  string
	UseCaseName      string
	UseCaseClassName string
}

func toPascalCase(name string) string {
	parts := strings.FieldsFunc(name, func(r rune) bool { return r == '_' || r == '-' })
	var b strings.Builder
	for _, p := range parts {
		if p == "" {
			continue
		}
		b.WriteString(strings.ToUpper(p[:1]) + p[1:])
	}
	return b.String()
}

func modpathFunc(resolver layout.PathResolver) func(entity, layer, dotted string) string {
	return func(entity, layer, dotted string) string {
		return resolver.ModulePath(entity, layer, dotted)
	}
}

func renderEntityTree(templatesFS fs.FS, root, entityName, useCaseName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return nil, nil, fmt.Errorf("entity template root %s not found: %w", root, err)
	}

	data := entityTemplateData{
		BuildContext: bc, EntityName: entityName, EntityClassName: toPascalCase(entityName),
		UseCaseName: useCaseName, UseCaseClassName: toPascalCase(useCaseName),
	}
	funcs := template.FuncMap{"modpath": modpathFunc(resolver)}

	var files []RenderedFile
	var fragments []RenderedFragment

	err := fs.WalkDir(templatesFS, root, func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		if d.Name() == ".gitkeep" {
			return nil
		}
		rel := strings.TrimPrefix(strings.TrimPrefix(p, root), "/")

		raw, err := fs.ReadFile(templatesFS, p)
		if err != nil {
			return fmt.Errorf("reading %s: %w", p, err)
		}
		tmpl, err := template.New(p).Funcs(funcs).Parse(string(raw))
		if err != nil {
			return fmt.Errorf("parsing template %s: %w", p, err)
		}
		var buf bytes.Buffer
		if err := tmpl.Execute(&buf, data); err != nil {
			return fmt.Errorf("executing template %s: %w", p, err)
		}

		renderedRel, err := renderPath(rel, data)
		if err != nil {
			return err
		}
		base := path.Base(renderedRel)
		if strings.HasPrefix(base, "fragment.") {
			name := strings.SplitN(strings.TrimPrefix(base, "fragment."), ".", 2)[0]
			fragments = append(fragments, RenderedFragment{Name: name, Content: buf.Bytes()})
			return nil
		}

		parts := strings.SplitN(renderedRel, "/", 2)
		if len(parts) != 2 {
			return fmt.Errorf("entity template %s must be nested under a layer directory", p)
		}
		layer, filename := parts[0], parts[1]
		files = append(files, RenderedFile{RelPath: resolver.Resolve(entityName, layer, filename), Content: buf.Bytes()})
		return nil
	})
	if err != nil {
		return nil, nil, err
	}
	return files, fragments, nil
}

func RenderEntityNamed(templatesFS fs.FS, templateDirName, targetEntityName, useCaseName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return renderEntityTree(templatesFS, path.Join("entities", templateDirName), targetEntityName, useCaseName, bc, resolver)
}

func RenderFrameworkEntityNamed(templatesFS fs.FS, framework, templateDirName, targetEntityName, useCaseName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return renderEntityTree(templatesFS, path.Join("framework", framework, "entity-inbound", templateDirName), targetEntityName, useCaseName, bc, resolver)
}

func RenderEntity(templatesFS fs.FS, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return RenderEntityNamed(templatesFS, entityName, entityName, "", bc, resolver)
}

func RenderFrameworkEntity(templatesFS fs.FS, framework, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return RenderFrameworkEntityNamed(templatesFS, framework, entityName, entityName, "", bc, resolver)
}
```

Note: `renderPath`'s `.tmpl`-stripping and Go-template execution both run
harmlessly on a path with no `{{`, so ordinary entity files (the large
majority) are unaffected — this mirrors Task 6's identical reasoning for
composition-root path keys.

- [ ] **Step 5: Run test to verify it passes, then commit**

```bash
go test ./internal/engine/...
git add internal/engine/entity.go internal/engine/entity_test.go internal/engine/testdata/entities internal/engine/testdata/framework/demo/entity-inbound
git commit -m "Add entity renderer with modpath func map and templated layer-relative paths"
```

---

### Task 9: Protocol-aware axis contribution collection + lazy composition-template registry

**Files:**
- Create: `internal/engine/composition.go`
- Test: `internal/engine/composition_test.go`

**Interfaces:**
- Produces: `engine.SharedTemplateFiles map[string]string` (universal files); `engine.CompositionTemplateFiles map[string]map[string]string` (`framework -> filename -> template`), now populated **lazily** via `RegisterCompositionTemplate(framework, filename, embeddedPath string)` instead of a panicking package-level loader — a missing embedded path is reported as an error the first time it's needed, not a package-init panic (fixes the second review's Django-registry-panic finding); `engine.CollectAxisContribution(templatesFS fs.FS, axis, value string, bc BuildContext, protocols []string) (AxisOutput, []RenderedFragment, error)` — renders ordinary axis content via `RenderAxis`, then for each protocol the active framework declares, additionally renders `<axis>/<value>/contrib/<protocol>/` (fragments) and `<axis>/<value>/protocol/<protocol>/` (ordinary output files, prefix stripped) if either exists.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/composition_test.go
package engine

import (
	"os"
	"path/filepath"
	"testing"
)

func TestCollectAxisContribution_GathersContribFragmentsForDeclaredProtocols(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "db", "demo-db", "marker.py.tmpl"), "# db file")
	mustWriteFile(t, filepath.Join(dir, "db", "demo-db", "contrib", "dishka", "fragment.di-import.py.tmpl"), "from src.shared.db.provider import DbProvider")
	mustWriteFile(t, filepath.Join(dir, "db", "demo-db", "contrib", "other-protocol", "fragment.di-import.py.tmpl"), "should not be collected")

	out, frags, err := CollectAxisContribution(os.DirFS(dir), "db", "demo-db", BuildContext{}, []string{"dishka"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	if len(out.Files) != 1 {
		t.Fatalf("Files = %+v", out.Files)
	}
	if len(frags) != 1 || string(frags[0].Content) != "from src.shared.db.provider import DbProvider" {
		t.Fatalf("Fragments = %+v", frags)
	}
}

func TestCollectAxisContribution_GathersProtocolSpecificFiles(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "tenancy", "on", "marker.py.tmpl"), "# ordinary")
	mustWriteFile(t, filepath.Join(dir, "tenancy", "on", "protocol", "fastapi-router", "src", "tenancy", "router.py.tmpl"), "# fastapi-only router")

	out, _, err := CollectAxisContribution(os.DirFS(dir), "tenancy", "on", BuildContext{}, []string{"fastapi-router"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	found := false
	for _, f := range out.Files {
		if f.RelPath == "src/tenancy/router.py" {
			found = true
		}
	}
	if !found {
		t.Fatalf("expected protocol-specific file at src/tenancy/router.py, got %+v", out.Files)
	}
}

func TestCollectAxisContribution_ProtocolTreeFragmentsAreCollected(t *testing.T) {
	// A protocol/<protocol>/ tree may itself contain fragment.*.tmpl files
	// (e.g. tenancy's own Provider di-import/di-provide, which live beside
	// its FastAPI router rather than under contrib/dishka/) — these must
	// reach compositionFragments the same way contrib/'s do, not be
	// silently dropped.
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "tenancy", "on", "protocol", "fastapi-router", "fragment.di-provide.py.tmpl"), "        TenancyProvider(),")

	_, frags, err := CollectAxisContribution(os.DirFS(dir), "tenancy", "on", BuildContext{}, []string{"fastapi-router"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	if len(frags) != 1 || frags[0].Name != "di-provide" {
		t.Fatalf("Fragments = %+v", frags)
	}
}

func TestCollectAxisContribution_NoMatchingProtocolDirs_NoErrorNoFragments(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "secrets", "none", ".gitkeep"), "")

	_, frags, err := CollectAxisContribution(os.DirFS(dir), "secrets", "none", BuildContext{}, []string{"dishka"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	if len(frags) != 0 {
		t.Fatalf("expected no fragments, got %+v", frags)
	}
}

func mustWriteFile(t *testing.T, path, content string) {
	t.Helper()
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestCollectAxisContribution`
Expected: FAIL — undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/composition.go
package engine

import (
	"fmt"
	"io/fs"
	"path"
)

// SharedTemplateFiles holds universal shared-file templates (pyproject.toml,
// docker-compose.yml, .env.example, README.md) with {{INSERT:name}}
// markers. Populated by Task 17.
var SharedTemplateFiles = map[string]string{}

// CompositionTemplateFiles holds, per framework, that framework's
// composition-root file templates with {{INSERT:name}} markers.
// Populated lazily via RegisterCompositionTemplate — never a package-level
// panic on a missing embedded path.
var CompositionTemplateFiles = map[string]map[string]string{}

// RegisterCompositionTemplate reads embeddedPath from templatesFS and
// stores it under CompositionTemplateFiles[framework][filename]. Returns
// an error (never panics) if embeddedPath does not exist — call this from
// an explicit, testable init function per framework (Task 18+), not from
// a bare package-level var initializer.
func RegisterCompositionTemplate(templatesFS fs.FS, framework, filename, embeddedPath string) error {
	data, err := fs.ReadFile(templatesFS, embeddedPath)
	if err != nil {
		return fmt.Errorf("composition template %s for framework %q not found at %s: %w", filename, framework, embeddedPath, err)
	}
	if CompositionTemplateFiles[framework] == nil {
		CompositionTemplateFiles[framework] = map[string]string{}
	}
	CompositionTemplateFiles[framework][filename] = string(data)
	return nil
}

// CollectAxisContribution renders axis/value's ordinary content via
// RenderAxis, then additionally collects, for each declared protocol:
// contrib/<protocol>/ as fragments, and protocol/<protocol>/ as ordinary
// output files (with that prefix stripped). Both are optional per
// protocol — a missing directory is not an error.
func CollectAxisContribution(templatesFS fs.FS, axis, value string, bc BuildContext, protocols []string) (AxisOutput, []RenderedFragment, error) {
	out, err := RenderAxis(templatesFS, axis, value, bc)
	if err != nil {
		return AxisOutput{}, nil, err
	}

	var compositionFragments []RenderedFragment
	for _, protocol := range protocols {
		contribRoot := path.Join(axis, value, "contrib", protocol)
		if _, statErr := fs.Stat(templatesFS, contribRoot); statErr == nil {
			contribOut, err := renderTree(templatesFS, contribRoot, bc, nil, nil)
			if err != nil {
				return AxisOutput{}, nil, fmt.Errorf("rendering %s: %w", contribRoot, err)
			}
			// Everything under contrib/<protocol>/ is a fragment by
			// convention (filenames still use the fragment.<marker>
			// prefix for readability, but this loop does not require it).
			compositionFragments = append(compositionFragments, contribOut.Fragments...)
			for _, f := range contribOut.Files {
				compositionFragments = append(compositionFragments, RenderedFragment{Name: fragmentNameFromFile(f.RelPath), Content: f.Content})
			}
		}

		protocolRoot := path.Join(axis, value, "protocol", protocol)
		if _, statErr := fs.Stat(templatesFS, protocolRoot); statErr == nil {
			protocolOut, err := renderTree(templatesFS, protocolRoot, bc, nil, nil)
			if err != nil {
				return AxisOutput{}, nil, fmt.Errorf("rendering %s: %w", protocolRoot, err)
			}
			out.Files = append(out.Files, protocolOut.Files...)
			// A protocol-scoped tree may itself contain fragment.*.tmpl files
			// (e.g. tenancy's TenancyProvider's own di-import/di-provide,
			// which live alongside the router under protocol/fastapi-router/
			// rather than under contrib/dishka/, since Provider is only
			// meaningful where that protocol's routing exists — see Task 21).
			// renderTree already classifies these the same way it classifies
			// everything else (fragment. prefix), so this is not a special
			// case, just routing its output to the same place contrib/'s is.
			compositionFragments = append(compositionFragments, protocolOut.Fragments...)
		}
	}
	return out, compositionFragments, nil
}

func fragmentNameFromFile(relPath string) string {
	base := path.Base(relPath)
	return base // contrib/ files are expected to be named fragment.<marker>.<ext>; renderTree already stripped the "fragment." prefix and extension for files matching that convention, so this is only reached for a misnamed contrib file — surfaced as a marker name equal to the raw filename, which will fail Assemble's unknown-marker check loudly rather than silently.
}
```

- [ ] **Step 4: Run test to verify it passes, then commit**

```bash
go test ./internal/engine/...
git add internal/engine/composition.go internal/engine/composition_test.go
git commit -m "Add protocol-aware axis contribution collection and a lazy composition-template registry"
```

---

### Task 10: Atomic generation pipeline — protocol-driven, with derived `__init__.py` files

**Files:**
- Create: `internal/engine/pipeline.go`
- Create: `internal/engine/testdata/core/default/marker.py.tmpl` (a minimal but real `core/default` fixture so Task 10's own tests exercise `ActiveAxes()` fully — Rev 2's Task 10 test suite could not pass because no fixture existed for the axes `ActiveAxes()` unconditionally includes)
- Create: `internal/engine/testdata/db/none/.gitkeep`, `internal/engine/testdata/auth/none/.gitkeep`, `internal/engine/testdata/secrets/none/.gitkeep`, `internal/engine/testdata/tenancy/off/.gitkeep`, `internal/engine/testdata/temporal/off/.gitkeep`
- Test: `internal/engine/pipeline_test.go`

**Interfaces:**
- Produces: `engine.Generate(templatesFS fs.FS, bc BuildContext, targetDir string) error`.

Fixes vs Rev 2: (a) uses `CollectAxisContribution` with the active
framework's protocols (looked up via `compat.ProtocolsFor`, tolerating an
unknown/test framework by treating it as "no protocols" rather than
erroring, so the engine's own unit tests can use a fixture framework not
registered in `compat`); (b) derives every `__init__.py` under `src/`
from the actual rendered `.py` files instead of relying on a static list
(spec §14.4); (c) validates `framework/db/layout` via `compat.Validate`
only when the framework is a real, registered one; (d) temp dir is a
sibling of `targetDir` (EXDEV-safe).

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/pipeline_test.go
package engine

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"projectgen/internal/manifest"
)

func TestGenerate_WritesFilesCompositionRootManifestAndDerivedInitFiles(t *testing.T) {
	fsys := os.DirFS("testdata")
	target := filepath.Join(t.TempDir(), "out")

	savedShared, savedComp := SharedTemplateFiles, CompositionTemplateFiles
	SharedTemplateFiles = map[string]string{
		"pyproject.toml": "[project]\nname = \"{{.ProjectName}}\"\ndependencies = [\n{{INSERT:deps}}\n]\n",
	}
	CompositionTemplateFiles = map[string]map[string]string{
		"demo": {"providers.py": "providers = [\n{{INSERT:di-provide}}\n]\n"},
	}
	defer func() { SharedTemplateFiles, CompositionTemplateFiles = savedShared, savedComp }()

	bc := BuildContext{
		ProjectName: "acme", Framework: "demo", DB: "none", AuthAdapter: "none",
		SecretsAdapter: "none", Layout: "feature-first", Entities: []string{"demo_entity"},
	}
	if err := Generate(fsys, bc, target); err != nil {
		t.Fatalf("Generate error: %v", err)
	}

	mainPy, err := os.ReadFile(filepath.Join(target, "main.py"))
	if err != nil || !strings.Contains(string(mainPy), "hello from demo") {
		t.Fatalf("main.py: %v %q", err, mainPy)
	}
	if _, err := os.Stat(filepath.Join(target, "src", "demo_entity", "domain", "thing.py")); err != nil {
		t.Errorf("entity file missing: %v", err)
	}
	// __init__.py must be DERIVED, not enumerated: src/, src/demo_entity/,
	// src/demo_entity/domain/, src/demo_entity/application/ all get one.
	for _, dir := range []string{"src", "src/demo_entity", "src/demo_entity/domain", "src/demo_entity/application"} {
		if _, err := os.Stat(filepath.Join(target, dir, "__init__.py")); err != nil {
			t.Errorf("expected derived __init__.py in %s: %v", dir, err)
		}
	}

	pyproject, _ := os.ReadFile(filepath.Join(target, "pyproject.toml"))
	if !strings.Contains(string(pyproject), `name = "acme"`) {
		t.Errorf("pyproject.toml not templated: %s", pyproject)
	}
	providers, err := os.ReadFile(filepath.Join(target, "providers.py"))
	if err != nil || !strings.Contains(string(providers), "DemoEntityProvider") {
		t.Fatalf("composition-root providers.py: %v %q", err, providers)
	}

	m, err := manifest.Load(filepath.Join(target, ".generator", "manifest.yaml"))
	if err != nil {
		t.Fatalf("manifest: %v", err)
	}
	if m.ProjectName != "acme" || m.Framework != "demo" {
		t.Errorf("manifest = %+v", m)
	}
	if _, ok := m.CompositionHashes["providers.py"]; !ok {
		t.Errorf("expected a recorded hash for providers.py, got %+v", m.CompositionHashes)
	}
}

func TestGenerate_TargetAlreadyExists_Errors(t *testing.T) {
	fsys := os.DirFS("testdata")
	target := t.TempDir()
	bc := BuildContext{Framework: "demo", DB: "none", AuthAdapter: "none", SecretsAdapter: "none", Layout: "feature-first"}
	if err := Generate(fsys, bc, target); err == nil {
		t.Fatalf("expected error when target directory already exists")
	}
}

func TestDeriveInitFiles_SkipsExistingSkipsNonSrc_CreatesNewOnes(t *testing.T) {
	existing := map[string][]byte{"src/billing/__init__.py": nil}
	files := []RenderedFile{
		{RelPath: "src/billing/domain/policies.py", Content: []byte("# x")},
		{RelPath: "pyproject.toml", Content: []byte("# not under src")},
	}
	got := DeriveInitFiles(existing, files)
	paths := map[string]bool{}
	for _, f := range got {
		paths[f.RelPath] = true
	}
	if paths["src/billing/__init__.py"] {
		t.Errorf("expected src/billing/__init__.py to be skipped, already exists")
	}
	if !paths["src/billing/domain/__init__.py"] || !paths["src/__init__.py"] {
		t.Errorf("expected src/__init__.py and src/billing/domain/__init__.py to be derived, got %+v", got)
	}
	for _, f := range got {
		if strings.HasPrefix(f.RelPath, "pyproject") {
			t.Errorf("derived an __init__.py outside src/: %s", f.RelPath)
		}
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestGenerate`
Expected: FAIL — `Generate` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/pipeline.go
package engine

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"strings"

	"projectgen/internal/compat"
	"projectgen/internal/engine/layout"
	"projectgen/internal/manifest"
)

func Generate(templatesFS fs.FS, bc BuildContext, targetDir string) error {
	if _, err := os.Stat(targetDir); err == nil {
		return fmt.Errorf("target directory %s already exists", targetDir)
	}

	var protocols []string
	if _, isRealFramework := compat.Frameworks[bc.Framework]; isRealFramework {
		if err := compat.Validate(bc.Framework, bc.DB, bc.Layout); err != nil {
			return err
		}
		protocols, _ = compat.ProtocolsFor(bc.Framework)
	}
	if err := compat.ValidateTenancyConsistency(bc.Tenancy, bc.DB, bc.AuthAdapter, bc.SecretsAdapter); err != nil {
		return err
	}
	if err := compat.ValidateTenancyFrameworkSupport(bc.Tenancy, bc.Framework); err != nil {
		return err
	}

	resolver, err := layout.For(bc.Layout, "src")
	if err != nil {
		return err
	}

	var allFiles []RenderedFile
	seen := map[string][]byte{}
	sharedFragments := map[string][]RenderedFragment{}
	compositionFragments := map[string][]RenderedFragment{}

	addFile := func(f RenderedFile) error {
		if prev, ok := seen[f.RelPath]; ok && !bytes.Equal(prev, f.Content) {
			return fmt.Errorf("file collision at %s between axes/entities", f.RelPath)
		}
		seen[f.RelPath] = f.Content
		allFiles = append(allFiles, f)
		return nil
	}

	for _, sel := range bc.ActiveAxes() {
		out, compFrags, err := CollectAxisContribution(templatesFS, sel.Axis, sel.Value, bc, protocols)
		if err != nil {
			return fmt.Errorf("render axis %s/%s: %w", sel.Axis, sel.Value, err)
		}
		for _, f := range out.Files {
			if err := addFile(f); err != nil {
				return err
			}
		}
		for _, frag := range out.Fragments {
			sharedFragments[frag.Name] = append(sharedFragments[frag.Name], frag)
		}
		for _, frag := range compFrags {
			compositionFragments[frag.Name] = append(compositionFragments[frag.Name], frag)
		}
	}

	for _, entityName := range bc.Entities {
		entFiles, entFrags, err := RenderEntity(templatesFS, entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("render entity %s: %w", entityName, err)
		}
		for _, f := range entFiles {
			if err := addFile(f); err != nil {
				return err
			}
		}
		for _, frag := range entFrags {
			compositionFragments[frag.Name] = append(compositionFragments[frag.Name], frag)
		}

		fwEntFiles, fwEntFrags, err := RenderFrameworkEntity(templatesFS, bc.Framework, entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("render framework entity %s/%s: %w", bc.Framework, entityName, err)
		}
		for _, f := range fwEntFiles {
			if err := addFile(f); err != nil {
				return err
			}
		}
		for _, frag := range fwEntFrags {
			compositionFragments[frag.Name] = append(compositionFragments[frag.Name], frag)
		}
	}

	assembledShared, err := Assemble(sharedFragments, SharedTemplateFiles, bc)
	if err != nil {
		return fmt.Errorf("assembling shared files: %w", err)
	}
	for p, content := range assembledShared {
		if err := addFile(RenderedFile{RelPath: p, Content: content}); err != nil {
			return err
		}
	}

	compositionHashes := map[string]string{}
	if compRoot, ok := CompositionTemplateFiles[bc.Framework]; ok {
		assembledComp, err := Assemble(compositionFragments, compRoot, bc)
		if err != nil {
			return fmt.Errorf("assembling composition-root files for %s: %w", bc.Framework, err)
		}
		for p, content := range assembledComp {
			if err := addFile(RenderedFile{RelPath: p, Content: content}); err != nil {
				return err
			}
			sum := sha256.Sum256(content)
			compositionHashes[p] = hex.EncodeToString(sum[:])
		}
	}

	// Derive __init__.py files from the actual rendered .py file set,
	// bounded to the "src" tree (spec §14.4) — never a static list.
	// Factored into DeriveInitFiles (below) so wizard.AddEntity (Task 27)
	// can reuse the exact same derivation against files newly scaffolded
	// into an already-generated project — round-6 critic Major #6 found
	// an earlier draft of AddEntity skipped this step entirely, so a
	// freshly added entity's directories never got an __init__.py while
	// every directory Generate created did.
	for _, f := range DeriveInitFiles(seen, allFiles) {
		if err := addFile(f); err != nil {
			return err
		}
	}

	parent := filepath.Dir(targetDir)
	if err := os.MkdirAll(parent, 0o755); err != nil {
		return fmt.Errorf("creating parent of target dir: %w", err)
	}
	tmpDir, err := os.MkdirTemp(parent, ".projectgen-*")
	if err != nil {
		return fmt.Errorf("creating temp dir: %w", err)
	}
	defer os.RemoveAll(tmpDir)

	for _, f := range allFiles {
		full := filepath.Join(tmpDir, f.RelPath)
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			return fmt.Errorf("creating dir for %s: %w", f.RelPath, err)
		}
		if err := os.WriteFile(full, f.Content, 0o644); err != nil {
			return fmt.Errorf("writing %s: %w", f.RelPath, err)
		}
	}
	if err := os.Chmod(tmpDir, 0o755); err != nil {
		return fmt.Errorf("fixing temp dir permissions: %w", err)
	}

	m := &manifest.Manifest{
		GeneratorVersion: "0.1.0", ProjectName: bc.ProjectName, Framework: bc.Framework,
		DB: bc.DB, Tenancy: bc.Tenancy, Layout: bc.Layout, AuthAdapter: bc.AuthAdapter,
		SecretsAdapter: bc.SecretsAdapter, Temporal: bc.Temporal, Entities: bc.Entities,
		CompositionHashes: compositionHashes,
	}
	if err := m.Save(filepath.Join(tmpDir, ".generator", "manifest.yaml")); err != nil {
		return fmt.Errorf("writing manifest: %w", err)
	}

	if err := os.Rename(tmpDir, targetDir); err != nil {
		return fmt.Errorf("moving generated project into place: %w", err)
	}
	return nil
}

// DeriveInitFiles computes the __init__.py files needed for the "src"
// tree containing files, skipping any directory whose __init__.py path
// is already a key in existingFiles (only key presence is checked — the
// value is ignored, so callers with no need for content, like AddEntity,
// can populate it with nil). Exported so wizard.AddEntity (Task 27) can
// derive __init__.py the same way Generate does, against files newly
// scaffolded into an already-generated project rather than a fresh one.
func DeriveInitFiles(existingFiles map[string][]byte, files []RenderedFile) []RenderedFile {
	needsInit := map[string]bool{}
	for _, f := range files {
		if !strings.HasSuffix(f.RelPath, ".py") {
			continue
		}
		dir := filepath.Dir(f.RelPath)
		for dir == "src" || strings.HasPrefix(dir, "src/") {
			needsInit[dir] = true
			if dir == "src" {
				break
			}
			dir = filepath.Dir(dir)
		}
	}
	var out []RenderedFile
	for dir := range needsInit {
		initPath := filepath.Join(dir, "__init__.py")
		if _, exists := existingFiles[initPath]; !exists {
			out = append(out, RenderedFile{RelPath: initPath, Content: []byte{}})
		}
	}
	return out
}
```

- [ ] **Step 4: Add the `core/default` and `*/none`, `*/off` testdata fixtures listed in Files, then run tests and commit**

```bash
mkdir -p internal/engine/testdata/core/default
echo '# core marker' > internal/engine/testdata/core/default/marker.py.tmpl
for p in db/none auth/none secrets/none tenancy/off temporal/off; do
  mkdir -p "internal/engine/testdata/$p"
  touch "internal/engine/testdata/$p/.gitkeep"
done
```

```bash
go test ./internal/engine/...
git add internal/engine/pipeline.go internal/engine/pipeline_test.go internal/engine/testdata/core internal/engine/testdata/db/none internal/engine/testdata/auth/none internal/engine/testdata/secrets/none internal/engine/testdata/tenancy/off internal/engine/testdata/temporal/off
git commit -m "Add protocol-driven generation pipeline with derived __init__.py files and composition-root hashing"
```

---

## Phase 2: Input Modes

> Unchanged in shape from the previous revision — neither review round
> found defects here beyond Task 15's dispatch/off-by-one fix, which is
> already reflected below.

### Task 11: Embedded templates FS

**Files:**
- Create: `templates/embed.go`
- Create: `templates/core/default/.gitkeep`

- [ ] **Step 1: Create the package**

```bash
mkdir -p templates/core/default
touch templates/core/default/.gitkeep
```

```go
// templates/embed.go
package templates

import "embed"

//go:embed all:.
var FS embed.FS
```

- [ ] **Step 2: Verify it compiles, then commit**

```bash
go build ./templates/...
git add templates/embed.go templates/core/default/.gitkeep
git commit -m "Add embedded templates FS rooted at the templates directory"
```

---

### Task 12: Config-file input mode

**Files:**
- Create: `internal/wizard/config.go`
- Test: `internal/wizard/config_test.go`

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/config_test.go
package wizard

import (
	"os"
	"path/filepath"
	"testing"
)

func TestLoadConfig_ValidFile(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
project_name: acme
framework: fastapi
db: sqlalchemy-postgres
tenancy: true
layout: feature-first
auth_adapter: authentik
secrets_adapter: openbao
temporal: false
entities: [team]
`), 0o644)

	bc, err := LoadConfig(path)
	if err != nil {
		t.Fatalf("LoadConfig error: %v", err)
	}
	if bc.ProjectName != "acme" || bc.Framework != "fastapi" || !bc.Tenancy || len(bc.Entities) != 1 {
		t.Errorf("unexpected BuildContext: %+v", bc)
	}
}

func TestLoadConfig_InvalidCombination_Errors(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
project_name: acme
framework: django
db: sqlalchemy-postgres
layout: feature-first
auth_adapter: authentik
secrets_adapter: none
`), 0o644)
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestLoadConfig` — FAIL.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/config.go
package wizard

import (
	"fmt"
	"os"

	"gopkg.in/yaml.v3"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

type fileConfig struct {
	ProjectName    string   `yaml:"project_name"`
	Framework      string   `yaml:"framework"`
	DB             string   `yaml:"db"`
	Tenancy        bool     `yaml:"tenancy"`
	Layout         string   `yaml:"layout"`
	AuthAdapter    string   `yaml:"auth_adapter"`
	SecretsAdapter string   `yaml:"secrets_adapter"`
	Temporal       bool     `yaml:"temporal"`
	Entities       []string `yaml:"entities"`
}

// validateAdapters rejects an empty or unrecognized auth/secrets adapter
// before it reaches axis rendering, where it would otherwise fail as a
// confusing "axis template root templates/auth not found" deep inside
// the engine instead of a clear message at the input-mode boundary.
// Shared by LoadConfig (here) and ParseFlags (Task 15) — round-6 critic
// Major #4 found an earlier draft validated `--auth` in ParseFlags only,
// leaving `--secrets bogus` and every field of `LoadConfig` unchecked.
func validateAdapters(auth, secrets string) error {
	if auth != "authentik" && auth != "self-hosted" {
		return fmt.Errorf("auth adapter must be one of: authentik, self-hosted (got %q)", auth)
	}
	if secrets != "openbao" && secrets != "none" {
		return fmt.Errorf("secrets adapter must be one of: openbao, none (got %q)", secrets)
	}
	return nil
}

func LoadConfig(path string) (engine.BuildContext, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return engine.BuildContext{}, fmt.Errorf("reading config %s: %w", path, err)
	}
	var cfg fileConfig
	if err := yaml.Unmarshal(data, &cfg); err != nil {
		return engine.BuildContext{}, fmt.Errorf("parsing config %s: %w", path, err)
	}
	if err := compat.Validate(cfg.Framework, cfg.DB, cfg.Layout); err != nil {
		return engine.BuildContext{}, err
	}
	if err := validateAdapters(cfg.AuthAdapter, cfg.SecretsAdapter); err != nil {
		return engine.BuildContext{}, err
	}
	if err := compat.ValidateTenancyConsistency(cfg.Tenancy, cfg.DB, cfg.AuthAdapter, cfg.SecretsAdapter); err != nil {
		return engine.BuildContext{}, err
	}
	if err := compat.ValidateTenancyFrameworkSupport(cfg.Tenancy, cfg.Framework); err != nil {
		return engine.BuildContext{}, err
	}
	return engine.BuildContext{
		ProjectName: cfg.ProjectName, Framework: cfg.Framework, DB: cfg.DB,
		Tenancy: cfg.Tenancy, Layout: cfg.Layout, AuthAdapter: cfg.AuthAdapter,
		SecretsAdapter: cfg.SecretsAdapter, Temporal: cfg.Temporal, Entities: cfg.Entities,
	}, nil
}
```

(No `ValidateIdentifier(cfg.ProjectName)` call here yet — that function
is defined by Task 13, which comes *after* this task, so calling it here
would repeat this same round's Major #1 compile-order mistake one task
earlier. Task 13 Step 4 below adds this call once the function exists.)

- [ ] **Step 4: Run test to verify it passes, then commit**

```bash
go test ./internal/wizard/...
git add internal/wizard/config.go internal/wizard/config_test.go
git commit -m "Add non-interactive config-file input mode with tenancy consistency check"
```

---

### Task 13: Identifier validation

**Files:**
- Create: `internal/wizard/validate.go`
- Test: `internal/wizard/validate_test.go`
- Modify: `internal/wizard/config.go`, `internal/wizard/config_test.go` (wire `ValidateIdentifier` into `LoadConfig` — Step 4)

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/validate_test.go
package wizard

import "testing"

func TestValidateIdentifier_Valid(t *testing.T) {
	for _, name := range []string{"team", "billing_plan", "audit_log_v2", "_leading_underscore"} {
		if err := ValidateIdentifier(name); err != nil {
			t.Errorf("ValidateIdentifier(%q) = %v, want nil", name, err)
		}
	}
}

func TestValidateIdentifier_Invalid(t *testing.T) {
	for _, name := range []string{"Team", "billing-plan", "2fast", "", "has space"} {
		if err := ValidateIdentifier(name); err == nil {
			t.Errorf("ValidateIdentifier(%q) = nil, want error", name)
		}
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestValidateIdentifier` — FAIL.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/validate.go
package wizard

import (
	"fmt"
	"regexp"
)

var identifierPattern = regexp.MustCompile(`^_*[a-z][a-z0-9_]*$`)

func ValidateIdentifier(name string) error {
	if !identifierPattern.MatchString(name) {
		return fmt.Errorf("%q must be a lowercase snake_case identifier (letters, digits, underscores; must start with a letter, optionally preceded by underscores)", name)
	}
	return nil
}
```

(Matches `generator/new_context.py:53-61`'s rule exactly, including
leading underscores — the previous revision's pattern was stricter than
the tool it replaces; this one is not.)

- [ ] **Step 4: Wire `ValidateIdentifier` into `LoadConfig` now that it exists, then run tests and commit**

`wizard.LoadConfig` (Task 12) validates `framework`/`db`/`layout`/
`auth_adapter`/`secrets_adapter` but not `project_name` — round-6 critic
Major #4. Add, alongside `LoadConfig`'s other checks (before
`compat.Validate`, to fail on the most basic thing first):

```go
// internal/wizard/config.go — add as LoadConfig's first validation, right after yaml.Unmarshal
	if err := ValidateIdentifier(cfg.ProjectName); err != nil {
		return engine.BuildContext{}, err
	}
```

Add a regression test in `config_test.go`:

```go
func TestLoadConfig_BlankProjectName_Errors(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
framework: fastapi
db: sqlalchemy-postgres
layout: feature-first
auth_adapter: self-hosted
secrets_adapter: none
`), 0o644)
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error for a config with no project_name")
	}
}
```

Without this, a config file with a blank or invalid `project_name`
reaches template rendering, where it is interpolated unchecked into
`POSTGRES_DB: {{.ProjectName}}`, Flask's `Blueprint('{{.EntityName}}',
…)`-style literals, and `pyproject.toml`'s `name = "{{.ProjectName}}"` —
producing a broken but syntactically-valid output instead of a clear
error at the input boundary, the same failure mode `--auth`'s validation
(Task 15) exists to prevent for that field.

```bash
go test ./internal/wizard/...
git add internal/wizard/validate.go internal/wizard/validate_test.go internal/wizard/config.go internal/wizard/config_test.go
git commit -m "Add identifier validation matching generator/new_context.py's rule; wire it into LoadConfig"
```

---

### Task 14: Interactive wizard

**Files:**
- Create: `internal/wizard/interactive.go`
- Create: `internal/wizard/survey_prompter.go`
- Test: `internal/wizard/interactive_test.go`

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/interactive_test.go
package wizard

import "testing"

type scriptedPrompter struct {
	texts, strings []string
	bools          []bool
	ti, si, bi     int
}

func (p *scriptedPrompter) AskText(prompt string) (string, error) {
	v := p.texts[p.ti]
	p.ti++
	return v, nil
}
func (p *scriptedPrompter) AskString(prompt string, options []string) (string, error) {
	v := p.strings[p.si]
	p.si++
	return v, nil
}
func (p *scriptedPrompter) AskBool(prompt string) (bool, error) {
	v := p.bools[p.bi]
	p.bi++
	return v, nil
}

func TestRunInteractive_MultitenantFastAPI(t *testing.T) {
	p := &scriptedPrompter{
		texts: []string{"acme", "./acme"},
		// tenancy=true, temporal=false, include-team=true — note auth/db/secrets
		// are NOT asked once tenancy=true locks them (spec §10/§15.1: an invalid
		// combination must be unselectable, not rejected after the fact).
		bools:   []bool{true, false, true},
		strings: []string{"fastapi", "feature-first"},
	}
	bc, target, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if bc.ProjectName != "acme" || target != "./acme" || !bc.Tenancy || bc.Framework != "fastapi" {
		t.Errorf("unexpected: bc=%+v target=%q", bc, target)
	}
	if bc.AuthAdapter != "authentik" || bc.DB != "sqlalchemy-postgres" || bc.SecretsAdapter != "openbao" {
		t.Errorf("tenancy=true should have locked auth/db/secrets, got %+v", bc)
	}
	if len(bc.Entities) != 1 || bc.Entities[0] != "team" {
		t.Errorf("Entities = %v, want [team]", bc.Entities)
	}
}

func TestRunInteractive_DjangoNeverAsksTenancy(t *testing.T) {
	// django's ValidDBs contain no sqlalchemy-* option, so it can never be
	// multitenant in this revision — the tenancy question must not even be
	// asked (spec §10), and auth/secrets are locked to self-hosted/none.
	p := &scriptedPrompter{
		texts:   []string{"acme", "./acme"},
		bools:   []bool{false}, // temporal only — no tenancy bool consumed
		strings: []string{"django", "django-orm-postgres", "feature-first"},
	}
	bc, _, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if bc.Tenancy {
		t.Errorf("django should never be tenant, got Tenancy=true")
	}
	if bc.DB != "django-orm-postgres" || bc.Layout != "feature-first" {
		t.Errorf("unexpected BuildContext: %+v", bc)
	}
	if bc.AuthAdapter != "self-hosted" || bc.SecretsAdapter != "none" {
		t.Errorf("expected locked self-hosted/none, got %+v", bc)
	}
}

func TestRunInteractive_TeamQuestionSuppressedWhenIneligible(t *testing.T) {
	// fastapi supports tenancy, but the user answers "no" — team must not
	// even be asked about (spec §10), not asked-then-rejected.
	p := &scriptedPrompter{
		texts:   []string{"acme", "./acme"},
		bools:   []bool{false, false}, // tenancy=false, temporal=false — no third bool for "include team"
		strings: []string{"fastapi", "sqlalchemy-postgres", "feature-first"},
	}
	bc, _, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if len(bc.Entities) != 0 {
		t.Errorf("Entities = %v, want none (team is tenancy-only)", bc.Entities)
	}
	if bc.AuthAdapter != "self-hosted" || bc.SecretsAdapter != "none" {
		t.Errorf("expected locked self-hosted/none, got %+v", bc)
	}
}

func TestRunInteractive_InvalidProjectName_Errors(t *testing.T) {
	p := &scriptedPrompter{texts: []string{"Not Valid", "./x"}}
	if _, _, err := RunInteractive(p); err == nil {
		t.Fatalf("expected error for invalid project name")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestRunInteractive` — FAIL.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/interactive.go
package wizard

import (
	"sort"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

type Prompter interface {
	AskText(prompt string) (string, error)
	AskString(prompt string, options []string) (string, error)
	AskBool(prompt string) (bool, error)
}

func RunInteractive(p Prompter) (engine.BuildContext, string, error) {
	projectName, err := p.AskText("Project name (lowercase snake_case)")
	if err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := ValidateIdentifier(projectName); err != nil {
		return engine.BuildContext{}, "", err
	}

	target, err := p.AskText("Target directory")
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	// Ask framework BEFORE tenancy: whether multitenancy can even be
	// offered depends on the framework's valid DBs containing a
	// sqlalchemy-* option (spec §10 — an ineligible question must never
	// be asked, not asked then rejected; asking tenancy first and
	// discovering django/robyn/mongodb-only choices can't honor it was
	// the exact bug the fourth review round found).
	frameworkOptions := make([]string, 0, len(compat.Frameworks))
	for name := range compat.Frameworks {
		frameworkOptions = append(frameworkOptions, name)
	}
	sort.Strings(frameworkOptions)
	framework, err := p.AskString("Framework", frameworkOptions)
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	validDBs, _ := compat.ValidDBsFor(framework)
	// Round-6 architect review, finding B5: tenancy is only wired for
	// fastapi in this revision (compat.ValidateTenancyFrameworkSupport,
	// Task 3) — a ValidDBs-only gate let flask/litestar/robyn (all of
	// which also list a sqlalchemy-* db) through, generating a project
	// where tenancy's domain/application/outbound content renders with no
	// route, provider, or bootstrap to reach it. Suppressing the question
	// here keeps spec §10's "ineligible question is unselectable, not
	// asked then rejected" property; ValidateTenancyFrameworkSupport below
	// is the defense-in-depth backstop, same relationship as the db/layout
	// checks already have with compat.Validate.
	frameworkSupportsTenancy := framework == "fastapi"

	var tenancy bool
	if frameworkSupportsTenancy {
		tenancy, err = p.AskBool("Is this project multitenant?")
		if err != nil {
			return engine.BuildContext{}, "", err
		}
	}

	var db, auth, secrets string
	if tenancy {
		// spec §15.1/§16: tenancy=true is a fixed combination, not three
		// independent choices — do not even ask, so an invalid combination
		// is unselectable rather than rejected after the fact.
		db, auth, secrets = "sqlalchemy-postgres", "authentik", "openbao"
	} else {
		db, err = p.AskString("Database/ORM", validDBs)
		if err != nil {
			return engine.BuildContext{}, "", err
		}
		// auth=authentik and secrets=openbao both require tenancy=true
		// (the biconditional half of ValidateTenancyConsistency) — with
		// tenancy=false neither is offered, so there is nothing left to
		// ask; a future auth/secrets adapter with no tenancy dependency
		// would reopen these as real choices.
		auth, secrets = "self-hosted", "none"
	}

	temporal, err := p.AskBool("Enable Temporal?")
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	validLayouts, _ := compat.ValidLayoutsFor(framework)
	layoutChoice, err := p.AskString("Layout style", validLayouts)
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	var entities []string
	// team requires tenancy=true, auth=authentik, framework=fastapi
	// (compat.EntityRequirements, Task 24) — suppress the question
	// entirely rather than asking then rejecting (spec §10).
	if tenancy && auth == "authentik" && framework == "fastapi" {
		includeTeam, err := p.AskBool("Include the 'team' demo bounded context?")
		if err != nil {
			return engine.BuildContext{}, "", err
		}
		if includeTeam {
			entities = append(entities, "team")
		}
	}

	bc := engine.BuildContext{
		ProjectName: projectName, Framework: framework, DB: db, Tenancy: tenancy,
		Layout: layoutChoice, AuthAdapter: auth, SecretsAdapter: secrets, Temporal: temporal,
		Entities: entities,
	}
	// Defense-in-depth: the question flow above is constructed so none of
	// these should ever fail, but assert it rather than assume it — a
	// future edit to the suppression logic above should fail a test, not
	// silently regress to asking-then-rejecting.
	if err := compat.Validate(bc.Framework, bc.DB, bc.Layout); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyConsistency(bc.Tenancy, bc.DB, bc.AuthAdapter, bc.SecretsAdapter); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyFrameworkSupport(bc.Tenancy, bc.Framework); err != nil {
		return engine.BuildContext{}, "", err
	}
	return bc, target, nil
}
```

(No `compat.ValidateEntities` call here yet — that function does not
exist until Task 24 Step 1, ten tasks later. Round-6 critic Major #1:
an earlier draft of this step called it inline anyway, which means
`go test ./internal/wizard/...` at this task's own Step 4 would fail to
compile with `undefined: compat.ValidateEntities`. Task 24 Step 1 item 3
adds this exact call to this function once `ValidateEntities` exists —
see that task, not here.)

```go
// internal/wizard/survey_prompter.go
package wizard

import "github.com/AlecAivazis/survey/v2"

type SurveyPrompter struct{}

func (SurveyPrompter) AskText(prompt string) (string, error) {
	var a string
	return a, survey.AskOne(&survey.Input{Message: prompt}, &a)
}
func (SurveyPrompter) AskString(prompt string, options []string) (string, error) {
	var a string
	return a, survey.AskOne(&survey.Select{Message: prompt, Options: options}, &a)
}
func (SurveyPrompter) AskBool(prompt string) (bool, error) {
	var a bool
	return a, survey.AskOne(&survey.Confirm{Message: prompt}, &a)
}
```

```bash
go get github.com/AlecAivazis/survey/v2
```

- [ ] **Step 4: Run test to verify it passes, then commit**

```bash
go test ./internal/wizard/...
git add internal/wizard/interactive.go internal/wizard/survey_prompter.go internal/wizard/interactive_test.go go.mod go.sum
git commit -m "Add interactive wizard"
```

---

### Task 15: CLI-flags input mode and correct `new`/`add-entity` dispatch

**Files:**
- Create: `internal/wizard/flags.go`
- Modify: `cmd/generator/main.go`
- Test: `internal/wizard/flags_test.go`
- Test: `cmd/generator/main_test.go` (extend)

**Interfaces:**
- Produces: `wizard.HasFlagInput(args []string) bool`; `wizard.ParseFlags(args []string) (engine.BuildContext, string, error)`.

`run()` passes `args[2:]` (subcommand name already consumed) to both
`runNew` and `runAddEntity`, so `add-entity`'s positional entity-name
argument is never confused with the subcommand's own name.

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/flags_test.go
package wizard

import "testing"

func TestHasFlagInput(t *testing.T) {
	if HasFlagInput(nil) {
		t.Errorf("no args should not count as flag input")
	}
	if !HasFlagInput([]string{"--framework", "fastapi"}) {
		t.Errorf("--framework should count as flag input")
	}
	if !HasFlagInput([]string{"--config", "x.yaml"}) {
		t.Errorf("--config should count as flag input")
	}
	if HasFlagInput([]string{"--target", "./out"}) {
		t.Errorf("--target alone should not count as flag input")
	}
	if !HasFlagInput([]string{"--project-name", "acme", "--db", "sqlalchemy-postgres"}) {
		t.Errorf("--project-name/--db should count as flag input, not just --config/--framework")
	}
}

func TestParseFlags_BuildsContextFromFlags(t *testing.T) {
	bc, target, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--tenancy=true", "--layout", "feature-first",
		"--auth", "authentik", "--secrets", "openbao", "--temporal=false", "--entities", "team",
	})
	if err != nil {
		t.Fatalf("ParseFlags error: %v", err)
	}
	if target != "./out" || bc.Framework != "fastapi" || !bc.Tenancy || len(bc.Entities) != 1 {
		t.Errorf("unexpected: bc=%+v target=%q", bc, target)
	}
}

func TestParseFlags_InvalidCombination_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "django",
		"--db", "sqlalchemy-postgres", "--layout", "feature-first", "--auth", "authentik", "--secrets", "none",
	})
	if err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}

func TestParseFlags_ConfigTakesPrecedence(t *testing.T) {
	_, _, err := ParseFlags([]string{"--config", "/does/not/exist.yaml"})
	if err == nil {
		t.Fatalf("expected error surfaced from LoadConfig for missing file")
	}
}

func TestParseFlags_MissingAuth_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--layout", "feature-first", "--secrets", "none",
	})
	if err == nil {
		t.Fatalf("expected error when --auth is omitted (empty string is not a valid adapter)")
	}
}

func TestParseFlags_UnrecognizedSecrets_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--layout", "feature-first", "--auth", "self-hosted", "--secrets", "bogus",
	})
	if err == nil {
		t.Fatalf("expected error for an unrecognized --secrets value")
	}
}
```

(`--auth` has no safe default the way `--secrets` does — `"none"` is
itself a valid `secrets` value, but `""` is not a valid `auth` value, so
leaving it unset must be a flag-parsing error, not something silently
passed through to `compat.ValidateTenancyConsistency` and then to axis
rendering, where an empty `AuthAdapter` would fail as a confusing
`axis template root templates/auth not found` deep inside the engine
instead of a clear message at the CLI boundary. Round-6 critic Major #4:
an earlier draft of this task validated `--auth` this way but left
`--secrets` completely unchecked — `--secrets bogus` passed
`compat.ValidateTenancyConsistency` (which only ever tests equality
against `"openbao"`) and reached the same confusing engine-level error.
Both flags are now validated together by the shared `validateAdapters`
helper defined in Task 12's `config.go`, which `LoadConfig` also uses —
one allow-list, not two independently-maintained ones.)

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run 'TestHasFlagInput|TestParseFlags'` — FAIL.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/flags.go
package wizard

import (
	"flag"
	"strings"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

// flagInputMarkers are every flag other than --target whose presence means
// "the user is driving this run non-interactively" — --target alone (the
// output directory) is not enough, since the interactive wizard also needs
// somewhere to write. An earlier draft only recognized --config/--framework,
// so `generator new --project-name acme --db sqlalchemy-postgres --target
// ./out` silently fell through to the interactive wizard and discarded
// every flag the user passed (round-6 critic Minor #15).
var flagInputMarkers = []string{
	"--config", "--framework", "--project-name", "--db", "--tenancy",
	"--layout", "--auth", "--secrets", "--temporal", "--entities",
}

func HasFlagInput(args []string) bool {
	for _, a := range args {
		for _, marker := range flagInputMarkers {
			if a == marker || strings.HasPrefix(a, marker+"=") {
				return true
			}
		}
	}
	return false
}

func ParseFlags(args []string) (engine.BuildContext, string, error) {
	fs := flag.NewFlagSet("new", flag.ContinueOnError)
	target := fs.String("target", "", "target directory")
	configPath := fs.String("config", "", "path to a YAML config file (bypasses other flags)")
	projectName := fs.String("project-name", "", "project name")
	framework := fs.String("framework", "", "framework")
	db := fs.String("db", "", "database/ORM")
	tenancy := fs.Bool("tenancy", false, "enable multitenancy")
	layoutFlag := fs.String("layout", "feature-first", "code layout style")
	auth := fs.String("auth", "", "auth adapter")
	secrets := fs.String("secrets", "none", "secrets adapter")
	temporal := fs.Bool("temporal", false, "enable Temporal")
	entitiesCSV := fs.String("entities", "", "comma-separated demo entities to include")

	if err := fs.Parse(args); err != nil {
		return engine.BuildContext{}, "", err
	}
	if *configPath != "" {
		bc, err := LoadConfig(*configPath)
		return bc, *target, err
	}

	if err := ValidateIdentifier(*projectName); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.Validate(*framework, *db, *layoutFlag); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := validateAdapters(*auth, *secrets); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyConsistency(*tenancy, *db, *auth, *secrets); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyFrameworkSupport(*tenancy, *framework); err != nil {
		return engine.BuildContext{}, "", err
	}

	var entities []string
	if *entitiesCSV != "" {
		entities = strings.Split(*entitiesCSV, ",")
	}
	return engine.BuildContext{
		ProjectName: *projectName, Framework: *framework, DB: *db, Tenancy: *tenancy,
		Layout: *layoutFlag, AuthAdapter: *auth, SecretsAdapter: *secrets, Temporal: *temporal,
		Entities: entities,
	}, *target, nil
}
```

- [ ] **Step 4: Wire `new`/`add-entity` in main.go**

```go
// cmd/generator/main.go
package main

import (
	"fmt"
	"io"
	"os"

	"projectgen/internal/engine"
	"projectgen/internal/wizard"
	"projectgen/templates"
)

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) < 2 {
		fmt.Fprintln(stderr, "usage: generator <new|add-entity> [flags]")
		return 1
	}
	switch args[1] {
	case "new":
		return runNew(args[2:], stdout, stderr)
	case "add-entity":
		return runAddEntity(args[2:], stdout, stderr)
	default:
		fmt.Fprintf(stderr, "unknown command %q\nusage: generator <new|add-entity> [flags]\n", args[1])
		return 1
	}
}

func runNew(args []string, stdout, stderr io.Writer) int {
	var bc engine.BuildContext
	var target string
	var err error
	if wizard.HasFlagInput(args) {
		bc, target, err = wizard.ParseFlags(args)
	} else {
		bc, target, err = wizard.RunInteractive(wizard.SurveyPrompter{})
	}
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if target == "" {
		fmt.Fprintln(stderr, "--target is required (or answer the target-directory prompt)")
		return 1
	}
	if err := engine.Generate(templates.FS, bc, target); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Generated project at %s\n", target)
	return 0
}

func runAddEntity(args []string, stdout, stderr io.Writer) int {
	fmt.Fprintln(stderr, "not implemented yet")
	return 1
}

func main() {
	os.Exit(run(os.Args, os.Stdout, os.Stderr))
}
```

- [ ] **Step 5: Extend `main_test.go`, run full suite, commit**

```go
// cmd/generator/main_test.go (append)
func TestRun_New_MissingTarget_Fails(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run([]string{"generator", "new", "--framework", "fastapi", "--db", "sqlalchemy-postgres", "--project-name", "acme", "--layout", "feature-first", "--auth", "self-hosted", "--secrets", "none"}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit when --target is missing")
	}
	if !bytes.Contains(errOut.Bytes(), []byte("target")) {
		t.Fatalf("expected error to mention missing target, got: %s", errOut.String())
	}
}
```

```bash
go build ./... && go test ./...
git add internal/wizard/flags.go internal/wizard/flags_test.go cmd/generator/main.go cmd/generator/main_test.go
git commit -m "Fix new/add-entity argument dispatch; add CLI-flags input mode"
```

---

## Phase 3: Reference Profile (FastAPI + SQLAlchemy/PostgreSQL)

> The exact content of `src/shared/di/providers.py`, `src/shared/web/routes/router.py`,
> `src/shared/web/exception_handling/exception_map.py`, `src/shared_kernel/exceptions.py`,
> `src/shared/exceptions.py`, `src/shared_kernel/value_object.py`, and every
> `src/team/**` cross-axis import was re-read from the live repository
> while writing this revision (not reconstructed from memory or from the
> review's paraphrase) — the concrete provider names, exception categories,
> and router structure below are transcribed from that reading. Where a
> task still says "read the file before writing the fragment," that is for
> content this revision did not need to reproduce in full (e.g. individual
> route bodies), not for the facts above.

### Task 16: Inventory pass — confirm every mandatory `src/` port target

**Files:** none created; this task's output gates Tasks 17–24.

- [ ] **Step 1: Confirm the port-target table** (re-verified against the live tree for this revision; an executor should re-run the greps below if the source has changed since):

| Source | Target | Task |
|---|---|---|
| `src/shared_kernel/exceptions.py` (`DomainError` + 4 base categories) | `core/default` | 17 |
| `src/shared/exceptions.py` (`InfrastructureError`) | `core/default` | 17 |
| `src/shared/enums.py` | `core/default` | 17 |
| new: `core`'s `AuthContext` structural type | `core/default` (new file, no `src/` source) | 17 |
| `src/shared_kernel/value_object.py` (`TenantContext`, `TenantRole`, `PlatformRole`) | `tenancy/on` (ordinary content) | 21 |
| `src/shared_kernel/policies.py` (`TenantRolePolicy`) | `tenancy/on` (ordinary content) | 21 |
| `src/tenancy/{domain,application}/**`, outbound adapters | `tenancy/on` (ordinary content) | 21 |
| `src/tenancy/infrastructure/adapters/inbound/http/**`, `src/tenancy/infrastructure/provider.py` | `tenancy/on/protocol/fastapi-router/**` (provider.py included — see Task 21) + `tenancy/on/contrib/fastapi-exceptions/` | 21 |
| `src/shared/web/**`, `src/shared/logging/**` (minus router.py/exception_map.py/providers.py) | `framework/fastapi` (ordinary content) | 18 |
| `src/shared/di/providers.py`, `src/shared/web/routes/router.py`, `src/shared/web/exception_handling/exception_map.py` | `framework/fastapi/composition/*.tmpl` | 18 |
| `src/shared/db/**` (minus `provider.py`) | `db/sqlalchemy-postgres` (ordinary) | 19 |
| `src/shared/db/provider.py` | `db/sqlalchemy-postgres/protocol/dishka/` | 19 |
| `src/shared/authentik/**` (minus `provider.py`), `src/shared/auth/**` (minus `auth/http/**`, `auth/provider.py`) | `auth/authentik` (ordinary) | 22 |
| `src/shared/authentik/provider.py`, `src/shared/auth/provider.py` | `auth/authentik/protocol/dishka/`, `auth/authentik/protocol/fastapi-router/` respectively | 22 |
| `src/shared/auth/http/**` | `auth/authentik/protocol/fastapi-router/**` + `auth/authentik/contrib/fastapi-exceptions/` | 22 |
| new: `auth/self-hosted/**` | `auth/self-hosted` (no `src/` source — new adapter) | 22 |
| `src/secrets/{domain,application}/**`, `infrastructure/adapters/outbound/openbao/**` (minus `provider.py`) | `secrets/openbao` (ordinary) | 22 |
| `src/secrets/infrastructure/adapters/outbound/openbao/provider.py` | `secrets/openbao/protocol/dishka/` | 22 |
| `src/secrets/infrastructure/adapters/inbound/http/**`, `src/secrets/infrastructure/provider.py` | `secrets/openbao/protocol/fastapi-router/**` + `secrets/openbao/contrib/fastapi-exceptions/` | 22 |
| `src/shared/temporal/{__init__,temporal_settings}.py` | `temporal/on` (ordinary) | 23 |
| `src/shared/temporal/provider.py` | `temporal/on/protocol/dishka/` | 23 |
| `src/team/{domain,application}/**` | `entities/team` | 24 |
| `src/team/infrastructure/**` (including its Authentik-specific outbound adapters) | `framework/fastapi/entity-inbound/team/**` | 24 |
| every currently-empty `__init__.py` under `src/` | **nothing** — no longer ported; the pipeline derives every `__init__.py` from the rendered file set (Task 10, spec §14.4) | — |

- [ ] **Step 2: No commit** — verification-only task.

---

### Task 17: `core` axis — exceptions, enums, `AuthContext`, and universal shared-file fragments

**Files:**
- Modify (move): `src/shared_kernel/exceptions.py` → `templates/core/default/src/shared_kernel/exceptions.py.tmpl` (verbatim — `DomainError` + `EntityNotFoundError`/`EntityAlreadyExistError`/`EntityValidationError`/`PermissionDeniedError`, exactly as read from the live file)
- Modify (move): `src/shared/exceptions.py` → `templates/core/default/src/shared/exceptions.py.tmpl` (verbatim — `InfrastructureError`)
- Modify (move): `src/shared/enums.py` → `templates/core/default/src/shared/enums.py.tmpl`
- Create: `templates/core/default/src/shared/auth_context.py.tmpl` (new — the structural `AuthContext` type, spec §14.3)
- Create: `templates/core/default/fragment.deps.toml.tmpl`, `fragment.dev-deps.toml.tmpl`, `fragment.readme-sections.md.tmpl` (no `fragment.env.tmpl` — see Step 5's note; those env vars are `framework/fastapi`-specific, contributed by Task 18 instead)
- Populate: `internal/engine.SharedTemplateFiles`

**Interfaces:**
- Produces: `SharedTemplateFiles` with `pyproject.toml`/`docker-compose.yml`/`.env.example`/`README.md` markers; `src.shared.auth_context.AuthContext`, a `typing.Protocol` any auth adapter's context object satisfies structurally (used by the generic `_scaffold` entity template, Task 24 — **not** by `team`, which has a hard dependency on `tenancy/on`'s concrete `TenantContext`, enforced explicitly in Task 24 rather than avoided).

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/basefiles_test.go
package engine

import (
	"strings"
	"testing"
)

func TestSharedTemplateFiles_ContainsExpectedMarkers(t *testing.T) {
	want := map[string]string{
		"pyproject.toml": "{{INSERT:deps}}", "docker-compose.yml": "{{INSERT:compose-services}}",
		".env.example": "{{INSERT:env}}", "README.md": "{{INSERT:readme-sections}}",
	}
	for file, marker := range want {
		tmpl, ok := SharedTemplateFiles[file]
		if !ok || !strings.Contains(tmpl, marker) {
			t.Errorf("%s missing marker %s (present=%v)", file, marker, ok)
		}
	}
}
```

- [ ] **Step 2: Run test to verify it fails, then populate `SharedTemplateFiles`**

```go
// internal/engine/composition.go — replace the empty SharedTemplateFiles declaration
var SharedTemplateFiles = map[string]string{
	"pyproject.toml": `[project]
name = "{{.ProjectName}}"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
{{INSERT:deps}}
]

[project.optional-dependencies]
dev = [
{{INSERT:dev-deps}}
]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["src*"]

[tool.ruff]
target-version = "py312"
line-length = 100
`,
	"docker-compose.yml": "services:\n{{INSERT:compose-services}}\nvolumes:\n{{INSERT:compose-volumes}}\n",
	".env.example":       "{{INSERT:env}}\n",
	"README.md":          "# {{.ProjectName}}\n\nGenerated by projectgen.\n\n{{INSERT:readme-sections}}\n",
}
```

(`[build-system]`/`[tool.setuptools.packages.find]` added versus the
previous revision — without it, `pip install -e .` falls back to
setuptools' legacy auto-discovery, which is fragile; Task 25's smoke test
depends on this working reliably.)

Run: `go test ./internal/engine/...` — expect PASS.

- [ ] **Step 3: Move the exception/enum files, verbatim**

```bash
mkdir -p templates/core/default/src/shared templates/core/default/src/shared_kernel
git mv src/shared_kernel/exceptions.py templates/core/default/src/shared_kernel/exceptions.py
git mv src/shared/exceptions.py templates/core/default/src/shared/exceptions.py
git mv src/shared/enums.py templates/core/default/src/shared/enums.py
find templates/core/default/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 4: Write the new `AuthContext` structural type**

```python
# templates/core/default/src/shared/auth_context.py.tmpl
from typing import Protocol


class AuthContext(Protocol):
    """Structural shape every auth adapter's request context satisfies.

    Used by entities that want to stay adapter-agnostic (see the generic
    `_scaffold` entity template) — a type hint against this Protocol
    accepts `tenancy/on`'s `TenantContext` or `auth/self-hosted`'s own
    context object with no inheritance required on either side.
    """

    sub: str
    org_slug: str
    roles: list[str]
    grants: list[str]
```

- [ ] **Step 5: Write the base fragments**

```toml
# templates/core/default/fragment.deps.toml.tmpl
  "pydantic-settings==2.6.1",
```

```toml
# templates/core/default/fragment.dev-deps.toml.tmpl
  "pytest==8.3.4",
  "pytest-asyncio==0.24.0",
  "pytest-cov==6.0.0",
```

(No `fragment.env.tmpl` here — the env vars an earlier draft put here
(`API_TITLE`/`API_DEBUG`/`API_ENVIRONMENT`/`ORIGINS`) are read only by
`src/shared/web/api_settings.py`, which is `framework/fastapi`'s own
ordinary content (Task 18), not `core`'s — `core` is active for every
framework, including Django/Robyn, which never render `api_settings.py`
at all. Round-6 critic Minor finding: shipping FastAPI-only env vars
into every project's `.env.example` regardless of framework is the same
"axis assumes another axis" shape as every other defect this plan
chases, just for a config file instead of Python code. Task 18 Step 7
contributes this fragment instead.)

```markdown
# templates/core/default/fragment.readme-sections.md.tmpl
Framework: {{.Framework}}
DB: {{.DB}}
Multitenant: {{.Tenancy}}
```

- [ ] **Step 6: Commit**

```bash
git add templates/core internal/engine/composition.go internal/engine/basefiles_test.go
git commit -m "Add core axis: exceptions/enums moved verbatim, new AuthContext structural type"
```

---

### Task 18: `framework/fastapi` axis — bootstrap code and the real composition-root structure

**Files:**
- Modify (move): `src/shared/web/**` (minus `routes/router.py`, `exception_handling/exception_map.py`), `src/shared/logging/**`, `src/shared/di/app_root_provider.py` → `templates/framework/fastapi/src/shared/{web,logging,di}/*.tmpl`
- Move (as composition templates, not axis content): `src/shared/di/providers.py`, `src/shared/web/routes/router.py`, `src/shared/web/exception_handling/exception_map.py` → `templates/framework/fastapi/composition/{providers,router,exception_map}.py.tmpl`
- Create: `templates/framework/fastapi/fragment.{deps.toml,env}.tmpl`
- Modify: `internal/engine/composition.go` — register FastAPI's composition templates via `RegisterCompositionTemplate` from an explicit, testable function (not a package-level panic)

**Interfaces:**
- Reproduces the real structure read in this revision: `router.py`'s
  root `router` (with the 422 response model), `v1_router` (prefixed by
  `api_settings.api_v1_prefix`, carrying every `contrib/fastapi-router`
  contribution), and `health_check_router` included on the root;
  `exception_map.py`'s four dicts (`CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES`
  seeded directly from `core`'s four base exception classes — not a
  fragment, since these never vary by axis selection —,
  `LOGICAL_EXCEPTIONS_TO_STATUS_CODES` fed by `contrib/fastapi-exceptions`
  fragments, `DOMAIN_EXCEPTIONS_TO_STATUS_CODES` as their merge, and
  `INFRASTRUCTURE_EXCEPTIONS_TO_STATUS_CODES` also fed by
  `contrib/fastapi-exceptions`); `providers.py`'s `get_providers_list()`
  fed by `protocol/dishka` fragments from db/auth/secrets/temporal (Tasks
  19/22/23) and each entity's own `contrib`/`entity-inbound` `dishka`
  fragments.

- [ ] **Step 1: Move the non-composition bootstrap files — EXCEPT `bootstrap.py`, which is tenancy-specific despite living under `shared/web/` in the source tree (spec §15.2) and moves in Task 21 instead**

```bash
mkdir -p templates/framework/fastapi/src/shared/web templates/framework/fastapi/src/shared/di
for p in src/shared/web/*; do
  if [ "$(basename "$p")" = "bootstrap.py" ]; then
    continue  # stays at its source path for Task 21 Step 2
  fi
  git mv "$p" "templates/framework/fastapi/src/shared/web/$(basename "$p")"
done
git mv src/shared/logging templates/framework/fastapi/src/shared/logging
git mv src/shared/di/app_root_provider.py templates/framework/fastapi/src/shared/di/app_root_provider.py
find templates/framework/fastapi/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

(Per-child moves, not `git mv src/shared/web templates/.../web` followed
by a `git rm` — the directory-then-remove sequence a previous revision
used actually deletes `bootstrap.py`'s content instead of leaving it at
its original path for Task 21 to pick up.)

(Read `src/shared/web/bootstrap.py` before moving anything, in this
task, to confirm it is the only file in `shared/web/` that imports
tenancy modules — Task 16's inventory table only lists the general
pattern; verify no sibling file has the same problem before assuming the
one-file carve-out is complete.)

- [ ] **Step 2: Pull the three composition files out into `composition/`**

```bash
mkdir -p templates/framework/fastapi/composition
git mv templates/framework/fastapi/src/shared/web/routes/router.py.tmpl templates/framework/fastapi/composition/router.py.tmpl
git mv templates/framework/fastapi/src/shared/web/exception_handling/exception_map.py.tmpl templates/framework/fastapi/composition/exception_map.py.tmpl
git mv src/shared/di/providers.py templates/framework/fastapi/composition/providers.py.tmpl
```

- [ ] **Step 3: Rewrite `providers.py` with markers, preserving the real docstring's warning about forgetting to register a provider**

```python
# templates/framework/fastapi/composition/providers.py.tmpl
"""
The single place every bounded context's Provider is registered.

Every context (including one scaffolded by `generator add-entity`) must
add its Provider here — otherwise its use cases and adapters never reach
the DI container, and FromDishka[...] fails at request time with "no
provider for type X". Unlike the tool this generator replaces, every
provider listed below arrived as a fragment contributed automatically by
the axis/entity that owns it — nothing here is hand-maintained.
"""

{{INSERT:di-import}}


def get_providers_list() -> list:
    return [
{{INSERT:di-provide}}
    ]
```

- [ ] **Step 4: Rewrite `router.py` with markers, preserving the real two-tier structure**

```python
# templates/framework/fastapi/composition/router.py.tmpl
from fastapi import APIRouter
from starlette import status

from src.shared.web.api_settings import get_api_settings
from src.shared.web.routes.health_check import router as health_check_router
from src.shared.web.web_models import BaseWebOutputModel

{{INSERT:route-import}}

api_settings = get_api_settings()
router = APIRouter(
    responses={status.HTTP_422_UNPROCESSABLE_ENTITY: {'model': BaseWebOutputModel}},
)

v1_router = APIRouter(prefix=api_settings.api_v1_prefix)
{{INSERT:route-include}}

router.include_router(health_check_router)
router.include_router(v1_router)
```

(`{{INSERT:route-include}}` lines are `v1_router.include_router(x_router)`
calls, one per contributing axis/entity — see Task 21/22/24 for the
concrete fragments. A zero-contribution render still produces valid
Python: `v1_router` with nothing included on it is legal, no `pass`-guard
needed here, unlike Task 29's Flask `blueprints.py`.)

- [ ] **Step 5: Rewrite `exception_map.py` with markers, preserving the real four-dict structure and the core dict's fixed (non-fragment) content**

```python
# templates/framework/fastapi/composition/exception_map.py.tmpl
from starlette import status

from src.shared_kernel.exceptions import (
    EntityAlreadyExistError,
    EntityNotFoundError,
    EntityValidationError,
    PermissionDeniedError,
)

{{INSERT:exception-import}}

CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES = {
    EntityNotFoundError: status.HTTP_404_NOT_FOUND,
    EntityAlreadyExistError: status.HTTP_409_CONFLICT,
    EntityValidationError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
}

LOGICAL_EXCEPTIONS_TO_STATUS_CODES = {
{{INSERT:logical-exception-map-entry}}
}

DOMAIN_EXCEPTIONS_TO_STATUS_CODES = {
    **CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES,
    **LOGICAL_EXCEPTIONS_TO_STATUS_CODES,
}

INFRASTRUCTURE_EXCEPTIONS_TO_STATUS_CODES = {
{{INSERT:infrastructure-exception-map-entry}}
}
```

`CORE_DOMAIN_EXCEPTIONS_TO_STATUS_CODES` is fixed content (not a
fragment) because `core` is always active and its four base categories
never vary by axis selection — matching the real file's own comment that
Starlette's exception-MRO lookup means registering these four is
sufficient for every context's own exception subclasses, with no
per-context entry needed here at all. Only genuinely context-specific,
non-CRUD exceptions (like the real file's `CannotDeletePlatformTenantError`)
and infrastructure exceptions need fragments — see Task 21/22's
`contrib/fastapi-exceptions`.

- [ ] **Step 6: Guard `application.py`'s conditionally-needed imports AND call sites (spec §15.3 — a guarded call with an unguarded import still fails)**

Read the moved `templates/framework/fastapi/src/shared/web/application.py.tmpl`
and guard both the import block and the `_lifespan` body:

```python
{{if or (eq .DB "sqlalchemy-postgres") (eq .DB "sqlalchemy-mysql")}}
from sqlalchemy.ext.asyncio import AsyncEngine

from src.shared.db.init_db import init_models
{{end}}
{{if .Tenancy}}
import asyncio

from src.shared.web.bootstrap import provision_tenant_zero
{{end}}
```

(`import asyncio` moves into this guard too, not just
`from src.shared.web.bootstrap import provision_tenant_zero` — the live
file's only use of `asyncio` is the `asyncio.create_task(…)` call below,
also `.Tenancy`-guarded, so leaving the import unconditional would ship
an unused import into every non-tenant project. Round-6 critic Minor
finding: the same "guarded call, unguarded import" shape as round 5's
`_temporal_settings` bug, just at the top level of this file instead of
a module-level statement.)

```python
@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
{{- if or (eq .DB "sqlalchemy-postgres") (eq .DB "sqlalchemy-mysql")}}
    engine = await application_root_provider.get(AsyncEngine)
    await init_models(engine)
{{- end}}
{{- if .Tenancy}}
    asyncio.create_task(provision_tenant_zero())
{{- end}}
    yield
```

`db=none`/`db=mongodb` now render neither the `AsyncEngine`/`init_models`
import nor the call. `tenancy=false` now renders neither the
`provision_tenant_zero` import nor the call — and since `bootstrap.py`
itself moved to `tenancy/on/protocol/fastapi-router/` (Step 1), the
module this import would reference does not exist at all in a non-tenant
project, so the guard matches reality instead of merely happening not to
be exercised.

Add a cheap render-time text assertion (not a full Python boot) to
`internal/engine/pipeline_test.go` — generate with
`DB: "none", Tenancy: false` and assert the rendered `application.py`
contains neither the substring `AsyncEngine` nor `provision_tenant_zero`;
repeat for `DB: "sqlalchemy-postgres", Tenancy: false` and assert
`AsyncEngine` is present but `provision_tenant_zero` is not. This catches
an import/call-site guard mismatch immediately, far more cheaply than
waiting for Task 25's full smoke boot.

- [ ] **Step 7: Add the FastAPI deps/env fragments, register the composition templates, and verify**

```toml
# templates/framework/fastapi/fragment.deps.toml.tmpl
  "fastapi==0.115.5",
  "uvicorn[standard]==0.32.1",
  "python-multipart==0.0.20",
  "dishka>=1.10.1",
```

```bash
# templates/framework/fastapi/fragment.env.tmpl
API_TITLE="{{.ProjectName}}"
API_DEBUG=false
API_ENVIRONMENT=local
ORIGINS=http://localhost:3000
```

(Moved here from `core/default` — Task 17 Step 5's note — since only
`src/shared/web/api_settings.py`, this axis's own ordinary content,
reads these.)

Registration happens against `templatesFS` at first use via
`RegisterFastAPIComposition`, called from `cmd/generator`'s `main()` and
from every test that exercises `Generate` with `framework=fastapi` —
never from a bare package-level `func init()` or `var` initializer (that
was the previous revision's panic-on-missing-embed defect):

```go
// internal/engine/composition.go — add
func RegisterFastAPIComposition(templatesFS fs.FS) error {
	for filename, embeddedPath := range map[string]string{
		"src/shared/di/providers.py":                          "framework/fastapi/composition/providers.py.tmpl",
		"src/shared/web/routes/router.py":                      "framework/fastapi/composition/router.py.tmpl",
		"src/shared/web/exception_handling/exception_map.py":   "framework/fastapi/composition/exception_map.py.tmpl",
	} {
		if err := RegisterCompositionTemplate(templatesFS, "fastapi", filename, embeddedPath); err != nil {
			return err
		}
	}
	return nil
}
```

Add a matching call in `cmd/generator/main.go`'s `run()`, before
dispatching to `runNew`/`runAddEntity`:

```go
// cmd/generator/main.go — inside run(), before the switch
if err := engine.RegisterFastAPIComposition(templates.FS); err != nil {
	fmt.Fprintln(stderr, err)
	return 1
}
// (Tasks 29-32 add their own Register<Framework>Composition calls here too.)
```

And a `TestRegisterFastAPIComposition_AllPathsExist` in
`internal/engine/composition_test.go` asserting `RegisterFastAPIComposition(templates.FS)`
returns `nil` once Tasks 18-24 land, run in CI (Task 37) so a missing
embedded path fails a test, not a user's first invocation.

```bash
go build ./... && go test ./...
git add templates/framework/fastapi internal/engine/composition.go cmd/generator/main.go
git commit -m "Move FastAPI bootstrap into framework/fastapi; register composition templates lazily, matching the real router/exception_map structure"
```

---

### Task 19: `db/sqlalchemy-postgres` axis + its shared `protocol/dishka` provider and fragment

**Files:**
- Modify (move): `src/shared/db/**` (minus `provider.py`) → `templates/db/sqlalchemy-postgres/src/shared/db/*.tmpl`
- Modify (move): `src/shared/db/provider.py` → `templates/db/sqlalchemy-postgres/protocol/dishka/src/shared/db/provider.py.tmpl` (spec §14.2/§15 — it imports `dishka` at module level, so it is framework-protocol-specific, not ordinary content; ordinary content renders for every framework including Django/Robyn, which never install `dishka` — round-6 critic Critical #1)
- Create: `templates/db/sqlalchemy-postgres/fragment.{deps.toml,compose-services.yml,compose-volumes.yml,env}.tmpl`
- Create: `templates/db/sqlalchemy-postgres/protocol/dishka/fragment.{di-import,di-provide}.py.tmpl`

**Interfaces:** — this fragment pair is collected for **every** framework
whose `compat.ProtocolsFor` includes `"dishka"` (FastAPI, Flask,
Litestar) with **zero duplication** — the fix for the previous
revision's `cp`-loop cloning (spec §14.1). `provider.py` itself is a
full file under `protocol/dishka/`, not `contrib/dishka/`, since it is
not a merge fragment (nothing assembles it into a composition root) —
it is the same "framework-specific full file, gated by protocol
declaration" category `tenancy/on`'s `TenancyProvider` already uses
under `protocol/fastapi-router/` (Task 21). No dedicated `dishka`
dependency entry is needed here: `framework/fastapi`, `framework/flask`,
and `framework/litestar` (Tasks 18/29/30) already contribute
`"dishka>=1.10.1"` unconditionally from their own `fragment.deps.toml.tmpl`,
and `provider.py` only ever renders when one of those three frameworks
is active (the only frameworks declaring the `dishka` protocol) — so the
dependency is always present exactly when the file that needs it exists.

- [ ] **Step 1: Move and suffix — `provider.py` moves separately from the rest**

```bash
mkdir -p templates/db/sqlalchemy-postgres/src/shared
git mv src/shared/db templates/db/sqlalchemy-postgres/src/shared/db
mkdir -p templates/db/sqlalchemy-postgres/protocol/dishka/src/shared/db
git mv templates/db/sqlalchemy-postgres/src/shared/db/provider.py templates/db/sqlalchemy-postgres/protocol/dishka/src/shared/db/provider.py
find templates/db/sqlalchemy-postgres/src templates/db/sqlalchemy-postgres/protocol -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 1a: Guard `init_models`'s tenancy-specific model import (spec §15.2/§16 — an import inside a function body is exactly as much a coupling as a module-level one, and this one is invisible to a pure `import src.shared.web.main` smoke check since it never executes at import time)**

Read `templates/db/sqlalchemy-postgres/src/shared/db/init_db.py.tmpl` —
`init_models(engine)` imports `TenantModel` from
`src.tenancy.infrastructure.adapters.outbound.postgres.models` inside its
own body, purely to register it with SQLAlchemy's metadata before
`create_all`. Guard it:

```python
async def init_models(engine: AsyncEngine) -> None:
{{if .Tenancy}}
    from src.tenancy.infrastructure.adapters.outbound.postgres.models import (  # noqa: F401
        TenantModel,
    )
{{end}}
    ...
```

Without this guard, `--db sqlalchemy-postgres --tenancy=false` (exactly
the `fastapi-nontenant-layer-first` golden fixture, Task 26) generates a
project that imports and lints cleanly but raises `ModuleNotFoundError`
the moment `_lifespan` actually calls `init_models` at real startup. This
specific defect lives inside a function body, so it is undetectable by
golden diff and — unlike the module-level defects Task 25 Step 1's
whole-module import walk catches — also undetectable by any import-only
check, since `init_models`'s body only runs when something calls it, not
when the module is imported. Actually invoking `_lifespan` to catch this
class of bug for real would require a live PostgreSQL connection (see
Task 25's stated scope boundary — this plan does not stand up
`docker-compose.yml`'s services for template validation); the guard
above plus a render-time text assertion is the right-sized fix instead:
add the assertion in `internal/engine/pipeline_test.go` as the actual
regression test for this bug — generate with `DB: "sqlalchemy-postgres",
Tenancy: false` and assert the rendered `init_db.py` does not contain the
substring `TenantModel`. This is not a "cheaper first line of defense"
awaiting a stronger runtime check later; it is the complete fix this
plan ships for this defect.

- [ ] **Step 2: Write fragments**

```toml
# templates/db/sqlalchemy-postgres/fragment.deps.toml.tmpl
  "sqlalchemy[asyncio]==2.0.36",
  "asyncpg==0.30.0",
```

```yaml
# templates/db/sqlalchemy-postgres/fragment.compose-services.yml.tmpl
  postgres:
    image: docker.io/library/postgres:16-alpine
    environment:
      POSTGRES_DB: {{.ProjectName}}
      POSTGRES_USER: {{.ProjectName}}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-dev}
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "{{.ProjectName}}"]
      interval: 5s
      timeout: 3s
      retries: 20
```

```yaml
# templates/db/sqlalchemy-postgres/fragment.compose-volumes.yml.tmpl
  postgres_data:
```

```bash
# templates/db/sqlalchemy-postgres/fragment.env.tmpl
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER={{.ProjectName}}
POSTGRES_PASSWORD=dev
POSTGRES_DB={{.ProjectName}}
```

```python
# templates/db/sqlalchemy-postgres/protocol/dishka/fragment.di-import.py.tmpl
from src.shared.db.provider import DbProvider
```

```python
# templates/db/sqlalchemy-postgres/protocol/dishka/fragment.di-provide.py.tmpl
        DbProvider(),
```

(These two fragments live alongside `provider.py` under `protocol/dishka/`
now, not `contrib/dishka/` — `CollectAxisContribution` (Task 9) already
collects fragments found anywhere under `protocol/<protocol>/` the same
way it collects `contrib/<protocol>/`'s, so this is a pure location
change with no engine behavior difference. Keeping the DI-wiring
fragments next to the file they wire, both gated by the same protocol
declaration, avoids a split where the provider class and its own
registration fragment could independently drift.)

- [ ] **Step 3: Verify with a small render-check script, then commit**

```bash
cat > /tmp/render_check.go <<'EOF'
package main
import ("fmt"; "os"; "projectgen/internal/engine")
func main() {
	out, frags, err := engine.CollectAxisContribution(os.DirFS("templates"), "db", "sqlalchemy-postgres", engine.BuildContext{ProjectName: "acme"}, []string{"dishka"})
	if err != nil { fmt.Println("ERROR:", err); os.Exit(1) }
	fmt.Printf("files=%d fragments=%d\n", len(out.Files), len(frags))
}
EOF
go run /tmp/render_check.go && rm /tmp/render_check.go
```

```bash
git add templates/db/sqlalchemy-postgres
git commit -m "Move SQLAlchemy/PostgreSQL into db/sqlalchemy-postgres with a shared dishka contrib fragment"
```

---

### Task 20: `db/none` axis

**Files:** Create `templates/db/none/.gitkeep`.

- [ ] **Step 1: Create and commit**

```bash
mkdir -p templates/db/none && touch templates/db/none/.gitkeep
git add templates/db/none
git commit -m "Add the db/none no-op axis"
```

---

### Task 21: `tenancy/on`/`tenancy/off` — ordinary content, FastAPI-only protocol subtree, shared dishka fragment

**Files:**
- Modify (move): `src/tenancy/{domain,application}/**`, outbound adapters (`infrastructure/adapters/outbound/**`) → `templates/tenancy/on/src/tenancy/{domain,application,infrastructure/adapters/outbound}/*.tmpl` (ordinary content — framework-agnostic)
- Modify (move): `src/shared_kernel/value_object.py`, `src/shared_kernel/policies.py` → `templates/tenancy/on/src/shared_kernel/{value_object,policies}.py.tmpl` (ordinary content — genuinely tenancy-specific, unlike `exceptions.py` which moved to `core`)
- Modify (move): `src/tenancy/infrastructure/adapters/inbound/http/**` → `templates/tenancy/on/protocol/fastapi-router/src/tenancy/infrastructure/adapters/inbound/http/*.tmpl`
- Modify (move): `src/tenancy/infrastructure/provider.py` → `templates/tenancy/on/protocol/fastapi-router/src/tenancy/infrastructure/provider.py.tmpl` (Dishka `Provider` class construction itself references the inbound-independent adapters, but the class is only meaningful where FastAPI/Dishka wiring exists in this iteration — see the Phase-5 scope boundary in Global Constraints; kept under `protocol/fastapi-router/` alongside the router rather than under `contrib/dishka/`, since Flask/Litestar do not get tenancy's HTTP routes at all in this revision and therefore have no use for tenancy's provider either)
- Modify (move): `src/shared/web/bootstrap.py` → `templates/tenancy/on/protocol/fastapi-router/src/shared/web/bootstrap.py.tmpl` (spec §15.2 — tenancy-specific despite its source-tree location under `shared/web/`; Task 18 explicitly excludes this one file from its otherwise-wholesale move of `shared/web/`)
- Modify (split): `src/tenancy/infrastructure/adapters/outbound/temporal/temporal_tenancy_adapter.py` → two files, `templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound/temporal/temporal_tenancy_adapter.py.tmpl` (the real, `temporalio`-dependent `TemporalTenancyAdapter`, its entire body wrapped in `{{if .Temporal}}` — see Step 3) and `.../null_temporal_tenancy_adapter.py.tmpl` (`NullTemporalTenancyAdapter`, zero dependencies, unconditional) — spec §15.3: one module exporting both meant importing either one pulled in `temporalio`
- Create: `templates/tenancy/on/contrib/fastapi-router/fragment.{route-import,route-include}.py.tmpl`
- Create: `templates/tenancy/on/contrib/fastapi-exceptions/fragment.logical-exception-map-entry.py.tmpl`, `fragment.exception-import.py.tmpl`
- Create: `templates/tenancy/off/.gitkeep`

**Interfaces:** — fixes both the previous revision's unconditional
`temporal_settings`/`temporalio` import (guarded fully this time,
including a module split so importing the null adapter never touches
`temporalio` at all) and the "kernel axis ships FastAPI-coupled code
regardless of framework" defect (the inbound HTTP tree now only renders
when `fastapi-router` is a declared protocol of the active framework).

- [ ] **Step 1: Move ordinary (framework-agnostic) content**

```bash
mkdir -p templates/tenancy/on/src/tenancy templates/tenancy/on/src/shared_kernel
git mv src/tenancy/domain templates/tenancy/on/src/tenancy/domain
git mv src/tenancy/application templates/tenancy/on/src/tenancy/application
mkdir -p templates/tenancy/on/src/tenancy/infrastructure/adapters
git mv src/tenancy/infrastructure/adapters/outbound templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound
git mv src/shared_kernel/value_object.py templates/tenancy/on/src/shared_kernel/value_object.py
git mv src/shared_kernel/policies.py templates/tenancy/on/src/shared_kernel/policies.py
```

- [ ] **Step 2: Move the FastAPI-only inbound/provider/bootstrap tree into `protocol/fastapi-router/`**

```bash
mkdir -p templates/tenancy/on/protocol/fastapi-router/src/tenancy/infrastructure
git mv src/tenancy/infrastructure/adapters/inbound templates/tenancy/on/protocol/fastapi-router/src/tenancy/infrastructure/adapters/inbound
git mv src/tenancy/infrastructure/provider.py templates/tenancy/on/protocol/fastapi-router/src/tenancy/infrastructure/provider.py
mkdir -p templates/tenancy/on/protocol/fastapi-router/src/shared/web
git mv src/shared/web/bootstrap.py templates/tenancy/on/protocol/fastapi-router/src/shared/web/bootstrap.py
find templates/tenancy/on -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
mkdir -p templates/tenancy/off && touch templates/tenancy/off/.gitkeep
```

- [ ] **Step 3: Split the Temporal outbound adapter so importing the null adapter never touches `temporalio` (spec §15.3)**

Read `src/tenancy/infrastructure/adapters/outbound/temporal/temporal_tenancy_adapter.py`
(now at `templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound/temporal/temporal_tenancy_adapter.py.tmpl`
after Step 1) — it exports both `TemporalTenancyAdapter` (real,
`temporalio`-dependent) and `NullTemporalTenancyAdapter` from one module
with a **module-level** `from temporalio.client import Client`. Split it:

```python
# templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound/temporal/temporal_tenancy_adapter.py.tmpl
{{if .Temporal}}
import logging

from temporalio.client import Client

logger = logging.getLogger(__name__)


class TemporalTenancyAdapter:
    """
    Реализация `ITemporalTenancyPort`.

    Управляет Temporal namespace тенанта: создание при провижининге,
    удаление при деструкции.
    """

    def __init__(self, client: Client) -> None:
        self._client = client

    async def provision_namespace(self, org_slug: str) -> None:
        from google.protobuf.duration_pb2 import Duration
        from temporalio.api.workflowservice.v1 import RegisterNamespaceRequest
        from temporalio.service import RPCError

        try:
            await self._client.workflow_service.register_namespace(
                RegisterNamespaceRequest(
                    namespace=org_slug,
                    workflow_execution_retention_period=Duration(seconds=86400 * 30),
                )
            )
        except RPCError as exc:
            msg = str(exc).lower()
            if 'already registered' in msg or 'namespace already exists' in msg:
                return
            raise

    async def delete_namespace(self, org_slug: str) -> None:
        from temporalio.api.operatorservice.v1 import DeleteNamespaceRequest
        from temporalio.service import RPCError

        try:
            await self._client.operator_service.delete_namespace(
                DeleteNamespaceRequest(namespace=org_slug)
            )
        except (RPCError, Exception) as exc:
            logger.warning(
                'temporal_tenancy_namespace_delete_failed',
                extra={'org': org_slug, 'error_message': str(exc)},
            )
{{end}}
```

(**Wrap the entire file body in `{{if .Temporal}}…{{end}}`, not just the
import** — round-6 architect review, B1/B2. `tenancy/on`'s ordinary
content renders whenever `tenancy=true`, independent of `.Temporal`
(`TestActiveAxes_TenancyOffTemporalOn`, Task 4), so a file kept as
ordinary content with an always-present module-level `from
temporalio.client import Client` needs `temporalio` installed even when
`Temporal: false` — which is exactly the bug an earlier draft of this
step tried to paper over by adding an unconditional `temporalio`
dependency to `tenancy/on`'s own `fragment.deps.toml.tmpl` (removed
below). That "fix" made this same step's own render-time assertion
(further down) fail on the exact configuration it is written for:
`Tenancy: true, Temporal: false` would still render a file containing
`temporalio`, `from temporalio.client import Client` — the assertion
and the file it inspects were edited independently and stopped agreeing.
Wrapping the whole body instead means the rendered file is empty
whitespace when `Temporal: false` — a valid, `import`-safe, zero-dependency
Python module — so the file, the assertion, and the dependency
manifest are all consistent for the same reason: nothing in this file
exists (semantically) unless `.Temporal` is true. This is the general
form of the fix, not a one-off: a file whose only content is entirely
gated on a *different* axis's flag renders as ordinary content of the
axis that ships it, wrapped whole in that flag's `{{if}}`, rather than
the axis manufacturing a fake dependency to paper over the file always
existing.)

```python
# templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound/temporal/null_temporal_tenancy_adapter.py.tmpl
import logging

logger = logging.getLogger(__name__)


class NullTemporalTenancyAdapter:
    """
    No-op реализация `ITemporalTenancyPort` для окружений без Temporal
    (`TEMPORAL_ENABLED=false`, см. `shared.temporal.temporal_settings`).

    Позволяет использовать kernel-шаблон без поднятого Temporal вообще —
    провижининг/снос тенанта просто пропускает этот шаг.
    """

    async def provision_namespace(self, org_slug: str) -> None:
        logger.info('temporal_tenancy_namespace_provision_skipped', extra={'org': org_slug})

    async def delete_namespace(self, org_slug: str) -> None:
        logger.info('temporal_tenancy_namespace_delete_skipped', extra={'org': org_slug})
```

(`NullTemporalTenancyAdapter` never referenced `ITemporalTenancyPort` or
any other tenancy-domain symbol in the live file — only `logging`. It
needs no port import, contrary to an earlier draft of this step that
claimed it needed "its own port interface".)

Now fix `templates/tenancy/on/protocol/fastapi-router/src/tenancy/infrastructure/provider.py.tmpl`.
The live file has a **module-level statement**, not just a module-level
import — `_temporal_settings = get_temporal_settings()` at file scope,
followed by a class-body `if _temporal_settings.enabled:` that picks which
provider method to define. Both the statement and the class-body branch
must become the *same* `{{if .Temporal}}` — a template guard on the import
alone (as an earlier draft of this step specified) leaves
`_temporal_settings = get_temporal_settings()` rendering unconditionally,
which is a `NameError`-free but still-broken import of
`src.shared.temporal.temporal_settings` in every non-Temporal project, and
the `if _temporal_settings.enabled:` branch it drives would always
evaluate `False` at runtime instead of being decided at generation time.
Replace the import block, the module-level statement and its docstring
comment, and the class-body conditional together:

```python
{{if .Temporal}}
from src.tenancy.infrastructure.adapters.outbound.temporal.temporal_tenancy_adapter import (
    TemporalTenancyAdapter,
)
{{else}}
from src.tenancy.infrastructure.adapters.outbound.temporal.null_temporal_tenancy_adapter import (
    NullTemporalTenancyAdapter,
)
{{end}}
```

Delete the `_temporal_settings = get_temporal_settings()` module-level
statement and its preceding comment entirely — there is nothing left to
read at import time; the choice of adapter is now made at generation
time by `.Temporal`. Rewrite the class-body branch (and the docstring's
point 2, which explains *why* the choice is conditional — update its
wording from "регистрируется УСЛОВНО, в зависимости от `TEMPORAL_ENABLED`"
to "регистрируется по флагу `Temporal`, зафиксированному на этапе
генерации проекта" so it no longer describes a runtime settings read that
no longer exists) from:

```python
    if _temporal_settings.enabled:
        temporal_adapter = provide(TemporalTenancyAdapter, provides=ITemporalTenancyPort)
    else:

        @provide
        def get_temporal_adapter(self) -> ITemporalTenancyPort:
            return NullTemporalTenancyAdapter()
```

to:

```python
{{if .Temporal}}
    temporal_adapter = provide(TemporalTenancyAdapter, provides=ITemporalTenancyPort)
{{else}}

    @provide
    def get_temporal_adapter(self) -> ITemporalTenancyPort:
        return NullTemporalTenancyAdapter()
{{end}}
```

Add a render-time text assertion (same pattern as Task 18 Step 6)
generating with `Tenancy: true, Temporal: false` and asserting the
rendered tree contains no file with any of the substrings `temporalio`,
`temporal_settings`, or `get_temporal_settings` anywhere — checking only
`temporalio` (as an earlier draft of this step did) would have missed
exactly the bug this step just fixed, since `_temporal_settings` and
`get_temporal_settings` contain neither of those two words as a
substring of `temporalio`.

- [ ] **Step 4: Write the deps and dishka fragments**

`tenancy/on` contributes no deps of its own beyond what `PyJWT` would
have covered — and it doesn't need `PyJWT` either. Grepping the live
tree shows `jwt` is imported only from `src/shared/auth/client.py` and
`src/shared/auth/http/dependencies.py`, both `auth/authentik` content
(Task 22), and the tenancy biconditional (spec §16) makes `tenancy=true`
and `auth=authentik` always co-active, so `auth/authentik`'s own
`fragment.deps.toml.tmpl` already covers it. `templates/tenancy/on/fragment.deps.toml.tmpl`
is therefore not needed at all — remove it from the Files list above; do
not create it. `temporalio` is **not** contributed here either, unlike an
earlier draft of this step: after Step 3's fix, `temporal_tenancy_adapter.py.tmpl`
renders as empty whitespace whenever `Temporal: false`, so the only file
that needs `temporalio` only exists (non-trivially) when `temporal/on`'s
own `fragment.deps.toml.tmpl` (Task 23) already contributes it — no
duplicate, no unconditional install of `grpc`/`protobuf` into a project
that never uses Temporal.

- [ ] **Step 5: Write the FastAPI-router contribution fragments**

```python
# templates/tenancy/on/contrib/fastapi-router/fragment.route-import.py.tmpl
from src.tenancy.infrastructure.adapters.inbound.http.router import router as tenancy_router
```

```python
# templates/tenancy/on/contrib/fastapi-router/fragment.route-include.py.tmpl
v1_router.include_router(tenancy_router)
```

Note this fragment set also needs a `dishka` contribution for
`TenancyProvider` — since `TenancyProvider` lives under
`protocol/fastapi-router/` (Step 2's placement, because it is only
meaningful where FastAPI's router exists in this iteration), its
`di-import`/`di-provide` fragments live alongside it in the same
protocol-scoped location, at
`templates/tenancy/on/protocol/fastapi-router/fragment.di-import.py.tmpl`
and `fragment.di-provide.py.tmpl` — **not** under `contrib/dishka/`,
since a `TenancyProvider` no other framework can use has no reason to
live in the shared-across-frameworks tree. `CollectAxisContribution`
(Task 9) already collects fragments found anywhere under
`protocol/<protocol>/` the same way it collects `contrib/<protocol>/`'s
— add these two files directly inside the `protocol/fastapi-router/` tree
at its root (not nested under `src/`):

```python
# templates/tenancy/on/protocol/fastapi-router/fragment.di-import.py.tmpl
from src.tenancy.infrastructure.provider import TenancyProvider
```

```python
# templates/tenancy/on/protocol/fastapi-router/fragment.di-provide.py.tmpl
        TenancyProvider(),
```

- [ ] **Step 6: Write the exception fragments**

```python
# templates/tenancy/on/contrib/fastapi-exceptions/fragment.exception-import.py.tmpl
from src.tenancy.domain.exceptions import CannotDeletePlatformTenantError
```

```python
# templates/tenancy/on/contrib/fastapi-exceptions/fragment.logical-exception-map-entry.py.tmpl
    CannotDeletePlatformTenantError: status.HTTP_403_FORBIDDEN,
```

(Matches the real file's `LOGICAL_EXCEPTIONS_TO_STATUS_CODES` entry
exactly — `CannotDeletePlatformTenantError` is tenancy's one
non-CRUD-shaped domain exception per Task 18 Step 5's design.)

(`CollectAxisContribution`'s handling of `protocol/<protocol>/` fragments
was fixed directly in Task 9 — this task only needs to author the
fragment files above and rely on that behavior, not patch the engine.)

- [ ] **Step 7: Run the full engine test suite, then commit**

```bash
go test ./...
git add templates/tenancy
git commit -m "Split tenancy into ordinary content + fastapi-router protocol subtree (incl. bootstrap.py); split the temporal adapter module"
```

---

### Task 22: `auth/authentik`, `auth/self-hosted`, `secrets/openbao`, `secrets/none` — split by real coupling, verified against the live provider files

**Files:**
- Modify (move): `src/shared/authentik/**` (minus `provider.py`) → `templates/auth/authentik/src/shared/authentik/*.tmpl` (ordinary — no FastAPI import in this tree)
- Modify (move): `src/shared/authentik/provider.py` → `templates/auth/authentik/protocol/dishka/src/shared/authentik/provider.py.tmpl` (imports `dishka` at module level — ordinary content renders for every framework including Django/Robyn, which never install `dishka`; round-6 critic Critical #1, same class as Task 19's `DbProvider` carve-out)
- Modify (move): `src/shared/auth/client.py`, `exceptions.py`, `provider.py` → `templates/auth/authentik/src/shared/auth/{client,exceptions,provider}.py.tmpl` (ordinary — `AuthProvider` imports `RequestAuthenticator`/`FlowChallengePresenter`/`TokenPresenter`, all of which live under `auth/http/**`, so those three names move together into the protocol subtree in the next step, and `AuthProvider` moves there too, matching the tenancy/secrets pattern of "provider follows its framework-coupled dependencies")
- Modify (move): `src/shared/auth/http/**` → `templates/auth/authentik/protocol/fastapi-router/src/shared/auth/http/*.tmpl`
- Modify (move): `src/shared/auth/provider.py` → `templates/auth/authentik/protocol/fastapi-router/src/shared/auth/provider.py.tmpl` (moved here, not to ordinary content — see above)
- Create: `templates/auth/authentik/fragment.{deps.toml,env,compose-services.yml}.tmpl`
- Create: `templates/auth/authentik/protocol/dishka/fragment.{di-import,di-provide}.py.tmpl` (for `AuthentikProvider` only — verified free of FastAPI imports, but not free of the `dishka` import)
- Create: `templates/auth/authentik/protocol/fastapi-router/fragment.{di-import,di-provide,route-import,route-include}.py.tmpl` (for `AuthProvider` and the auth router)
- Create: `templates/auth/self-hosted/src/shared/auth/{self_hosted_context,self_hosted_settings}.py.tmpl` (new adapter, framework-agnostic) and `templates/auth/self-hosted/protocol/fastapi-router/src/shared/auth/http/dependencies.py.tmpl` (imports `fastapi` directly, so it is protocol-scoped, not ordinary content)
- Modify (move): `src/secrets/{domain,application}/**` → `templates/secrets/openbao/src/secrets/{domain,application}/*.tmpl` (ordinary)
- Modify (move): `src/secrets/infrastructure/adapters/outbound/openbao/provider.py` → `templates/secrets/openbao/protocol/dishka/src/secrets/infrastructure/adapters/outbound/openbao/provider.py.tmpl` (`OpenBAOProvider` imports `dishka` at module level — same carve-out as `DbProvider`/`AuthentikProvider` above)
- Modify (move): `src/secrets/infrastructure/adapters/outbound/openbao/**` (minus `provider.py`) → `templates/secrets/openbao/src/secrets/infrastructure/adapters/outbound/openbao/*.tmpl` (ordinary — verified free of FastAPI/dishka imports)
- Modify (move): `src/secrets/infrastructure/provider.py`, `infrastructure/adapters/inbound/http/**` → `templates/secrets/openbao/protocol/fastapi-router/src/secrets/{infrastructure/provider.py,infrastructure/adapters/inbound/http/**}.tmpl` (`SecretProvider` imports its own HTTP presenters, so it moves with them, same reasoning as `AuthProvider`/tenancy's provider)
- Create: `templates/secrets/openbao/fragment.{deps.toml,env,compose-services.yml,compose-volumes.yml}.tmpl`
- Create: `templates/secrets/openbao/protocol/dishka/fragment.{di-import,di-provide}.py.tmpl` (for `OpenBAOProvider` only)
- Create: `templates/secrets/openbao/protocol/fastapi-router/fragment.{di-import,di-provide,route-import,route-include}.py.tmpl` (for `SecretProvider` and the secrets router)
- Create: `templates/secrets/openbao/contrib/fastapi-exceptions/fragment.{exception-import,infrastructure-exception-map-entry}.py.tmpl` (for OpenBao's own three exceptions — `OpenBaoError`/`OpenBaoSecretNotFoundError`/`OpenBaoPermissionDeniedError` — an exception-map contribution is a fragment for the `fastapi-exceptions` protocol specifically, not a `fastapi-router` file, so it belongs in `contrib/fastapi-exceptions/` the same as `auth/authentik`'s pair below, not `protocol/fastapi-router/`; both protocols happen to be declared together by every framework in this revision, which is exactly why an earlier draft of this task placed it under the wrong one without anything failing)
- Create: `templates/auth/authentik/contrib/fastapi-exceptions/fragment.{exception-import,infrastructure-exception-map-entry}.py.tmpl` (for `AuthError`/`AuthentikUnavailableError` — the real `exception_map.py` lists these alongside OpenBao's, but they belong to the `auth` axis, not `secrets`; verified against `src/shared/auth/exceptions.py` and `src/shared/authentik/exceptions.py`)
- Create: `templates/secrets/none/.gitkeep`

**Interfaces:** the split point in every case is verified, not assumed —
and now split three ways, not two, per round-6 critic Critical #1:
`AuthentikProvider` and `OpenBAOProvider` (outbound-only, but still
`dishka`-importing) go to `protocol/dishka/` and render only for
FastAPI/Flask/Litestar, same as `db/sqlalchemy-postgres`'s `DbProvider`
(Task 19) — **not** `contrib/dishka/` as an earlier draft of this task
had them, and **not** ordinary content either, since ordinary content
would still ship a `dishka`-importing module into Django/Robyn projects
that never install `dishka`. No dedicated dependency fragment is needed
for the same reason as Task 19: `dishka>=1.10.1` is already contributed
unconditionally by every framework that declares the `dishka` protocol.
`AuthProvider` and `SecretProvider` (both import their own inbound
HTTP presenters, on top of `dishka`) go to `protocol/fastapi-router/`
alongside the routes/presenters they depend on, and are **not** available
to Flask/Litestar in this revision — consistent with this revision's
stated scope boundary (Global Constraints), and the reason a
Flask/Litestar project still gets full DB/Auth-verification/
Secrets-storage DI wiring (the outbound halves) but not
tenancy/secrets/auth's own HTTP endpoints.

- [ ] **Step 1: Move the Authentik client/models (ordinary, no FastAPI coupling) — `provider.py` carved out separately**

```bash
mkdir -p templates/auth/authentik/src/shared
git mv src/shared/authentik templates/auth/authentik/src/shared/authentik
mkdir -p templates/auth/authentik/protocol/dishka/src/shared/authentik
git mv templates/auth/authentik/src/shared/authentik/provider.py templates/auth/authentik/protocol/dishka/src/shared/authentik/provider.py
mkdir -p templates/auth/authentik/src/shared/auth
git mv src/shared/auth/client.py templates/auth/authentik/src/shared/auth/client.py
git mv src/shared/auth/exceptions.py templates/auth/authentik/src/shared/auth/exceptions.py
```

- [ ] **Step 2: Move `auth/http/**` and `auth/provider.py` into the FastAPI-router protocol subtree**

```bash
mkdir -p templates/auth/authentik/protocol/fastapi-router/src/shared/auth
git mv src/shared/auth/http templates/auth/authentik/protocol/fastapi-router/src/shared/auth/http
git mv src/shared/auth/provider.py templates/auth/authentik/protocol/fastapi-router/src/shared/auth/provider.py
find templates/auth/authentik -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 3: Write the self-hosted adapter (new)**

```python
# templates/auth/self-hosted/src/shared/auth/self_hosted_context.py.tmpl
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class SelfHostedAuthContext:
    sub: str
    org_slug: str = ''
    roles: list[str] = field(default_factory=list)
    grants: list[str] = field(default_factory=list)
```

```python
# templates/auth/self-hosted/src/shared/auth/self_hosted_settings.py.tmpl
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class SelfHostedAuthSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='AUTH_')
    secret_key: str


@lru_cache
def get_self_hosted_auth_settings() -> SelfHostedAuthSettings:
    return SelfHostedAuthSettings()
```

```python
# templates/auth/self-hosted/protocol/fastapi-router/src/shared/auth/http/dependencies.py.tmpl
from typing import Annotated

import jwt
from fastapi import Header, HTTPException, status

from src.shared.auth.self_hosted_context import SelfHostedAuthContext
from src.shared.auth.self_hosted_settings import get_self_hosted_auth_settings


def authenticate_request(authorization: Annotated[str, Header()]) -> SelfHostedAuthContext:
    settings = get_self_hosted_auth_settings()
    if not authorization.startswith('Bearer '):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Missing bearer token')
    token = authorization.removeprefix('Bearer ')
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=['HS256'])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid token') from exc
    return SelfHostedAuthContext(
        sub=claims['sub'], org_slug=claims.get('org', ''),
        roles=claims.get('roles', []), grants=claims.get('grants', []),
    )
```

This file imports `fastapi` directly, so — unlike the Rev 3 draft, which
kept it as ordinary content and shipped it into every framework — it
moves to `protocol/fastapi-router/`, the same rule already applied to
every other framework-coupled file in this task. `SelfHostedAuthContext`
and `SelfHostedAuthSettings` (no framework import) stay ordinary. The
practical effect: a Flask/Litestar project with `auth=self-hosted` gets
the context/settings types but no `authenticate_request` dependency in
this iteration, consistent with this revision's stated scope boundary
that non-FastAPI frameworks don't get kernel-axis HTTP wiring yet — and
now that boundary is enforced by file placement instead of contradicted
by it.

- [ ] **Step 4: Write auth fragments**

```toml
# templates/auth/authentik/fragment.deps.toml.tmpl
  "PyJWT[crypto]==2.10.1",
  "httpx==0.28.1",
```

```bash
# templates/auth/authentik/fragment.env.tmpl
AUTHENTIK_URL=http://authentik-server:9000
AUTHENTIK_CLIENT_ID={{.ProjectName}}
AUTHENTIK_CLIENT_SECRET=change-me
AUTHENTIK_SERVICE_TOKEN=change-me
AUTHENTIK_FLOW_SLUG=default-authentication-flow
```

```yaml
# templates/auth/authentik/fragment.compose-services.yml.tmpl
  authentik-server:
    image: ghcr.io/goauthentik/server:2024.12
    command: server
    environment:
      AUTHENTIK_SECRET_KEY: ${AUTHENTIK_SECRET_KEY}
      AUTHENTIK_BOOTSTRAP_PASSWORD: ${AUTHENTIK_BOOTSTRAP_PASSWORD}
      AUTHENTIK_BOOTSTRAP_EMAIL: ${AUTHENTIK_BOOTSTRAP_EMAIL}
      AUTHENTIK_BOOTSTRAP_TOKEN: ${AUTHENTIK_BOOTSTRAP_TOKEN}
    ports:
      - "9000:9000"
```

```python
# templates/auth/authentik/protocol/dishka/fragment.di-import.py.tmpl
from src.shared.authentik.provider import AuthentikProvider
```

```python
# templates/auth/authentik/protocol/dishka/fragment.di-provide.py.tmpl
        AuthentikProvider(),
```

```python
# templates/auth/authentik/protocol/fastapi-router/fragment.di-import.py.tmpl
from src.shared.auth.provider import AuthProvider
```

```python
# templates/auth/authentik/protocol/fastapi-router/fragment.di-provide.py.tmpl
        AuthProvider(),
```

```python
# templates/auth/authentik/protocol/fastapi-router/fragment.route-import.py.tmpl
from src.shared.auth.http.router import router as auth_router
```

```python
# templates/auth/authentik/protocol/fastapi-router/fragment.route-include.py.tmpl
v1_router.include_router(auth_router)
```

```toml
# templates/auth/self-hosted/fragment.deps.toml.tmpl
  "PyJWT[crypto]==2.10.1",
```

```bash
# templates/auth/self-hosted/fragment.env.tmpl
AUTH_SECRET_KEY=change-me-long-random
```

- [ ] **Step 5: Move secrets, split three ways — outbound-ordinary / outbound-provider (dishka) / inbound-provider (fastapi-router)**

```bash
mkdir -p templates/secrets/openbao/src/secrets/infrastructure/adapters/outbound
git mv src/secrets/domain templates/secrets/openbao/src/secrets/domain
git mv src/secrets/application templates/secrets/openbao/src/secrets/application
git mv src/secrets/infrastructure/adapters/outbound/openbao templates/secrets/openbao/src/secrets/infrastructure/adapters/outbound/openbao

mkdir -p templates/secrets/openbao/protocol/dishka/src/secrets/infrastructure/adapters/outbound/openbao
git mv templates/secrets/openbao/src/secrets/infrastructure/adapters/outbound/openbao/provider.py templates/secrets/openbao/protocol/dishka/src/secrets/infrastructure/adapters/outbound/openbao/provider.py

mkdir -p templates/secrets/openbao/protocol/fastapi-router/src/secrets/infrastructure
git mv src/secrets/infrastructure/provider.py templates/secrets/openbao/protocol/fastapi-router/src/secrets/infrastructure/provider.py
git mv src/secrets/infrastructure/adapters/inbound templates/secrets/openbao/protocol/fastapi-router/src/secrets/infrastructure/adapters/inbound

find templates/secrets/openbao -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
mkdir -p templates/secrets/none && touch templates/secrets/none/.gitkeep
```

- [ ] **Step 6: Write secrets fragments**

```toml
# templates/secrets/openbao/fragment.deps.toml.tmpl
  "hvac==2.3.0",
  "requests>=2.32",
```

(`error_translation.py` imports `requests.exceptions` directly, not just
through `hvac`'s own transitive dependency on it — pin it explicitly
rather than relying on whatever version `hvac==2.3.0` happens to pull
in, matching how the original `pyproject.toml` already listed both.)

```yaml
# templates/secrets/openbao/fragment.compose-services.yml.tmpl
  openbao:
    image: docker.io/openbao/openbao:2.0.0
    entrypoint: ["/bin/sh", "-lc"]
    command:
      - "bao server -dev -dev-root-token-id=$${OPENBAO_TOKEN:-dev-root-token} -dev-listen-address=0.0.0.0:8200"
    cap_add:
      - IPC_LOCK
    ports:
      - "8200:8200"
    volumes:
      - openbao_data:/openbao/file
```

```yaml
# templates/secrets/openbao/fragment.compose-volumes.yml.tmpl
  openbao_data:
```

```bash
# templates/secrets/openbao/fragment.env.tmpl
OPENBAO_ADDR=http://openbao:8200
OPENBAO_TOKEN=dev-root-token
```

```python
# templates/secrets/openbao/protocol/dishka/fragment.di-import.py.tmpl
from src.secrets.infrastructure.adapters.outbound.openbao.provider import OpenBAOProvider
```

```python
# templates/secrets/openbao/protocol/dishka/fragment.di-provide.py.tmpl
        OpenBAOProvider(),
```

```python
# templates/secrets/openbao/protocol/fastapi-router/fragment.di-import.py.tmpl
from src.secrets.infrastructure.provider import SecretProvider
```

```python
# templates/secrets/openbao/protocol/fastapi-router/fragment.di-provide.py.tmpl
        SecretProvider(),
```

```python
# templates/secrets/openbao/protocol/fastapi-router/fragment.route-import.py.tmpl
from src.secrets.infrastructure.adapters.inbound.http.router import router as secrets_router
```

```python
# templates/secrets/openbao/protocol/fastapi-router/fragment.route-include.py.tmpl
v1_router.include_router(secrets_router)
```

```python
# templates/secrets/openbao/contrib/fastapi-exceptions/fragment.exception-import.py.tmpl
from src.secrets.infrastructure.adapters.outbound.openbao.exceptions import (
    OpenBaoError,
    OpenBaoPermissionDeniedError,
    OpenBaoSecretNotFoundError,
)
```

```python
# templates/secrets/openbao/contrib/fastapi-exceptions/fragment.infrastructure-exception-map-entry.py.tmpl
    OpenBaoError: status.HTTP_503_SERVICE_UNAVAILABLE,
    OpenBaoSecretNotFoundError: status.HTTP_404_NOT_FOUND,
    OpenBaoPermissionDeniedError: status.HTTP_403_FORBIDDEN,
```

`AuthError` (`src/shared/auth/exceptions.py`) and
`AuthentikUnavailableError` (`src/shared/authentik/exceptions.py`) are
**not** secrets' exceptions — the real `exception_map.py` groups them
there only incidentally. Both classes are `auth/authentik`'s own
ordinary content (Step 1 above), so their map contribution belongs to
`auth/authentik`, not `secrets/openbao` — placing them in the wrong
axis's fragment would silently drop `AuthError`'s 401 mapping whenever
`--secrets none` is chosen with `--auth authentik`, and would produce an
`ImportError` for any combination that has `secrets=openbao` without
`auth=authentik` (impossible today only because nothing enforces it).
Add instead:

```python
# templates/auth/authentik/contrib/fastapi-exceptions/fragment.exception-import.py.tmpl
from src.shared.auth.exceptions import AuthError
from src.shared.authentik.exceptions import AuthentikUnavailableError
```

```python
# templates/auth/authentik/contrib/fastapi-exceptions/fragment.infrastructure-exception-map-entry.py.tmpl
    AuthError: status.HTTP_401_UNAUTHORIZED,
    AuthentikUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
```

(The real `exception_map.py` also lists `DatabaseError` in
`INFRASTRUCTURE_EXCEPTIONS_TO_STATUS_CODES` — that entry belongs to the
`db` axis, added in Task 19: add
`templates/db/sqlalchemy-postgres/contrib/fastapi-exceptions/fragment.exception-import.py.tmpl`
containing `from src.shared.db.exceptions import DatabaseError` and
`fragment.infrastructure-exception-map-entry.py.tmpl` containing
`    DatabaseError: status.HTTP_503_SERVICE_UNAVAILABLE,` — do this now
as part of this task, since it is the same pattern and was only
discovered while transcribing the real `exception_map.py` for Task 18.
Note this uses `contrib/fastapi-exceptions/`, not
`protocol/fastapi-router/` — an exception-map contribution is a fragment,
not a framework-specific file, so it belongs in the fragment tree
regardless of whether the axis also happens to have a `protocol/`
subtree for other reasons.)

- [ ] **Step 7: Run the full engine test suite, then commit**

```bash
go test ./...
git add templates/auth templates/secrets templates/db/sqlalchemy-postgres
git commit -m "Split auth/secrets by verified FastAPI coupling; add self-hosted adapter; add db's exception fragment"
```

---

### Task 23: `temporal/on`/`temporal/off` — real ported code, shared dishka fragment

**Files:**
- Modify (move): `src/shared/temporal/{__init__,temporal_settings}.py` → `templates/temporal/on/src/shared/temporal/*.tmpl` (ordinary — no `dishka` import)
- Modify (move): `src/shared/temporal/provider.py` → `templates/temporal/on/protocol/dishka/src/shared/temporal/provider.py.tmpl` (`TemporalProvider` imports `dishka` at module level — same carve-out as `DbProvider`/`AuthentikProvider`/`OpenBAOProvider`, round-6 critic Critical #1; `temporal/on` can be active with `framework=django`/`robyn` per `TestActiveAxes_TenancyOffTemporalOn`, Task 4, so this file cannot be ordinary content)
- Create: `templates/temporal/on/fragment.{deps.toml,env}.tmpl`
- Create: `templates/temporal/on/protocol/dishka/fragment.{di-import,di-provide}.py.tmpl`
- Create: `templates/temporal/off/.gitkeep`

- [ ] **Step 1: Move, write fragments, verify, commit**

```bash
mkdir -p templates/temporal/on/src/shared/temporal
git mv src/shared/temporal/__init__.py templates/temporal/on/src/shared/temporal/__init__.py
git mv src/shared/temporal/temporal_settings.py templates/temporal/on/src/shared/temporal/temporal_settings.py
mkdir -p templates/temporal/on/protocol/dishka/src/shared/temporal
git mv src/shared/temporal/provider.py templates/temporal/on/protocol/dishka/src/shared/temporal/provider.py
find templates/temporal/on -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
mkdir -p templates/temporal/off && touch templates/temporal/off/.gitkeep
```

```toml
# templates/temporal/on/fragment.deps.toml.tmpl
  "temporalio==1.7.1",
```

```bash
# templates/temporal/on/fragment.env.tmpl
TEMPORAL_ENABLED=true
TEMPORAL_HOST=temporal:7233
TEMPORAL_NAMESPACE=default
```

```python
# templates/temporal/on/protocol/dishka/fragment.di-import.py.tmpl
from src.shared.temporal.provider import TemporalProvider
```

```python
# templates/temporal/on/protocol/dishka/fragment.di-provide.py.tmpl
        TemporalProvider(),
```

(No dedicated `dishka` dependency fragment is needed here either, same
reasoning as Task 19/22: `provider.py` only renders when the active
framework declares the `dishka` protocol, and every framework that does
— fastapi/flask/litestar — already contributes `dishka>=1.10.1`
unconditionally from its own `fragment.deps.toml.tmpl`.)

```bash
go test ./...
git add templates/temporal
git commit -m "Port src/shared/temporal into temporal/on with a shared dishka fragment"
```

---

### Task 24: `team` demo entity — enforced `tenancy=true`+`auth=authentik` requirement, corrected imports, `modpath` rewrite

**Files:**
- Modify (move): `src/team/{domain,application}/**` → `templates/entities/team/{domain,application}/*.tmpl`
- Modify (move): `src/team/infrastructure/**` (including its Authentik-specific outbound adapters) → `templates/framework/fastapi/entity-inbound/team/infrastructure/*.tmpl`
- Create: `templates/framework/fastapi/entity-inbound/team/fragment.{di-import,di-provide,route-import,route-include}.py.tmpl`
- Create: `templates/entities/_scaffold/domain/{exceptions,policies}.py.tmpl`
- Create: `templates/framework/fastapi/entity-inbound/_scaffold/infrastructure/provider.py.tmpl`
- Create: `templates/entities/_use_case_scaffold/application/{{.UseCaseName}}/{dto,use_case}.py.tmpl`
- Create: `templates/framework/fastapi/entity-inbound/_use_case_scaffold/infrastructure/{{.UseCaseName}}/{route,presenter,web_models}.py.tmpl`
- Modify: `internal/compat/compat.go` — add `EntityRequirements`

**Interfaces:**
- **Corrects the previous revision's regression**: the generic
  `_scaffold`'s domain exceptions template imports `DomainError` from
  `src.shared_kernel.exceptions` — verified in this revision by reading
  the live file (`DomainError` lives in `shared_kernel/exceptions.py`,
  moved to `core` by Task 17; `src/shared/exceptions.py` holds only
  `InfrastructureError` and is the wrong import). The previous revision's
  Task 24 "corrected" this to the wrong module; this revision reverts to
  the original, correct import.
- **`team` genuinely requires `tenancy=true` and `auth=authentik`** —
  verified by reading the live files: `team/domain` and `team/application`
  import `TenantContext`/`TenantRole` from `shared_kernel.value_object`
  and `TenantRolePolicy` from `shared_kernel.policies` (both moved to
  `tenancy/on` by Task 21, not `core`), and `team/infrastructure`'s
  outbound adapters call Authentik's groups/users API directly (not
  through a generic auth port — Authentik in this codebase is also the
  user/group management system, not just a JWT verifier). This is a real
  domain fit constraint, not a coupling bug: `team` models
  org-scoped membership, which does not exist without tenancy. `internal/compat`
  gains an `EntityRequirements` table so this is enforced the same way
  DB/layout compatibility already is, rather than either (a) silently
  breaking, or (b) forcing an artificial decoupling onto a demo entity
  whose entire purpose is multitenant team management. A **freshly added**
  entity via `add-entity` has no such requirement by default — the
  generic `_scaffold` stays adapter-agnostic via `core`'s `AuthContext`.
- Produces: `RenderEntityNamed(fsys, "_use_case_scaffold", entityName, useCaseName, ...)` exercising Task 8's path-templating fix for the first time with real content.

- [ ] **Step 1: Add the entity-requirements compat constraint — with `SupportedFrameworks` included from the start (no signature churn later)**

```go
// internal/compat/compat.go — add
type EntityRequirement struct {
	RequiresTenancy     bool
	RequiresAuthAdapter string   // empty = no constraint
	SupportedFrameworks []string // empty = all frameworks
}

var EntityRequirements = map[string]EntityRequirement{
	"team": {RequiresTenancy: true, RequiresAuthAdapter: "authentik", SupportedFrameworks: []string{"fastapi"}},
}

func ValidateEntities(entities []string, tenancy bool, authAdapter, framework string) error {
	for _, e := range entities {
		req, ok := EntityRequirements[e]
		if !ok {
			continue
		}
		if req.RequiresTenancy && !tenancy {
			return fmt.Errorf("entity %q requires tenancy=true", e)
		}
		if req.RequiresAuthAdapter != "" && authAdapter != req.RequiresAuthAdapter {
			return fmt.Errorf("entity %q requires auth adapter %q, got %q", e, req.RequiresAuthAdapter, authAdapter)
		}
		if len(req.SupportedFrameworks) > 0 && !contains(req.SupportedFrameworks, framework) {
			return fmt.Errorf("entity %q is only available for frameworks %v, got %q", e, req.SupportedFrameworks, framework)
		}
	}
	return nil
}
```

`team`'s `SupportedFrameworks: []string{"fastapi"}` reflects that its
infrastructure layer only exists under
`templates/framework/fastapi/entity-inbound/team/` in this revision
(Step 3 below) — selecting it with any other framework would otherwise
fail with a confusing "entity template root not found" instead of a
clear compat error.

Add `internal/compat/compat_test.go` cases:

```go
func TestValidateEntities_TeamRequiresTenancyAndAuthentik(t *testing.T) {
	if err := ValidateEntities([]string{"team"}, false, "authentik", "fastapi"); err == nil {
		t.Fatalf("expected error: team requires tenancy=true")
	}
	if err := ValidateEntities([]string{"team"}, true, "self-hosted", "fastapi"); err == nil {
		t.Fatalf("expected error: team requires auth=authentik")
	}
	if err := ValidateEntities([]string{"team"}, true, "authentik", "flask"); err == nil {
		t.Fatalf("expected error: team is fastapi-only in this revision")
	}
	if err := ValidateEntities([]string{"team"}, true, "authentik", "fastapi"); err != nil {
		t.Fatalf("expected no error, got %v", err)
	}
}
```

**Wire this into all five places a `BuildContext`/manifest-derived
entity list gets validated** — listed explicitly here (not deferred to
"one-line addition" prose) because a missed call site is exactly what
the third review round found:

1. `wizard.ParseFlags` (Task 15) — alongside its existing
   `compat.Validate`/`compat.ValidateTenancyConsistency` calls, add
   `if err := compat.ValidateEntities(entities, *tenancy, *auth, *framework); err != nil { return engine.BuildContext{}, "", err }`
   (after `entities` is parsed from `*entitiesCSV`).
2. `wizard.LoadConfig` (Task 12) — add the same call using `cfg.Entities, cfg.Tenancy, cfg.AuthAdapter, cfg.Framework`.
3. `wizard.RunInteractive` (Task 14) — the question is already suppressed
   by construction (Task 14's `if tenancy && auth == "authentik" && framework == "fastapi"`
   guard), which is the stronger fix per spec §10, so this call is
   defense-in-depth rather than load-bearing. Add it now, in this task,
   not in Task 14 (which predates `ValidateEntities` and cannot compile
   against it) — immediately before `RunInteractive`'s existing
   `compat.ValidateTenancyConsistency` call, in case a future edit adds
   another entity with different suppression logic that gets it wrong:
   `if err := compat.ValidateEntities(bc.Entities, bc.Tenancy, bc.AuthAdapter, bc.Framework); err != nil { return engine.BuildContext{}, "", err }`.
4. `engine.Generate` (Task 10) — alongside its existing
   `compat.ValidateTenancyConsistency` call, add
   `if err := compat.ValidateEntities(bc.Entities, bc.Tenancy, bc.AuthAdapter, bc.Framework); err != nil { return err }`.
5. `wizard.AddEntity` (Task 27) — the fifth call site, easy to miss
   because it is introduced three tasks later: before rendering anything,
   add
   `if err := compat.ValidateEntities(append(append([]string{}, m.Entities...), entityName), m.Tenancy, m.AuthAdapter, m.Framework); err != nil { return err }`.

Add a regression test at each of the five sites confirming an invalid
`--entities team --tenancy=false` (or the `add-entity` equivalent) is
rejected before any file is written.

- [ ] **Step 2: Move `team`'s framework-agnostic layers**

```bash
mkdir -p templates/entities/team
git mv src/team/domain templates/entities/team/domain
git mv src/team/application templates/entities/team/application
find templates/entities/team -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 3: Move `team`'s FastAPI/Authentik-specific inbound+outbound+provider layer**

```bash
mkdir -p templates/framework/fastapi/entity-inbound/team/infrastructure
git mv src/team/infrastructure/adapters templates/framework/fastapi/entity-inbound/team/infrastructure/adapters
git mv src/team/infrastructure/provider.py templates/framework/fastapi/entity-inbound/team/infrastructure/provider.py
find templates/framework/fastapi/entity-inbound/team -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 4: Enumerate and rewrite every cross-layer import with `modpath`**

```bash
grep -rn "from src.team" templates/entities/team templates/framework/fastapi/entity-inbound/team
```

For each hit, replace the literal `from src.team.<layer>.<dotted path>
import X` with `from {{modpath .EntityName "<layer>" "<dotted path>"}}
import X`. `TenantContext`/`TenantRole`/`TenantRolePolicy` imports (from
`src.shared_kernel.*`) stay literal — they are guaranteed present because
of Step 1's enforced requirement, and `shared_kernel` is not
layout-relocated (only entities are, per spec §14).

- [ ] **Step 5: Write team's composition fragments**

```python
# templates/framework/fastapi/entity-inbound/team/fragment.di-import.py.tmpl
from {{modpath .EntityName "infrastructure" "provider"}} import {{.EntityClassName}}Provider
```

```python
# templates/framework/fastapi/entity-inbound/team/fragment.di-provide.py.tmpl
        {{.EntityClassName}}Provider(),
```

```python
# templates/framework/fastapi/entity-inbound/team/fragment.route-import.py.tmpl
from {{modpath .EntityName "infrastructure" "adapters.inbound.http.router"}} import router as {{.EntityName}}_router
```

```python
# templates/framework/fastapi/entity-inbound/team/fragment.route-include.py.tmpl
v1_router.include_router({{.EntityName}}_router)
```

- [ ] **Step 6: Write the generic `_scaffold`, with the corrected `DomainError` import**

```python
# templates/entities/_scaffold/domain/exceptions.py.tmpl
from src.shared_kernel.exceptions import DomainError


class {{.EntityClassName}}Error(DomainError):
    """Base domain error for `{{.EntityName}}`."""

    detail = '{{.EntityClassName}} error'
```

```python
# templates/entities/_scaffold/domain/policies.py.tmpl
"""Business rules (invariants) for the `{{.EntityName}}` domain.

Not form/type validation (lives at the HTTP boundary). "Can this actor do
this" / "does this violate an invariant" checks only.
"""
```

```python
# templates/framework/fastapi/entity-inbound/_scaffold/infrastructure/provider.py.tmpl
from dishka import Provider, Scope


class {{.EntityClassName}}Provider(Provider):
    scope = Scope.REQUEST
```

Without composition fragments, a freshly-scaffolded entity's `Provider`
would never be registered by `add-entity`'s regeneration step (Task 27,
spec §15.4) — add them now, alongside the provider template above:

```python
# templates/framework/fastapi/entity-inbound/_scaffold/fragment.di-import.py.tmpl
from {{modpath .EntityName "infrastructure" "provider"}} import {{.EntityClassName}}Provider
```

```python
# templates/framework/fastapi/entity-inbound/_scaffold/fragment.di-provide.py.tmpl
        {{.EntityClassName}}Provider(),
```

(Task 29's Flask `_scaffold` needs the equivalent
`fragment.blueprint-import`/`fragment.blueprint-register` pair — already
planned there — plus this same `di-import`/`di-provide` pair, since Flask
also declares the `dishka` protocol; add it when Task 29 is executed.
Litestar/Django/Robyn's `_scaffold`s need their own protocol's
equivalent fragments too, so that `add-entity` actually registers
anything for those frameworks — without this, spec §14.6's regeneration
has no contributor for a freshly-added entity on any framework besides
FastAPI, and `Assemble` will simply produce an empty marker there, which
is syntactically valid (per the `pass`-guard rule) but silently
unregistered. Track this explicitly in each of Tasks 29-32 rather than
assuming Task 24's FastAPI fragments are enough.)

- [ ] **Step 7: Write the `--use-case` vertical-slice scaffold, exercising Task 8's templated leaf directory**

```python
# templates/entities/_use_case_scaffold/application/{{.UseCaseName}}/dto.py.tmpl
from dataclasses import dataclass

from src.shared.auth_context import AuthContext


@dataclass(frozen=True, slots=True)
class {{.UseCaseClassName}}InputDTO:
    org_slug: str
    auth_context: AuthContext


@dataclass(frozen=True, slots=True)
class {{.UseCaseClassName}}OutputDTO:
    pass
```

(Uses `core`'s `AuthContext` structural Protocol, not `tenancy/on`'s
concrete `TenantContext` — `_use_case_scaffold` is reached by
`add-entity --use-case` on *any* generated project, tenant or not, so it
must stay adapter-agnostic exactly like `_scaffold` above. An earlier
draft of this step hardcoded `TenantContext` here with the justification
that "the manifest already records tenancy=true/auth=authentik by the
time `add-entity` runs" — that reasoning is a non-sequitur: nothing in
this template branches on `.Tenancy`, so the same hardcoded import is
rendered unconditionally for a `Tenancy: false, AuthAdapter: self-hosted`
project too, where `src.shared_kernel.value_object` does not exist
because `tenancy/off` ships no such module — an immediate `ImportError`
on the very first `add-entity --use-case` run on a non-tenant project,
with no test in this plan exercising that path until Step 8 below adds
one.)

```python
# templates/entities/_use_case_scaffold/application/{{.UseCaseName}}/use_case.py.tmpl
from {{modpath .EntityName "application" (print .UseCaseName ".dto")}} import (
    {{.UseCaseClassName}}InputDTO,
    {{.UseCaseClassName}}OutputDTO,
)


class {{.UseCaseClassName}}UseCase:
    async def execute(self, input_dto: {{.UseCaseClassName}}InputDTO) -> {{.UseCaseClassName}}OutputDTO:
        raise NotImplementedError
```

(`print .UseCaseName ".dto"` is Go template shorthand for string
concatenation via the built-in `print` function — verify this renders as
`create_invoice.dto` during Task 8's own tests before relying on it here;
if `text/template`'s `print` inserts a space, use `printf "%s.dto"
.UseCaseName` instead, which is unambiguous.)

```python
# templates/framework/fastapi/entity-inbound/_use_case_scaffold/infrastructure/{{.UseCaseName}}/route.py.tmpl
from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Depends

from src.shared.auth.http.dependencies import authenticate_request
from src.shared.auth_context import AuthContext
from {{modpath .EntityName "application" (printf "%s.use_case" .UseCaseName)}} import {{.UseCaseClassName}}UseCase

router = APIRouter()


@router.post('/')
@inject
async def {{.UseCaseName}}(
    slug: str,
    auth_context: Annotated[AuthContext, Depends(authenticate_request)],
    use_case: FromDishka[{{.UseCaseClassName}}UseCase],
) -> None:
    raise NotImplementedError
```

(`src.shared.auth.http.dependencies.authenticate_request` lives at this
same module path for both `auth/authentik` and `auth/self-hosted` —
verified against Task 22 Steps 2-3, each ships its own
`protocol/fastapi-router/src/shared/auth/http/dependencies.py.tmpl` at
the identical path, returning `TenantContext`/`SelfHostedAuthContext`
respectively. Both satisfy `AuthContext` structurally — see Task 17 Step
4 — so `FastAPI`'s `Depends(authenticate_request)` type-checks against
`AuthContext` regardless of which auth adapter is active, and the route
never imports a concrete context class.)

- [ ] **Step 8: Write a failing test proving `_use_case_scaffold` stays adapter-agnostic on a non-tenant project**

Add `"io/fs"` and `"strings"` to `internal/wizard/addentity_test.go`'s
import block (alongside the existing `"os"`, `"path/filepath"`, etc. from
Task 27 Step 1) — both are new imports this test needs that no earlier
test in the file uses.

Round-6 critic Critical #4 found two bugs in an earlier draft of this
exact test: it called `engine.Generate(templates.FS, bc, target)` with
`target := t.TempDir()` — but `t.TempDir()` creates the directory, and
`Generate` (Task 10) opens with `if _, err := os.Stat(targetDir); err ==
nil { return fmt.Errorf("target directory %s already exists", …) }`,
which `TestGenerate_TargetAlreadyExists_Errors` (Task 10) asserts
directly. The test as drafted could never get past its own first
`Generate` call. It also never called `RegisterFastAPIComposition`,
unlike every other test in this file that exercises `Generate`/`AddEntity`
— since `CompositionTemplateFiles` is a package-level global, the test's
outcome would have silently depended on Go's test execution order within
the package (passing vacuously, producing no `providers.py` at all, if
some other test happened to run first and register it). Both are fixed
below: `target` is a not-yet-existing subdirectory of a fresh temp dir,
and `RegisterFastAPIComposition` is the test's first statement.

```go
// internal/wizard/addentity_test.go — add
func TestAddEntity_UseCaseScaffold_NonTenantProjectHasNoTenantContext(t *testing.T) {
	if err := engine.RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	target := filepath.Join(t.TempDir(), "demo")
	bc := engine.BuildContext{
		ProjectName: "demo", Framework: "fastapi", DB: "sqlalchemy-postgres",
		AuthAdapter: "self-hosted", SecretsAdapter: "none", Layout: "feature-first",
		Tenancy: false,
	}
	if err := engine.Generate(templates.FS, bc, target); err != nil {
		t.Fatalf("Generate: %v", err)
	}
	if err := AddEntity(templates.FS, target, "invoice", AddEntityOptions{UseCase: "create_invoice"}); err != nil {
		t.Fatalf("AddEntity: %v", err)
	}
	err := filepath.WalkDir(target, func(path string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		content, readErr := os.ReadFile(path)
		if readErr != nil {
			return readErr
		}
		if strings.Contains(string(content), "TenantContext") {
			t.Errorf("%s: found TenantContext in a Tenancy:false project", path)
		}
		return nil
	})
	if err != nil {
		t.Fatalf("walk: %v", err)
	}
}
```

Run: `go test ./internal/wizard/... -run TestAddEntity_UseCaseScaffold` —
expect FAIL against the pre-fix templates (`ImportError`-equivalent:
`Generate`/`AddEntity` would still succeed structurally since rendering
never fails on an import that doesn't resolve until Python runs it, but
the `TenantContext` substring check catches exactly what a real `python
-c "import ..."` would have failed on) before Step 6/7's fix above, PASS
after it — this test must be added in the same commit as the Step 6/7
fix, not deferred, since the fix and its regression test belong together.

- [ ] **Step 9: Remove the now-fully-ported `src/` tree and the retired standalone generator script, run the full engine test suite, then commit**

By this point every real `src/**` file this plan ports has moved into
`templates/**` across Tasks 17-24 — what's left in `src/` is empty
`__init__.py` stubs (spec §14.4 derives these, so they are never ported)
and empty directories `git mv` left behind. Round-6 critic Minor finding:
an earlier draft of this plan never removed them, so the repository would
carry a dead, misleading `src/` tree alongside `templates/` indefinitely.
Per spec §4/§8, `generator/new_context.py` (the standalone script this
whole plan replaces) is retired here too:

```bash
find src -type f | grep -v '__init__.py$' && echo "STOP: non-__init__.py files remain in src/ — a Tasks 17-24 port was missed, do not delete" && exit 1
git rm -r src generator/new_context.py
```

(The `find`/`grep` guard is deliberate: if it prints anything, some file
was never ported to `templates/` and deleting `src/` now would lose it —
fix the missing port instead of deleting.)

```bash
go test ./...
git add templates/entities templates/framework/fastapi/entity-inbound internal/compat/compat.go internal/compat/compat_test.go internal/wizard internal/engine/pipeline.go
git commit -m "Add team demo entity with enforced tenancy+authentik requirement; revert DomainError import to the correct module; add adapter-agnostic use-case scaffold; remove the now-fully-ported src/ tree and retire generator/new_context.py"
```

(`git rm -r src generator/new_context.py` above already stages the
deletions — nothing further to `git add` for them.)

---

### Task 25: Real Python import/boot smoke test — copies fixtures to scratch space first

**Files:**
- Create: `internal/engine/smoke_test.go`
- Create: `scripts/smoke_check.sh`

**Interfaces:** fixes the previous revision's fixture-pollution defect
(`smoke_check.sh` used to install a venv directly inside the (possibly
committed) project directory it was checking), and its blind-spot defect
(round 5 review, both critic and architect independently): importing
only `src.shared.web.main` exercises just the modules on that file's own
import chain, so a module that nothing on that chain reaches — e.g. the
real, `temporalio`-dependent adapter class the `{{if .Temporal}}` branch
of `TenancyProvider` does *not* select at generation time — is never
imported and a broken module-level statement or import inside it (the
`_temporal_settings = get_temporal_settings()` bug fixed in Task 21 Step
3, or the hardcoded `TenantContext` import fixed in Task 24 Step 7) can
pass this check while still being broken. Fixed by importing every
module under `src/` via `pkgutil.walk_packages`, not just `main`.

**Scope boundary, stated explicitly so it is not re-flagged in a future
round:** this step does **not** invoke `_lifespan` (`src/shared/web/application.py`).
`_lifespan` performs real I/O — `application_root_provider.get(AsyncEngine)`
then `init_models(engine)` issue DDL against a live PostgreSQL connection,
and `provision_tenant_zero()` calls out to Authentik/OpenBao — so running
it for real would require the full `docker-compose.yml` stack up in every
CI job that calls this script, including Task 36's `ValidateAllCombinations`
loop, which calls this script once per framework×db×tenancy combination
(over a dozen invocations per run). That is a live-infrastructure
integration test, not a template-rendering smoke test, and is out of
scope for this plan — the defect class this plan chases (an axis's
shipped content assuming another axis is active) manifests entirely at
**import** time in every instance found across all five review rounds,
never inside a function body that only runs after a real DB/Authentik/
OpenBao connection succeeds. A whole-module-import check closes that
class without needing live infra; if a future defect manifests only
inside `_lifespan` itself, that is a signal to add a separate
docker-compose-backed integration job, not to expand this script.

- [ ] **Step 1: Write the smoke-check script**

```bash
#!/usr/bin/env bash
# scripts/smoke_check.sh <project_dir> — copies project_dir to a scratch
# directory before installing a venv into it, so a committed golden
# fixture is never polluted with .venv/ (or, for a freshly-generated
# temp-dir project, this is just belt-and-suspenders).
set -euo pipefail
project_dir="$1"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cp -R "$project_dir/." "$scratch/"
python3 -m venv "$scratch/.venv"
"$scratch/.venv/bin/pip" install -q -e "$scratch"
"$scratch/.venv/bin/python" - <<'PYEOF'
import importlib
import pkgutil
import sys

import src

failures = []
for module_info in pkgutil.walk_packages(
    src.__path__, prefix='src.', onerror=lambda name: failures.append(f'{name}: package import failed')
):
    try:
        importlib.import_module(module_info.name)
    except Exception as exc:  # noqa: BLE001 - report every failure, don't stop at the first
        failures.append(f'{module_info.name}: {exc!r}')

if failures:
    print(f'{len(failures)} module(s) failed to import:', file=sys.stderr)
    for line in failures:
        print(f'  {line}', file=sys.stderr)
    sys.exit(1)

print('all modules under src/ imported cleanly', file=sys.stderr)
PYEOF
```

(Walking every module — not just `src.shared.web.main`'s import chain —
is deliberate: it is the only way to catch a broken import inside a
module that the active `.Temporal`/`.Tenancy`/etc. branch does not
select at generation time, such as the real Temporal adapter module
when `Temporal: false` picks the null adapter instead. `importlib.import_module`
only executes module-level code, never calls any function, so this stays
a pure import-time check with no I/O side effects — safe to run without
any of `docker-compose.yml`'s services up. The `onerror` callback matters
here specifically: without one, `pkgutil.walk_packages` silently drops
any *package* (not module) it fails to import from its iteration —
recursing into `src/tenancy/` at all requires importing
`src/tenancy/__init__.py` first, so a broken `__init__.py` anywhere would
hide that entire subtree's modules from this check instead of failing
it. Every `__init__.py` this plan generates is empty, so the risk is
currently latent, but the callback costs nothing and closes it for any
future entity or axis that puts real code in one.)

```bash
chmod +x scripts/smoke_check.sh
```

- [ ] **Step 2: Write and run the test, then commit**

```go
// internal/engine/smoke_test.go
package engine

import (
	"os"
	"os/exec"
	"path/filepath"
	"testing"

	"projectgen/templates"
)

func TestSmoke_ReferenceProfile_ImportsCleanly(t *testing.T) {
	if testing.Short() {
		t.Skip("requires a real Python venv")
	}
	if err := RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	target := filepath.Join(t.TempDir(), "out")
	bc := BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik",
		SecretsAdapter: "openbao", Temporal: false, Entities: []string{"team"},
	}
	if err := Generate(templates.FS, bc, target); err != nil {
		t.Fatalf("Generate error: %v", err)
	}
	scriptPath, _ := filepath.Abs("../../scripts/smoke_check.sh")
	cmd := exec.Command(scriptPath, target)
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	if err := cmd.Run(); err != nil {
		t.Fatalf("generated project failed to import: %v", err)
	}
}
```

```bash
go test ./internal/engine/... -run TestSmoke -v
```

Expected: this is the first point in the plan where a genuine import
error in the ported content surfaces at test time rather than at
first real use — if it fails, fix the specific import in whichever
Phase-3 task owns that file, then re-run; do not weaken this test with a
`|| true` or skip it outside `-short`.

```bash
git add internal/engine/smoke_test.go scripts/smoke_check.sh
git commit -m "Add a real Python import/boot smoke test that never pollutes the project it checks"
```

---

### Task 26: Symmetric golden-file tests

**Files:**
- Create: `internal/engine/testdata/golden/fastapi-multitenant-feature-first/`, `fastapi-nontenant-layer-first/` (generated — the second fixture now uses `Entities: nil`, not `team`, since `team` requires `tenancy=true` per Task 24)
- Create: `internal/engine/golden_test.go`
- Create: `scripts/update_golden.sh`

- [ ] **Step 1: Write the update script**

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf internal/engine/testdata/golden/fastapi-multitenant-feature-first
rm -rf internal/engine/testdata/golden/fastapi-nontenant-layer-first
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-multitenant-feature-first \
  --project-name acme --framework fastapi --db sqlalchemy-postgres --tenancy=true \
  --layout feature-first --auth authentik --secrets openbao --temporal=false --entities team
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-nontenant-layer-first \
  --project-name acme --framework fastapi --db sqlalchemy-postgres --tenancy=false \
  --layout layer-first --auth self-hosted --secrets none --temporal=false
```

- [ ] **Step 2: Write the symmetric-diff test**

```go
// internal/engine/golden_test.go
package engine

import (
	"os"
	"path/filepath"
	"testing"

	"projectgen/templates"
)

func TestGolden_ReferenceProfile_MatchesFixtures(t *testing.T) {
	if err := RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	cases := []struct {
		name string
		bc   BuildContext
	}{
		{"fastapi-multitenant-feature-first", BuildContext{
			ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
			Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik",
			SecretsAdapter: "openbao", Temporal: false, Entities: []string{"team"},
		}},
		{"fastapi-nontenant-layer-first", BuildContext{
			ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
			Tenancy: false, Layout: "layer-first", AuthAdapter: "self-hosted",
			SecretsAdapter: "none", Temporal: false,
		}},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			out := filepath.Join(t.TempDir(), "out")
			if err := Generate(templates.FS, c.bc, out); err != nil {
				t.Fatalf("Generate error: %v", err)
			}
			assertDirsEqualSymmetric(t, filepath.Join("testdata", "golden", c.name), out)
		})
	}
}

func listFiles(t *testing.T, root string) map[string][]byte {
	t.Helper()
	files := map[string][]byte{}
	filepath.WalkDir(root, func(p string, d os.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		rel, _ := filepath.Rel(root, p)
		content, err := os.ReadFile(p)
		if err != nil {
			t.Fatal(err)
		}
		files[rel] = content
		return nil
	})
	return files
}

func assertDirsEqualSymmetric(t *testing.T, golden, actual string) {
	t.Helper()
	wantFiles, gotFiles := listFiles(t, golden), listFiles(t, actual)
	for rel, want := range wantFiles {
		got, ok := gotFiles[rel]
		if !ok {
			t.Errorf("missing file (present in golden, absent in generated): %s", rel)
			continue
		}
		if string(want) != string(got) {
			t.Errorf("%s: content mismatch", rel)
		}
	}
	for rel := range gotFiles {
		if _, ok := wantFiles[rel]; !ok {
			t.Errorf("unexpected extra file (absent from golden, present in generated): %s", rel)
		}
	}
}
```

- [ ] **Step 3: Generate fixtures, run test, commit**

```bash
chmod +x scripts/update_golden.sh
./scripts/update_golden.sh
go test ./internal/engine/...
git add internal/engine/testdata/golden internal/engine/golden_test.go scripts/update_golden.sh
git commit -m "Add symmetric golden-file tests for both layouts of the reference profile"
```

---

## Phase 4: Add-Entity

### Task 27: `add-entity` — scaffolds files AND regenerates composition-root files (hash-guarded)

**Files:**
- Create: `internal/wizard/addentity.go`
- Modify: `cmd/generator/main.go`
- Test: `internal/wizard/addentity_test.go`

This task consumes `engine.DeriveInitFiles`, which Task 10 already
exports (extracted there from `Generate`'s inline derivation
specifically so this task could reuse it — round-6 critic Major #6: an
earlier draft of this task never derived `__init__.py` for a freshly
scaffolded entity's directories at all, unlike `Generate`).

**Interfaces:**
- Produces: `wizard.AddEntity(templatesFS fs.FS, projectDir, entityName string, opts AddEntityOptions) error` where `AddEntityOptions{Force bool; UseCase string}`.

Per spec §14.6: composition fragments are data now, not a hand-maintained
file, so `AddEntity` re-runs the same axis+entity fragment collection
`Generate` performs (using the manifest's already-recorded choices plus
the updated `Entities` list), re-assembles every composition-root file,
and writes each one **only if** its current on-disk SHA-256 still matches
the hash recorded in the manifest from the last write — otherwise it
leaves that file untouched and prints the lines the new entity would have
contributed, so a hand edit is never silently clobbered nor silently lost.

`--use-case` is only wired for FastAPI in this plan (Task 24 creates
`templates/framework/fastapi/entity-inbound/_use_case_scaffold/`; Tasks
29-32 do not add the equivalent for Flask/Litestar/Django/Robyn). This is
not a silent gap: `renderEntityTree`'s `fs.Stat(templatesFS, root)` guard
(Task 8, Step 4) already rejects a missing template root before doing
anything else, so `RenderFrameworkEntityNamed(templatesFS, "flask",
"_use_case_scaffold", ...)` returns a clear
`entity template root framework/flask/entity-inbound/_use_case_scaffold not found`
error, which `AddEntity` wraps and propagates — `add-entity --use-case`
on a non-FastAPI project fails loudly, it does not render nothing.

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/addentity_test.go
package wizard

import (
	"crypto/sha256"
	"encoding/hex"
	"os"
	"path/filepath"
	"testing"

	"projectgen/internal/engine"
	"projectgen/internal/manifest"
	"projectgen/templates"
)

func TestAddEntity_NoManifest_Errors(t *testing.T) {
	dir := t.TempDir()
	if err := AddEntity(os.DirFS("../../templates"), dir, "billing", AddEntityOptions{}); err == nil {
		t.Fatalf("expected error when .generator/manifest.yaml is missing")
	}
}

func TestAddEntity_InvalidName_Errors(t *testing.T) {
	dir := t.TempDir()
	m := &manifest.Manifest{Framework: "fastapi", DB: "sqlalchemy-postgres", Layout: "feature-first"}
	m.Save(filepath.Join(dir, ".generator", "manifest.yaml"))
	if err := AddEntity(os.DirFS("../../templates"), dir, "Not-Valid", AddEntityOptions{}); err == nil {
		t.Fatalf("expected error for invalid entity name")
	}
}

func TestAddEntity_RegeneratesUnmodifiedCompositionRoot(t *testing.T) {
	if err := engine.RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	projectDir := filepath.Join(t.TempDir(), "acme")
	bc := engine.BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik", SecretsAdapter: "openbao",
	}
	if err := engine.Generate(templates.FS, bc, projectDir); err != nil {
		t.Fatalf("Generate error: %v", err)
	}

	if err := AddEntity(templates.FS, projectDir, "billing", AddEntityOptions{}); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}

	providers, err := os.ReadFile(filepath.Join(projectDir, "src", "shared", "di", "providers.py"))
	if err != nil {
		t.Fatalf("providers.py: %v", err)
	}
	if !contains(string(providers), "BillingProvider") {
		t.Errorf("expected regenerated providers.py to include BillingProvider, got:\n%s", providers)
	}
}

func TestAddEntity_HandEditedCompositionRoot_IsNotOverwritten(t *testing.T) {
	if err := engine.RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	projectDir := filepath.Join(t.TempDir(), "acme")
	bc := engine.BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik", SecretsAdapter: "openbao",
	}
	engine.Generate(templates.FS, bc, projectDir)

	providersPath := filepath.Join(projectDir, "src", "shared", "di", "providers.py")
	handEdited := "# hand-edited after generation\n"
	os.WriteFile(providersPath, []byte(handEdited), 0o644)

	if err := AddEntity(templates.FS, projectDir, "billing", AddEntityOptions{}); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}
	content, _ := os.ReadFile(providersPath)
	if string(content) != handEdited {
		t.Errorf("hand-edited providers.py was overwritten")
	}
}

func TestAddEntity_DerivesInitFilesForNewDirectories(t *testing.T) {
	if err := engine.RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	projectDir := filepath.Join(t.TempDir(), "acme")
	bc := engine.BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik", SecretsAdapter: "openbao",
	}
	if err := engine.Generate(templates.FS, bc, projectDir); err != nil {
		t.Fatalf("Generate error: %v", err)
	}

	if err := AddEntity(templates.FS, projectDir, "billing", AddEntityOptions{}); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}

	for _, rel := range []string{"src/billing/__init__.py", "src/billing/domain/__init__.py"} {
		if _, err := os.Stat(filepath.Join(projectDir, rel)); err != nil {
			t.Errorf("expected %s to exist after AddEntity, got: %v", rel, err)
		}
	}
}

func contains(s, sub string) bool {
	return len(s) >= len(sub) && (func() bool {
		for i := 0; i+len(sub) <= len(s); i++ {
			if s[i:i+len(sub)] == sub {
				return true
			}
		}
		return false
	})()
}

func sha256Hex(b []byte) string {
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:])
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestAddEntity` — FAIL, undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/addentity.go
package wizard

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
	"projectgen/internal/engine/layout"
	"projectgen/internal/manifest"
)

type AddEntityOptions struct {
	Force   bool
	UseCase string
}

func AddEntity(templatesFS fs.FS, projectDir, entityName string, opts AddEntityOptions) error {
	if err := ValidateIdentifier(entityName); err != nil {
		return err
	}

	manifestPath := filepath.Join(projectDir, ".generator", "manifest.yaml")
	m, err := manifest.Load(manifestPath)
	if err != nil {
		return fmt.Errorf("%s does not look like a project created by this generator: %w", projectDir, err)
	}

	newEntities := append(append([]string{}, m.Entities...), entityName)
	if err := compat.ValidateEntities(newEntities, m.Tenancy, m.AuthAdapter, m.Framework); err != nil {
		return err
	}

	resolver, err := layout.For(m.Layout, "src")
	if err != nil {
		return err
	}
	bc := engine.BuildContext{
		ProjectName: m.ProjectName, Framework: m.Framework, DB: m.DB, Tenancy: m.Tenancy,
		Layout: m.Layout, AuthAdapter: m.AuthAdapter, SecretsAdapter: m.SecretsAdapter,
		Temporal: m.Temporal, Entities: newEntities,
	}

	// 1. Scaffold the entity's own (non-composition) files, skip-if-exists.
	domainFiles, _, err := engine.RenderEntityNamed(templatesFS, "_scaffold", entityName, "", bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering entity scaffold: %w", err)
	}
	inboundFiles, _, err := engine.RenderFrameworkEntityNamed(templatesFS, m.Framework, "_scaffold", entityName, "", bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering framework entity scaffold: %w", err)
	}
	scaffoldFiles := append(domainFiles, inboundFiles...)
	existingInit, err := existingInitFiles(projectDir)
	if err != nil {
		return fmt.Errorf("scanning existing __init__.py files: %w", err)
	}
	scaffoldFiles = append(scaffoldFiles, engine.DeriveInitFiles(existingInit, scaffoldFiles)...)
	if err := writeScaffoldFiles(projectDir, scaffoldFiles, opts.Force); err != nil {
		return err
	}

	if opts.UseCase != "" {
		if err := ValidateIdentifier(opts.UseCase); err != nil {
			return err
		}
		ucDomainFiles, _, err := engine.RenderEntityNamed(templatesFS, "_use_case_scaffold", entityName, opts.UseCase, bc, resolver)
		if err != nil {
			return fmt.Errorf("rendering use-case scaffold: %w", err)
		}
		ucInboundFiles, _, err := engine.RenderFrameworkEntityNamed(templatesFS, m.Framework, "_use_case_scaffold", entityName, opts.UseCase, bc, resolver)
		if err != nil {
			return fmt.Errorf("rendering framework use-case scaffold: %w", err)
		}
		ucFiles := append(ucDomainFiles, ucInboundFiles...)
		// Re-scan rather than reuse existingInit from above: Step 1 just
		// wrote src/<entity>/__init__.py (and its layer subdirectories'),
		// so the use-case's own new leaf directories
		// (application/<use_case>/, infrastructure/<use_case>/) need
		// their own __init__.py too, and re-scanning is the simplest way
		// to see what Step 1 actually wrote on disk (writeScaffoldFiles
		// may have skipped some files under --force=false).
		existingInit, err = existingInitFiles(projectDir)
		if err != nil {
			return fmt.Errorf("scanning existing __init__.py files: %w", err)
		}
		ucFiles = append(ucFiles, engine.DeriveInitFiles(existingInit, ucFiles)...)
		if err := writeScaffoldFiles(projectDir, ucFiles, opts.Force); err != nil {
			return err
		}
	}

	// 2. Regenerate composition-root files, hash-guarded against hand edits.
	if err := regenerateCompositionRoots(templatesFS, projectDir, bc, m); err != nil {
		return err
	}

	if !containsStr(m.Entities, entityName) {
		m.Entities = append(m.Entities, entityName)
		sort.Strings(m.Entities)
	}
	return m.Save(manifestPath)
}

func regenerateCompositionRoots(templatesFS fs.FS, projectDir string, bc engine.BuildContext, m *manifest.Manifest) error {
	// Re-collect every axis's and entity's composition fragments, exactly
	// as engine.Generate does internally, then Assemble against
	// CompositionTemplateFiles[bc.Framework]. This function intentionally
	// duplicates Generate's fragment-collection loop rather than exposing
	// it as a new exported engine function, to keep Generate's contract
	// (produce a brand-new, non-existent directory) separate from
	// add-entity's (patch an existing one file-by-file) — factor the
	// shared loop into an unexported engine helper if the two need to
	// converge further later.
	protocols, _ := compat.ProtocolsFor(bc.Framework)
	compositionFragments := map[string][]engine.RenderedFragment{}
	for _, sel := range bc.ActiveAxes() {
		_, compFrags, err := engine.CollectAxisContribution(templatesFS, sel.Axis, sel.Value, bc, protocols)
		if err != nil {
			return err
		}
		for _, f := range compFrags {
			compositionFragments[f.Name] = append(compositionFragments[f.Name], f)
		}
	}
	resolver, _ := layout.For(bc.Layout, "src")
	for _, entityName := range bc.Entities {
		// A freshly-added entity has no templates/entities/<name>/ directory
		// — only templates/entities/_scaffold/ does (spec §15.4). Fall back
		// to rendering _scaffold AS entityName whenever the entity-named
		// template dir doesn't exist, exactly like AddEntity's own scaffold
		// step (below) already does; a shipped entity like "team" keeps
		// using its own template dir.
		templateDir := entityName
		if _, err := fs.Stat(templatesFS, "entities/"+entityName); err != nil {
			templateDir = "_scaffold"
		}
		_, entFrags, err := engine.RenderEntityNamed(templatesFS, templateDir, entityName, "", bc, resolver)
		if err != nil {
			return err
		}
		fwTemplateDir := entityName
		if _, err := fs.Stat(templatesFS, "framework/"+bc.Framework+"/entity-inbound/"+entityName); err != nil {
			fwTemplateDir = "_scaffold"
		}
		_, fwEntFrags, err := engine.RenderFrameworkEntityNamed(templatesFS, bc.Framework, fwTemplateDir, entityName, "", bc, resolver)
		if err != nil {
			return err
		}
		for _, f := range append(entFrags, fwEntFrags...) {
			compositionFragments[f.Name] = append(compositionFragments[f.Name], f)
		}
	}

	compRoot, ok := engine.CompositionTemplateFiles[bc.Framework]
	if !ok {
		return nil // no composition-root templates registered for this framework (e.g. Register<Framework>Composition was never called) — nothing to regenerate
	}
	assembled, err := engine.Assemble(compositionFragments, compRoot, bc)
	if err != nil {
		return err
	}

	newHashes := map[string]string{}
	for relPath, content := range assembled {
		full := filepath.Join(projectDir, relPath)
		sum := sha256.Sum256(content)
		newHash := hex.EncodeToString(sum[:])

		existing, readErr := os.ReadFile(full)
		if readErr == nil {
			existingHash := hex.EncodeToString(func() []byte { s := sha256.Sum256(existing); return s[:] }())
			recordedHash := m.CompositionHashes[relPath]
			if recordedHash != "" && existingHash != recordedHash {
				fmt.Printf("  skip (hand-edited): %s — would have added:\n%s\n", relPath, content)
				newHashes[relPath] = recordedHash // preserve the recorded hash for the untouched file
				continue
			}
		}
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			return err
		}
		if err := os.WriteFile(full, content, 0o644); err != nil {
			return err
		}
		newHashes[relPath] = newHash
		fmt.Printf("  updated: %s\n", relPath)
	}
	m.CompositionHashes = newHashes
	return nil
}

// existingInitFiles scans projectDir/src for __init__.py files already on
// disk, keyed by path relative to projectDir (e.g. "src/billing/__init__.py"),
// so engine.DeriveInitFiles can tell an already-generated project's
// existing packages from the ones a freshly-scaffolded entity introduces.
// Only presence is recorded — nil values, since DeriveInitFiles checks
// key existence only.
func existingInitFiles(projectDir string) (map[string][]byte, error) {
	existing := map[string][]byte{}
	srcDir := filepath.Join(projectDir, "src")
	err := filepath.WalkDir(srcDir, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if !d.IsDir() && d.Name() == "__init__.py" {
			rel, relErr := filepath.Rel(projectDir, path)
			if relErr != nil {
				return relErr
			}
			existing[filepath.ToSlash(rel)] = nil
		}
		return nil
	})
	if err != nil {
		if os.IsNotExist(err) {
			return existing, nil
		}
		return nil, err
	}
	return existing, nil
}

func writeScaffoldFiles(projectDir string, files []engine.RenderedFile, force bool) error {
	for _, f := range files {
		full := filepath.Join(projectDir, f.RelPath)
		if _, err := os.Stat(full); err == nil && !force {
			fmt.Printf("  skip (exists): %s\n", f.RelPath)
			continue
		}
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			return err
		}
		if err := os.WriteFile(full, f.Content, 0o644); err != nil {
			return err
		}
		fmt.Printf("  wrote: %s\n", f.RelPath)
	}
	return nil
}

func containsStr(xs []string, x string) bool {
	for _, v := range xs {
		if v == x {
			return true
		}
	}
	return false
}
```

- [ ] **Step 4: Run the add-entity tests, then wire the command into `main.go`**

```bash
go test ./internal/wizard/...
```

Add `"flag"` to `cmd/generator/main.go`'s import block (Task 15 Step 4
has `"fmt"`, `"io"`, `"os"`, and the two internal packages, but no
`"flag"` — the stub `runAddEntity` this task replaces never needed it;
round-6 critic Minor #5):

```go
// cmd/generator/main.go — replace runAddEntity
func runAddEntity(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("add-entity", flag.ContinueOnError)
	dir := fs.String("dir", ".", "project directory (must contain .generator/manifest.yaml)")
	force := fs.Bool("force", false, "overwrite scaffold files that already exist")
	useCase := fs.String("use-case", "", "also scaffold a full vertical slice for this use case")
	if err := fs.Parse(args); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if fs.NArg() < 1 {
		fmt.Fprintln(stderr, "usage: generator add-entity <name> [--dir .] [--force] [--use-case verb_noun]")
		return 1
	}
	entityName := fs.Arg(0)
	if err := wizard.AddEntity(templates.FS, *dir, entityName, wizard.AddEntityOptions{Force: *force, UseCase: *useCase}); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Added entity %q and regenerated its composition-root registrations.\n", entityName)
	return 0
}
```

- [ ] **Step 5: Run the full test suite, then commit**

```bash
go build ./... && go test ./...
git add internal/wizard/addentity.go internal/wizard/addentity_test.go cmd/generator/main.go
git commit -m "Add add-entity that regenerates composition-root files, hash-guarded against hand edits"
```

---

### Task 28: End-to-end regression test — generate then add-entity

**Files:** `internal/wizard/addentity_golden_test.go`

- [ ] **Step 1: Write, run, commit**

```go
// internal/wizard/addentity_golden_test.go
package wizard

import (
	"os"
	"path/filepath"
	"testing"

	"projectgen/internal/engine"
	"projectgen/templates"
)

func TestAddEntity_OnFreshlyGeneratedProject_ProducesExpectedFiles(t *testing.T) {
	if err := engine.RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	projectDir := filepath.Join(t.TempDir(), "acme")
	bc := engine.BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik", SecretsAdapter: "openbao",
	}
	if err := engine.Generate(templates.FS, bc, projectDir); err != nil {
		t.Fatalf("Generate error: %v", err)
	}
	if err := AddEntity(templates.FS, projectDir, "billing", AddEntityOptions{}); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}
	for _, rel := range []string{"src/billing/domain/exceptions.py", "src/billing/domain/policies.py"} {
		if _, err := os.Stat(filepath.Join(projectDir, rel)); err != nil {
			t.Errorf("expected %s: %v", rel, err)
		}
	}
}
```

```bash
go test ./internal/wizard/...
git add internal/wizard/addentity_golden_test.go
git commit -m "Add end-to-end regression test for generate-then-add-entity"
```

---

## Phase 5: Additional Dishka-Compatible Frameworks (Flask, Litestar)

> **Scope note carried over from Task 24**: `team`'s inbound/outbound
> layer was moved to `templates/framework/fastapi/entity-inbound/team/`
> specifically, since it depends on Authentik's admin API and today's
> plan only wires that up for FastAPI. Selecting `--entities team` with
> any other framework must fail with a clear error, not a confusing
> "entity template root not found." This task extends
> `compat.EntityRequirement` (Task 24) with `SupportedFrameworks []string`
> (empty = all) and sets `team`'s to `["fastapi"]`, enforced by the same
> `compat.ValidateEntities` call already wired into all four input modes.

### Task 29: `framework/flask` — inherits `protocol/dishka` automatically; entity route restricted to FastAPI for now

**Files:**
- Create: `templates/framework/flask/src/shared/web/{application,main}.py.tmpl`
- Create: `templates/framework/flask/composition/{providers,blueprints}.py.tmpl`
- Create: `templates/framework/flask/fragment.deps.toml.tmpl`

**Interfaces:** `compat.Frameworks["flask"].CompositionProtocols = ["dishka"]`
(Task 3) — `providers.py`'s `{{INSERT:di-import}}`/`{{INSERT:di-provide}}`
are fed by the **same** `protocol/dishka/` fragments Tasks 19/22/23 already
wrote for FastAPI (`DbProvider`, `AuthentikProvider`, `OpenBAOProvider`,
`TemporalProvider`) — no cloning, no `cp` loop, because
`CollectAxisContribution` (Task 9) looks the fragments up by protocol, and
`flask` declares the same `dishka` protocol `fastapi` does. `blueprints.py`
gets no kernel-axis contribution at all in this iteration (tenancy/secrets
have no `flask-blueprint` protocol contribution — the stated scope
boundary), only whatever a Dishka-compatible **entity** contributes
directly, once one exists for Flask.

(`compat.EntityRequirements`/`ValidateEntities` already carry
`SupportedFrameworks` and the `framework` parameter from Task 24 — this
task does not touch `internal/compat/compat.go` at all; an earlier draft
of this task's Files list claimed it still needed to add
`SupportedFrameworks` there, which Task 24 already did five tasks
earlier, and separately cited a test named `TestValidateEntities_TeamOnlyOnFastAPI`
that does not exist — the actual test from Task 24 Step 1 is
`TestValidateEntities_TeamRequiresTenancyAndAuthentik`, which already
covers Flask being rejected for `team`.)

- [ ] **Step 1: Write the Flask app factory**

```python
# templates/framework/flask/src/shared/web/application.py.tmpl
from dishka import make_container
from dishka.integrations.flask import setup_dishka
from flask import Flask

from src.shared.di.providers import get_providers_list
from src.shared.web.routes.blueprints import register_blueprints


def create_app() -> Flask:
    app = Flask(__name__)
    container = make_container(*get_providers_list())
    setup_dishka(container=container, app=app)
    register_blueprints(app)
    return app
```

```python
# templates/framework/flask/src/shared/web/main.py.tmpl
from src.shared.web.application import create_app

app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
```

```toml
# templates/framework/flask/fragment.deps.toml.tmpl
  "flask==3.1.0",
  "dishka>=1.10.1",
```

- [ ] **Step 2: Write the composition templates (the `blueprints.py` body opens with `pass` — spec §14.5 — since zero-entity-contribution is a valid, common case)**

```python
# templates/framework/flask/composition/providers.py.tmpl
{{INSERT:di-import}}


def get_providers_list() -> list:
    return [
{{INSERT:di-provide}}
    ]
```

```python
# templates/framework/flask/composition/blueprints.py.tmpl
from flask import Flask

{{INSERT:blueprint-import}}


def register_blueprints(app: Flask) -> None:
    pass
{{INSERT:blueprint-register}}
```

```go
// internal/engine/composition.go
func RegisterFlaskComposition(templatesFS fs.FS) error {
	for filename, embeddedPath := range map[string]string{
		"src/shared/di/providers.py":          "framework/flask/composition/providers.py.tmpl",
		"src/shared/web/routes/blueprints.py": "framework/flask/composition/blueprints.py.tmpl",
	} {
		if err := RegisterCompositionTemplate(templatesFS, "flask", filename, embeddedPath); err != nil {
			return err
		}
	}
	return nil
}
```

Add the matching `engine.RegisterFlaskComposition(templates.FS)` call in
`cmd/generator/main.go`'s `run()`, alongside the FastAPI one from Task 18.

- [ ] **Step 3: Add the generic `_scaffold` for Flask (used by `add-entity` on a Flask project) — including its `dishka` fragments, not just its blueprint (spec §15.4)**

```python
# templates/framework/flask/entity-inbound/_scaffold/infrastructure/blueprint.py.tmpl
from flask import Blueprint

blueprint = Blueprint('{{.EntityName}}', __name__, url_prefix='/api/v1/<slug>/{{.EntityName}}')
# TODO: add routes here (same limitation as generator/new_context.py today).
```

```python
# templates/framework/flask/entity-inbound/_scaffold/fragment.blueprint-import.py.tmpl
from {{modpath .EntityName "infrastructure" "blueprint"}} import blueprint as {{.EntityName}}_blueprint
```

```python
# templates/framework/flask/entity-inbound/_scaffold/fragment.blueprint-register.py.tmpl
    app.register_blueprint({{.EntityName}}_blueprint)
```

Also add the `dishka` fragments, without which `add-entity` on a Flask
project would render a `Provider` class nobody ever instantiates:

```python
# templates/framework/flask/entity-inbound/_scaffold/fragment.di-import.py.tmpl
from {{modpath .EntityName "infrastructure" "provider"}} import {{.EntityClassName}}Provider
```

```python
# templates/framework/flask/entity-inbound/_scaffold/fragment.di-provide.py.tmpl
        {{.EntityClassName}}Provider(),
```

```python
# templates/framework/flask/entity-inbound/_scaffold/infrastructure/provider.py.tmpl
from dishka import Provider, Scope


class {{.EntityClassName}}Provider(Provider):
    scope = Scope.REQUEST
```

- [ ] **Step 4: Verify boot with zero entities, smoke-test, add golden fixture/test, commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/flask-nontenant-feature-first \
  --project-name acme --framework flask --db sqlalchemy-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false
./scripts/smoke_check.sh internal/engine/testdata/golden/flask-nontenant-feature-first
```

(No `--entities team` here — Step 1's constraint forbids it for Flask.
This also means `auth/authentik/protocol/dishka/`'s `AuthentikProvider`
fragment is not active either, since `--auth self-hosted` was chosen;
this fixture exercises `DbProvider` only, which is sufficient to prove
the shared `protocol/dishka` mechanism works without re-deriving every
kernel axis's Flask coverage in one fixture.)

Add the matching case to `golden_test.go`.

```bash
go test ./...
git add templates/framework/flask internal/engine/composition.go internal/compat internal/wizard cmd/generator/main.go internal/engine/testdata/golden/flask-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Flask framework profile, inheriting shared dishka fragments with zero cloning"
```

---

### Task 30: `framework/litestar` — same pattern as Flask

**Files:** mirrors Task 29 — `templates/framework/litestar/src/shared/web/{application,main}.py.tmpl`, `composition/{providers,routes}.py.tmpl`, `fragment.deps.toml.tmpl`, `entity-inbound/_scaffold/**`.

- [ ] **Step 1: Write the Litestar app factory and composition templates**

```python
# templates/framework/litestar/src/shared/web/application.py.tmpl
from dishka import make_container
from dishka.integrations.litestar import setup_dishka
from litestar import Litestar

from src.shared.di.providers import get_providers_list
from src.shared.web.routes.routes import route_handlers


def create_app() -> Litestar:
    app = Litestar(route_handlers=route_handlers)
    container = make_container(*get_providers_list())
    setup_dishka(container=container, app=app)
    return app
```

```python
# templates/framework/litestar/src/shared/web/main.py.tmpl
from src.shared.web.application import create_app

app = create_app()
```

```toml
# templates/framework/litestar/fragment.deps.toml.tmpl
  "litestar==2.13.0",
  "dishka>=1.10.1",
```

```python
# templates/framework/litestar/composition/providers.py.tmpl
{{INSERT:di-import}}


def get_providers_list() -> list:
    return [
{{INSERT:di-provide}}
    ]
```

```python
# templates/framework/litestar/composition/routes.py.tmpl
{{INSERT:route-import}}

route_handlers = [
{{INSERT:route-include}}
]
```

(No `pass`-guard needed here — an empty Python list literal, `[\n\n]`, is
valid regardless of whether the marker contributed anything.)

```go
// internal/engine/composition.go
func RegisterLitestarComposition(templatesFS fs.FS) error {
	for filename, embeddedPath := range map[string]string{
		"src/shared/di/providers.py":       "framework/litestar/composition/providers.py.tmpl",
		"src/shared/web/routes/routes.py":   "framework/litestar/composition/routes.py.tmpl",
	} {
		if err := RegisterCompositionTemplate(templatesFS, "litestar", filename, embeddedPath); err != nil {
			return err
		}
	}
	return nil
}
```

Add the matching call in `cmd/generator/main.go`.

- [ ] **Step 2: Add the generic `_scaffold`, with its route and `dishka` registration fragments**

Round-6 critic Major #5 / architect B6: an earlier draft of this step
shipped only a comment file with no route handler and no fragments for
either of `litestar`'s composition markers (`route-import`/`route-include`
in `composition/routes.py.tmpl`) — `add-entity` on a Litestar project
wrote a dead file and reported success, and — since `litestar` declares
the `dishka` protocol just like Flask does — nothing paralleled Task 29
Step 3's `di-import`/`di-provide`/`provider.py` for Litestar either:

```python
# templates/framework/litestar/entity-inbound/_scaffold/infrastructure/route.py.tmpl
from litestar import get


@get('/api/v1/{slug:str}/{{.EntityName}}')
async def {{.EntityName}}_list(slug: str) -> dict:
    # TODO: wire a real use case (manual DI — see
    # internal/compat.Frameworks["litestar"].DI).
    return {}
```

```python
# templates/framework/litestar/entity-inbound/_scaffold/fragment.route-import.py.tmpl
from {{modpath .EntityName "infrastructure" "route"}} import {{.EntityName}}_list
```

```python
# templates/framework/litestar/entity-inbound/_scaffold/fragment.route-include.py.tmpl
    {{.EntityName}}_list,
```

```python
# templates/framework/litestar/entity-inbound/_scaffold/infrastructure/provider.py.tmpl
from dishka import Provider, Scope


class {{.EntityClassName}}Provider(Provider):
    scope = Scope.REQUEST
```

```python
# templates/framework/litestar/entity-inbound/_scaffold/fragment.di-import.py.tmpl
from {{modpath .EntityName "infrastructure" "provider"}} import {{.EntityClassName}}Provider
```

```python
# templates/framework/litestar/entity-inbound/_scaffold/fragment.di-provide.py.tmpl
        {{.EntityClassName}}Provider(),
```

- [ ] **Step 3: Verify, smoke-test, golden fixture/test, commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/litestar-nontenant-feature-first \
  --project-name acme --framework litestar --db sqlalchemy-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false
./scripts/smoke_check.sh internal/engine/testdata/golden/litestar-nontenant-feature-first
```

Add the matching case to `golden_test.go`.

```bash
git add templates/framework/litestar internal/engine/composition.go cmd/generator/main.go internal/engine/testdata/golden/litestar-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Litestar framework profile, inheriting shared dishka fragments"
```

---

## Phase 6: Django Profile (manual DI, feature-first only, own composition protocols)

### Task 31: `framework/django` + `db/django-orm-postgres`

**Files:**
- Create: `templates/framework/django/src/{{.ProjectName}}/wsgi.py.tmpl`, `src/manage.py.tmpl` (**not** `settings.py`/`urls.py` — those exist only as the composition templates below; see the round-6 critic Major #2/architect B4 note after Step 1)
- Create: `templates/framework/django/composition/{settings_apps,urls}.py.tmpl`
- Create: `templates/framework/django/fragment.{deps.toml,env}.tmpl` (round-6 critic Critical #2 — no earlier draft of this task contributed a `django` dependency at all)
- Create: `templates/db/django-orm-postgres/fragment.{deps.toml,env}.tmpl`
- Create: `templates/framework/django/entity-inbound/_scaffold/infrastructure/views.py.tmpl`, `fragment.url-include.py.tmpl`

**Interfaces:** `compat.Frameworks["django"].CompositionProtocols =
["django-apps", "django-urls"]` — no kernel axis in this plan declares
either protocol (matching Rev 2's already-correct instinct that Django
gets no kernel-axis HTTP wiring in this iteration; the difference here is
that this is now a deliberate, empty-but-valid protocol declaration
rather than a silent gap the validator can't see), so `django`'s
composition files render with zero fragments by default except for what
the generic entity `_scaffold` itself contributes via `fragment.url-include`
(see Step 2) — every other marker sits inside a list literal, which stays
valid empty, matching Litestar's pattern rather than needing a
`pass`-guard.

**Module-path convention, stated once here because it drives every path
below:** `[tool.setuptools.packages.find] include = ["src*"]` (Task 17)
makes the installed, importable package root **`src`**, not the project
root — so the Django project package's dotted Python path is
`src.{{.ProjectName}}`, never bare `{{.ProjectName}}`. An earlier draft
of this task used `{{.ProjectName}}.settings` throughout, which only
happens to resolve when `manage.py` is invoked as `python src/manage.py`
(that puts `src/` itself on `sys.path[0]`, making `{{.ProjectName}}`
importable directly) — a different, incompatible resolution path from
every other verification this plan runs, including Task 25's
`pkgutil.walk_packages(src.__path__, prefix='src.')`, which imports the
installed package as `src.{{.ProjectName}}.wsgi` and needs
`DJANGO_SETTINGS_MODULE` to be `src.{{.ProjectName}}.settings` to
resolve (round-6 critic Major #3 / architect B3). Every reference below
uses `src.{{.ProjectName}}` consistently, and Step 3's verification
command is updated to match.

- [ ] **Step 1: Write Django's manage.py/wsgi.py as ordinary axis content, and its composition-root settings/urls files with markers**

```python
# templates/framework/django/src/{{.ProjectName}}/wsgi.py.tmpl
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.{{.ProjectName}}.settings')
application = get_wsgi_application()
```

```python
# templates/framework/django/src/manage.py.tmpl
#!/usr/bin/env python
import os
import sys

if __name__ == '__main__':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.{{.ProjectName}}.settings')
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
```

```python
# templates/framework/django/composition/settings_apps.py.tmpl
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'change-me')
DEBUG = True
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
{{INSERT:installed-app}}
]

DATABASES = {
    'default': {
{{if eq .DB "django-orm-postgres"}}
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('POSTGRES_DB', '{{.ProjectName}}'),
        'USER': os.environ.get('POSTGRES_USER', '{{.ProjectName}}'),
        'PASSWORD': os.environ.get('POSTGRES_PASSWORD', 'dev'),
        'HOST': os.environ.get('POSTGRES_HOST', 'postgres'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
{{else if eq .DB "django-orm-mysql"}}
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.environ.get('MYSQL_DB', '{{.ProjectName}}'),
        'USER': os.environ.get('MYSQL_USER', '{{.ProjectName}}'),
        'PASSWORD': os.environ.get('MYSQL_PASSWORD', 'dev'),
        'HOST': os.environ.get('MYSQL_HOST', 'mysql'),
        'PORT': os.environ.get('MYSQL_PORT', '3306'),
{{else}}
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
{{end}}
    }
}

ROOT_URLCONF = 'src.{{.ProjectName}}.urls'
```

```python
# templates/framework/django/composition/urls.py.tmpl
from django.urls import include, path

urlpatterns = [
{{INSERT:url-include}}
]
```

```go
// internal/engine/composition.go
func RegisterDjangoComposition(templatesFS fs.FS) error {
	for filename, embeddedPath := range map[string]string{
		"src/{{.ProjectName}}/settings.py": "framework/django/composition/settings_apps.py.tmpl",
		"src/{{.ProjectName}}/urls.py":      "framework/django/composition/urls.py.tmpl",
	} {
		if err := RegisterCompositionTemplate(templatesFS, "django", filename, embeddedPath); err != nil {
			return err
		}
	}
	return nil
}
```

(Both registered filenames contain `{{.ProjectName}}` — this is exactly
what Task 6's `Assemble` templates output-path **keys** for, verified by
`TestAssemble_TemplatesTheOutputPathKey`. Django's `settings.py`/`urls.py`
are **only** composition templates — there is no separate ordinary-axis
copy of either, per the Files list above; round-6 critic Major #2 /
architect B4 found an earlier draft of this task's Files list still
listing them as ordinary content too, which would make `RenderAxis` and
`Assemble` both emit `src/{{.ProjectName}}/settings.py` and trip
`pipeline.go`'s `addFile` collision guard. The Files list above already
reflects the fix; there is nothing further to do in this step beyond not
reintroducing them.)

Add the matching call in `cmd/generator/main.go`.

- [ ] **Step 2: Write the framework's own deps/env, DB fragments, and the generic `_scaffold` with its URL-registration fragment**

```toml
# templates/framework/django/fragment.deps.toml.tmpl
  "django==5.1.4",
```

(Round-6 critic Critical #2: no earlier draft of this task contributed a
`django` dependency at all — `templates/framework/django/fragment.deps.toml.tmpl`
did not exist, so a generated Django project's `pyproject.toml` never
listed `django` itself, and Step 3's own verification command below
would fail at its first line with `ModuleNotFoundError: No module named
'django'`. Every other framework axis — `fastapi`/`flask`/`litestar`/`robyn`
— already contributes its own framework package this same way; Django
was the one exception.)

```bash
# templates/framework/django/fragment.env.tmpl
DJANGO_SECRET_KEY=change-me-long-random
```

(`settings_apps.py.tmpl` reads `DJANGO_SECRET_KEY` — Step 1 above — but
no fragment emitted it into `.env.example` in an earlier draft.)

```toml
# templates/db/django-orm-postgres/fragment.deps.toml.tmpl
  "psycopg[binary]==3.2.3",
```

```bash
# templates/db/django-orm-postgres/fragment.env.tmpl
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER={{.ProjectName}}
POSTGRES_PASSWORD=dev
POSTGRES_DB={{.ProjectName}}
```

```python
# templates/framework/django/entity-inbound/_scaffold/infrastructure/views.py.tmpl
from django.http import JsonResponse
from django.views import View


class {{.EntityClassName}}View(View):
    def get(self, request, slug: str):
        # TODO: wire a real use case (manual DI — see
        # internal/compat.Frameworks["django"].DI == DIManual).
        return JsonResponse({})
```

```python
# templates/framework/django/entity-inbound/_scaffold/fragment.url-include.py.tmpl
    path('{{.EntityName}}/<str:slug>/', {{modpath .EntityName "infrastructure" "views"}}.{{.EntityClassName}}View.as_view()),
```

(Round-6 critic Major #5 / architect B6: an earlier draft of this task
shipped only `views.py.tmpl` with no fragment contributing to either of
`django`'s composition markers, so `add-entity` on a Django project wrote
a view class and reported success while registering nothing reachable —
exactly the "syntactically valid but silently unregistered" failure spec
§15.4 exists to close. The generic scaffold's `View` needs no Django
"app" machinery (no models, no admin, no migrations), so only
`fragment.url-include` is needed here — `fragment.installed-app` stays
unused by this task, since `INSTALLED_APPS` gates app-level features
this scaffold doesn't have, not URL routing.)

- [ ] **Step 3: Verify with `manage.py check`, add golden fixture/test, commit**

```bash
go run ./cmd/generator new --target /tmp/django-check --project-name acme \
  --framework django --db django-orm-postgres --auth self-hosted --secrets none --layout feature-first
cd /tmp/django-check && python -m venv .venv && .venv/bin/pip install -e . >/dev/null
.venv/bin/python -m src.manage check
cd - && rm -rf /tmp/django-check
```

(Invoked as `python -m src.manage`, not `python src/manage.py` — the
latter puts `src/` itself on `sys.path[0]`, making `{{.ProjectName}}`
resolve as a top-level package and silently masking the
`src.{{.ProjectName}}` path mismatch this step's module-path convention
note exists to prevent; `-m src.manage` resolves through the editable
install exactly like Task 25's smoke check does, so this verification
step and the automated one agree by construction. `DJANGO_SETTINGS_MODULE`
no longer needs to be passed on the command line — `manage.py.tmpl`
Step 1 already defaults it to `src.{{.ProjectName}}.settings`.)

Expected: `System check identified no issues`.

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/django-nontenant-feature-first \
  --project-name acme --framework django --db django-orm-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `golden_test.go`.

```bash
git add templates/framework/django templates/db/django-orm-postgres internal/engine/composition.go cmd/generator/main.go internal/engine/testdata/golden/django-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Django profile with real, verified-working settings/urls composition"
```

---

## Phase 7: Robyn Profile (manual DI)

### Task 32: `framework/robyn` — single shared app instance via `register(app)`

**Files:**
- Create: `templates/framework/robyn/src/shared/web/{application,main}.py.tmpl`
- Create: `templates/framework/robyn/composition/register_routes.py.tmpl`
- Create: `templates/framework/robyn/fragment.deps.toml.tmpl`
- Create: `templates/framework/robyn/entity-inbound/_scaffold/infrastructure/route.py.tmpl`

**Interfaces:** `compat.Frameworks["robyn"].CompositionProtocols =
["robyn-register"]`; no kernel axis declares it in this iteration, so
`register_all_routes` renders with a `pass`-guarded empty body by
default, same reasoning as Flask's `blueprints.py`.

- [ ] **Step 1: Write the single-instance app factory**

```python
# templates/framework/robyn/src/shared/web/application.py.tmpl
from robyn import Robyn

from src.shared.web.routes.register_routes import register_all_routes


def create_app() -> Robyn:
    app = Robyn(__file__)
    register_all_routes(app)
    return app
```

```python
# templates/framework/robyn/src/shared/web/main.py.tmpl
from src.shared.web.application import create_app

app = create_app()

if __name__ == '__main__':
    app.start(port=8000)
```

```toml
# templates/framework/robyn/fragment.deps.toml.tmpl
  "robyn==0.65.0",
```

```python
# templates/framework/robyn/composition/register_routes.py.tmpl
from robyn import Robyn

{{INSERT:route-register-import}}


def register_all_routes(app: Robyn) -> None:
    pass
{{INSERT:route-register-call}}
```

```go
// internal/engine/composition.go
func RegisterRobynComposition(templatesFS fs.FS) error {
	return RegisterCompositionTemplate(templatesFS, "robyn", "src/shared/web/routes/register_routes.py", "framework/robyn/composition/register_routes.py.tmpl")
}
```

Add the matching call in `cmd/generator/main.go`.

- [ ] **Step 2: Add the generic `_scaffold`, with its registration fragments**

```python
# templates/framework/robyn/entity-inbound/_scaffold/infrastructure/route.py.tmpl
from robyn import Robyn


def register(app: Robyn) -> None:
    pass  # TODO: add a route for {{.EntityName}} here.
```

```python
# templates/framework/robyn/entity-inbound/_scaffold/fragment.route-register-import.py.tmpl
from {{modpath .EntityName "infrastructure" "route"}} import register as register_{{.EntityName}}
```

```python
# templates/framework/robyn/entity-inbound/_scaffold/fragment.route-register-call.py.tmpl
    register_{{.EntityName}}(app)
```

(Round-6 critic Major #5 / architect B6: an earlier draft of this task
shipped `route.py.tmpl`'s `register(app)` function with nothing calling
it — `register_routes.py.tmpl`'s two markers had no contributor, so
`add-entity` on a Robyn project wrote a file and reported success while
`register_all_routes` stayed exactly `pass`. These two fragments close
that: the import fragment brings each entity's `register` function in
under a name unique per entity (`register_{{.EntityName}}`, since two
entities both named `register` in the same `from …import` block would
collide), and the call fragment invokes it.)

- [ ] **Step 3: Verify, smoke-test, golden fixture/test, commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/robyn-nontenant-feature-first \
  --project-name acme --framework robyn --db sqlalchemy-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false
./scripts/smoke_check.sh internal/engine/testdata/golden/robyn-nontenant-feature-first
```

Add the matching case to `golden_test.go`.

```bash
git add templates/framework/robyn internal/engine/composition.go cmd/generator/main.go internal/engine/testdata/golden/robyn-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Robyn profile with a single shared app instance and pass-guarded empty registration"
```

---

## Phase 8: Additional DB Axes

### Task 33: `db/sqlalchemy-mysql` axis (no symlinks — `go:embed` cannot follow them)

**Files:**
- Create: `templates/db/sqlalchemy-mysql/src/shared/db/{init_db,exceptions}.py.tmpl`, `src/shared/db/base/{models,repository,scpecifications}.py.tmpl` (a real, independent copy of the driver-agnostic files, not a symlink)
- Create: `templates/db/sqlalchemy-mysql/protocol/dishka/src/shared/db/provider.py.tmpl` (copy of `sqlalchemy-postgres`'s post-Task-19 `DbProvider`, same protocol-gated placement — round-6 critic Critical #3)
- Create: `templates/db/sqlalchemy-mysql/fragment.{deps.toml,compose-services.yml,compose-volumes.yml,env}.tmpl`
- Create: `templates/db/sqlalchemy-mysql/protocol/dishka/fragment.{di-import,di-provide}.py.tmpl` (identical content to `sqlalchemy-postgres`'s — same `DbProvider` class, different connection settings)
- Create: `templates/db/sqlalchemy-mysql/contrib/fastapi-exceptions/fragment.{exception-import,infrastructure-exception-map-entry}.py.tmpl` (the `DatabaseError` mapping Task 22 gave `sqlalchemy-postgres` — round-6 critic Critical #3)
- Test: `internal/engine/drift_test.go`

**Interfaces:** `go:embed` does not follow symlinks (confirmed during the
second review round) — the previous revision's "symlink or duplicate"
open question is resolved here as **duplicate, with an explicit
byte-equality drift test** on the files that must stay identical between
the two SQLAlchemy DB axes. **Verify the real layout with `find` before
writing a single copy command** — an earlier draft of this task assumed
a flat `base.py`/`provider.py` layout and both assumptions were wrong:
the live tree (confirmed by round-6 critic Critical #3) has `base/` as a
**package** (`base/__init__.py`, `base/models.py`, `base/repository.py`,
`base/scpecifications.py`, no top-level `base.py` at all), and
`provider.py` moved out of ordinary content into
`templates/db/sqlalchemy-postgres/protocol/dishka/src/shared/db/provider.py.tmpl`
by Task 19's dishka carve-out — copying from the old `src/shared/db/provider.py.tmpl`
path (as an earlier draft did) would silently copy nothing there and
leave `sqlalchemy-mysql` with no `DbProvider` at all, while
`init_db.py`'s `from src.shared.db.base.models import BaseDBModel`
(needed by every db axis, tenant or not) would `ModuleNotFoundError` in
every `sqlalchemy-mysql` project without the `base/` package present.

- [ ] **Step 1: Inspect the real layout, then copy the driver-agnostic files from their actual (post-Task-19) locations**

```bash
find templates/db/sqlalchemy-postgres/src/shared/db templates/db/sqlalchemy-postgres/protocol/dishka -type f
mkdir -p templates/db/sqlalchemy-mysql/src/shared/db/base
cp templates/db/sqlalchemy-postgres/src/shared/db/base/models.py.tmpl templates/db/sqlalchemy-mysql/src/shared/db/base/models.py.tmpl
cp templates/db/sqlalchemy-postgres/src/shared/db/base/repository.py.tmpl templates/db/sqlalchemy-mysql/src/shared/db/base/repository.py.tmpl
cp templates/db/sqlalchemy-postgres/src/shared/db/base/scpecifications.py.tmpl templates/db/sqlalchemy-mysql/src/shared/db/base/scpecifications.py.tmpl
cp templates/db/sqlalchemy-postgres/src/shared/db/init_db.py.tmpl templates/db/sqlalchemy-mysql/src/shared/db/init_db.py.tmpl
cp templates/db/sqlalchemy-postgres/src/shared/db/exceptions.py.tmpl templates/db/sqlalchemy-mysql/src/shared/db/exceptions.py.tmpl
mkdir -p templates/db/sqlalchemy-mysql/protocol/dishka/src/shared/db
cp templates/db/sqlalchemy-postgres/protocol/dishka/src/shared/db/provider.py.tmpl templates/db/sqlalchemy-mysql/protocol/dishka/src/shared/db/provider.py.tmpl
```

(`scpecifications.py` is spelled exactly that way in the live tree — a
pre-existing typo this task preserves rather than "fixes", since
correcting it would drift the byte-equality Step 3 checks against
`sqlalchemy-postgres`'s copy. If `find`'s output above shows anything
different from this list — e.g. an additional file neither axis's
`db_settings.py.tmpl` needs — adjust the copy list and Step 3's
`shared` slice together, not just one of them.)

- [ ] **Step 2: Write the MySQL-specific settings file and fragments**

```python
# templates/db/sqlalchemy-mysql/src/shared/db/db_settings.py.tmpl
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class DBSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='MYSQL_')
    host: str
    port: int = 3306
    user: str
    password: str
    db: str

    @property
    def dsn(self) -> str:
        return f'mysql+asyncmy://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}'


@lru_cache
def get_db_settings() -> DBSettings:
    return DBSettings()
```

```toml
# templates/db/sqlalchemy-mysql/fragment.deps.toml.tmpl
  "sqlalchemy[asyncio]==2.0.36",
  "asyncmy==0.2.10",
```

```yaml
# templates/db/sqlalchemy-mysql/fragment.compose-services.yml.tmpl
  mysql:
    image: docker.io/library/mysql:8.4
    environment:
      MYSQL_DATABASE: {{.ProjectName}}
      MYSQL_USER: {{.ProjectName}}
      MYSQL_PASSWORD: ${MYSQL_PASSWORD:-dev}
      MYSQL_ROOT_PASSWORD: ${MYSQL_PASSWORD:-dev}
    ports:
      - "3306:3306"
    volumes:
      - mysql_data:/var/lib/mysql
```

```yaml
# templates/db/sqlalchemy-mysql/fragment.compose-volumes.yml.tmpl
  mysql_data:
```

```bash
# templates/db/sqlalchemy-mysql/fragment.env.tmpl
MYSQL_HOST=mysql
MYSQL_PORT=3306
MYSQL_USER={{.ProjectName}}
MYSQL_PASSWORD=dev
MYSQL_DB={{.ProjectName}}
```

```python
# templates/db/sqlalchemy-mysql/protocol/dishka/fragment.di-import.py.tmpl
from src.shared.db.provider import DbProvider
```

```python
# templates/db/sqlalchemy-mysql/protocol/dishka/fragment.di-provide.py.tmpl
        DbProvider(),
```

```python
# templates/db/sqlalchemy-mysql/contrib/fastapi-exceptions/fragment.exception-import.py.tmpl
from src.shared.db.exceptions import DatabaseError
```

```python
# templates/db/sqlalchemy-mysql/contrib/fastapi-exceptions/fragment.infrastructure-exception-map-entry.py.tmpl
    DatabaseError: status.HTTP_503_SERVICE_UNAVAILABLE,
```

(Task 22 added this same pair for `sqlalchemy-postgres` only — round-6
critic Critical #3 flagged that `sqlalchemy-mysql` silently loses the
`DatabaseError → 503` mapping without it, exactly the same "thin copy
axis missing a fragment the reference axis ships" defect the drift test
above exists to catch for ordinary content, but fragments aren't covered
by that byte-equality check since they live in a different directory
per axis — add this one explicitly rather than relying on the drift test
to notice.)

- [ ] **Step 3: Add the drift test — covering the `base/` package and the relocated `provider.py`**

```go
// internal/engine/drift_test.go
package engine

import (
	"os"
	"testing"
)

func TestSQLAlchemyDBAxes_DriverAgnosticFilesStayInSync(t *testing.T) {
	shared := []string{
		"src/shared/db/base/models.py.tmpl",
		"src/shared/db/base/repository.py.tmpl",
		"src/shared/db/base/scpecifications.py.tmpl",
		"src/shared/db/init_db.py.tmpl",
		"src/shared/db/exceptions.py.tmpl",
		"protocol/dishka/src/shared/db/provider.py.tmpl",
	}
	for _, name := range shared {
		pg, errPg := os.ReadFile("../../templates/db/sqlalchemy-postgres/" + name)
		my, errMy := os.ReadFile("../../templates/db/sqlalchemy-mysql/" + name)
		if errPg != nil || errMy != nil {
			t.Fatalf("%s: postgres err=%v mysql err=%v", name, errPg, errMy)
		}
		if string(pg) != string(my) {
			t.Errorf("%s has drifted between sqlalchemy-postgres and sqlalchemy-mysql — keep them byte-identical or make the difference driver-specific settings, not this file", name)
		}
	}
}
```

(Paths above are relative to each axis's own root, not to a common
`src/shared/db/` prefix, since `provider.py.tmpl` and the rest now live
under different subtrees — `protocol/dishka/` vs `src/` — following
Task 19's dishka carve-out. An earlier draft of this test hardcoded a
`base.py.tmpl` entry that never existed in either axis and omitted the
`base/` package entirely, so it would `t.Fatalf` on its very first
comparison rather than catching drift.)

- [ ] **Step 4: Verify, add golden fixture/test, commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-mysql-feature-first \
  --project-name acme --framework fastapi --db sqlalchemy-mysql --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `golden_test.go`.

```bash
go test ./...
git add templates/db/sqlalchemy-mysql internal/engine/drift_test.go internal/engine/testdata/golden/fastapi-mysql-feature-first internal/engine/golden_test.go
git commit -m "Add db/sqlalchemy-mysql with a duplicate-plus-drift-test strategy (go:embed cannot follow symlinks)"
```

---

### Task 34: `db/mongodb` axis (Beanie/Motor)

**Files:** `templates/db/mongodb/src/shared/db/{db_settings,init_db}.py.tmpl`, `fragment.{deps.toml,compose-services.yml,compose-volumes.yml,env}.tmpl`. No `contrib/dishka` fragment — Mongo access goes through `init_db_client()` directly, not a Dishka `DbProvider`; `application.py`'s `{{if}}` guard (Task 18 Step 6 — both the import and the `_lifespan` body) already skips the SQLAlchemy-only `AsyncEngine` bootstrap for any non-SQLAlchemy `DB` value.

- [ ] **Step 1: Audit entity templates for accidental SQLAlchemy coupling**

```bash
grep -rl sqlalchemy templates/entities/ || echo "clean"
```

- [ ] **Step 2: Write settings/init/fragments, verify with the smoke test, add golden fixture/test, commit**

```python
# templates/db/mongodb/src/shared/db/db_settings.py.tmpl
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class DBSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='MONGO_')
    uri: str
    db: str


@lru_cache
def get_db_settings() -> DBSettings:
    return DBSettings()
```

```python
# templates/db/mongodb/src/shared/db/init_db.py.tmpl
from motor.motor_asyncio import AsyncIOMotorClient

from src.shared.db.db_settings import get_db_settings


async def init_db_client() -> AsyncIOMotorClient:
    return AsyncIOMotorClient(get_db_settings().uri)
```

```toml
# templates/db/mongodb/fragment.deps.toml.tmpl
  "beanie==1.27.0",
  "motor==3.6.0",
```

```yaml
# templates/db/mongodb/fragment.compose-services.yml.tmpl
  mongo:
    image: docker.io/library/mongo:7
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db
```

```yaml
# templates/db/mongodb/fragment.compose-volumes.yml.tmpl
  mongo_data:
```

```bash
# templates/db/mongodb/fragment.env.tmpl
MONGO_URI=mongodb://mongo:27017
MONGO_DB={{.ProjectName}}
```

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-mongodb-feature-first \
  --project-name acme --framework fastapi --db mongodb --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false
./scripts/smoke_check.sh internal/engine/testdata/golden/fastapi-mongodb-feature-first
```

Add the matching case to `golden_test.go`.

```bash
git add templates/db/mongodb internal/engine/testdata/golden/fastapi-mongodb-feature-first internal/engine/golden_test.go
git commit -m "Add the db/mongodb axis"
```

---

### Task 35: `db/django-orm-mysql`, `db/django-orm-sqlite` axes

**Files:** `templates/db/django-orm-mysql/fragment.{deps.toml,env}.tmpl`, `templates/db/django-orm-sqlite/fragment.{deps.toml,env}.tmpl` (near-empty — sqlite3 is stdlib). Task 31's `settings_apps.py.tmpl` already branches on all three Django DB values.

- [ ] **Step 1: Create fragments, verify with `manage.py check`, add golden fixtures/tests, commit**

```bash
mkdir -p templates/db/django-orm-mysql templates/db/django-orm-sqlite
```

```toml
# templates/db/django-orm-mysql/fragment.deps.toml.tmpl
  "mysqlclient==2.2.6",
```

```bash
# templates/db/django-orm-mysql/fragment.env.tmpl
MYSQL_HOST=mysql
MYSQL_PORT=3306
MYSQL_USER={{.ProjectName}}
MYSQL_PASSWORD=dev
MYSQL_DB={{.ProjectName}}
```

```bash
touch templates/db/django-orm-sqlite/fragment.deps.toml.tmpl templates/db/django-orm-sqlite/fragment.env.tmpl
```

```bash
for db in django-orm-mysql django-orm-sqlite; do
  go run ./cmd/generator new --target "/tmp/django-$db-check" --project-name acme \
    --framework django --db "$db" --auth self-hosted --secrets none --layout feature-first
  (cd "/tmp/django-$db-check" && python -m venv .venv && .venv/bin/pip install -e . >/dev/null \
    && DJANGO_SETTINGS_MODULE=acme.settings .venv/bin/python src/manage.py check)
  rm -rf "/tmp/django-$db-check"
done
```

```bash
git add templates/db/django-orm-mysql templates/db/django-orm-sqlite internal/engine/testdata/golden internal/engine/golden_test.go
git commit -m "Add django-orm-mysql and django-orm-sqlite db axes"
```

---

## Phase 9: Validation and CI

### Task 36: Deterministic combination validator, including entity-requirements coverage

**Files:**
- Create: `internal/engine/validate.go`
- Create: `cmd/validate-templates/main.go`
- Test: `internal/engine/validate_test.go`

**Interfaces:** — sorted iteration (deterministic), includes an
`Entities: []string{"team"}` case for `framework=fastapi` specifically
(the only framework `team` supports), and actually invokes
`scripts/smoke_check.sh` per combination rather than only asserting
`Generate() != error`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/validate_test.go
package engine

import (
	"reflect"
	"testing"

	"projectgen/internal/compat"
)

func TestValidateAllCombinations_Deterministic(t *testing.T) {
	first, second := combinationsToValidate(), combinationsToValidate()
	if !reflect.DeepEqual(first, second) {
		t.Fatalf("non-deterministic combination list:\n%+v\nvs\n%+v", first, second)
	}
}

func TestValidateAllCombinations_ExercisesTeamOnFastAPI(t *testing.T) {
	found := false
	for _, c := range combinationsToValidate() {
		if c.Framework == "fastapi" && len(c.Entities) == 1 && c.Entities[0] == "team" {
			found = true
		}
	}
	if !found {
		t.Fatalf("expected at least one combination exercising --entities team on fastapi")
	}
}

func TestValidateAllCombinations_NoTenantComboViolatesConsistency(t *testing.T) {
	for _, c := range combinationsToValidate() {
		if err := compat.ValidateTenancyConsistency(c.Tenancy, c.DB, c.Auth, c.Secrets); err != nil {
			t.Errorf("generated an inconsistent tenant combination %+v: %v", c, err)
		}
		if err := compat.ValidateTenancyFrameworkSupport(c.Tenancy, c.Framework); err != nil {
			t.Errorf("generated a tenant combination on an unsupported framework %+v: %v", c, err)
		}
	}
}
```

(`combination` has a slice field, so Go structs containing it are not
comparable with `!=` — the previous revision's test would not compile;
`reflect.DeepEqual` is required.)

- [ ] **Step 2: Run test to verify it fails, then write minimal implementation**

```go
// internal/engine/validate.go
package engine

import (
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"sort"

	"projectgen/internal/compat"
)

type combination struct {
	Framework, DB, Auth, Secrets, Layout string
	Tenancy, Temporal                    bool
	Entities                             []string
}

// combinationsToValidate generates one non-tenant combination per
// framework×db plus one tenant combination per fastapi×db where db is
// sqlalchemy-* (the only db compat.ValidateTenancyConsistency allows with
// tenancy=true, and — per compat.ValidateTenancyFrameworkSupport, round-6
// architect finding B5 — the only framework tenancy is wired for in this
// revision; generating a tenant combo for flask/litestar/robyn would
// violate that check exactly as it would violate ValidateTenancyConsistency
// to generate one with db=none, so it is excluded the same way, not
// merely skipped by accident). compat.ValidateTenancyConsistency is a
// biconditional (spec §16): tenancy=true requires auth=authentik,
// secrets=openbao, and db=sqlalchemy-*; tenancy=false requires
// auth=self-hosted and secrets=none (authentik/openbao's own ordinary
// content is itself tenant-scoped, so they are rejected outright when
// tenancy=false, not merely "unnecessary"). Auth/secrets are therefore
// fixed per branch, not cycled — cycling them independently (as an
// earlier revision did) made half the non-tenant combinations
// inconsistent by construction. Layout and temporal still cycle on
// independent counters since neither is constrained by the tenancy
// biconditional, so every generated combination is guaranteed consistent
// by construction rather than filtered after the fact.
func combinationsToValidate() []combination {
	frameworks := make([]string, 0, len(compat.Frameworks))
	for fw := range compat.Frameworks {
		frameworks = append(frameworks, fw)
	}
	sort.Strings(frameworks)

	var combos []combination
	temporalIdx := 0
	for _, fw := range frameworks {
		info := compat.Frameworks[fw]
		dbs := append([]string(nil), info.ValidDBs...)
		sort.Strings(dbs)
		layouts := append([]string(nil), info.ValidLayouts...)
		sort.Strings(layouts)

		for dbIdx, db := range dbs {
			nonTenant := combination{
				Framework: fw, DB: db,
				Auth: "self-hosted", Secrets: "none",
				Layout: layouts[dbIdx%len(layouts)], Tenancy: false, Temporal: temporalIdx%2 == 0,
			}
			temporalIdx++
			combos = append(combos, nonTenant)

			if fw == "fastapi" && (db == "sqlalchemy-postgres" || db == "sqlalchemy-mysql") {
				tenant := combination{
					Framework: fw, DB: db, Auth: "authentik", Secrets: "openbao",
					Layout: layouts[dbIdx%len(layouts)], Tenancy: true, Temporal: temporalIdx%2 == 0,
					Entities: []string{"team"},
				}
				temporalIdx++
				combos = append(combos, tenant)
			}
		}
	}
	return combos
}

func ValidateAllCombinations(templatesFS fs.FS, smokeCheckScript string) []error {
	var errs []error
	for _, c := range combinationsToValidate() {
		bc := BuildContext{
			ProjectName: "validate", Framework: c.Framework, DB: c.DB, AuthAdapter: c.Auth,
			SecretsAdapter: c.Secrets, Layout: c.Layout, Tenancy: c.Tenancy, Temporal: c.Temporal,
			Entities: c.Entities,
		}
		dir, err := os.MkdirTemp("", "projectgen-validate-*")
		if err != nil {
			errs = append(errs, err)
			continue
		}
		target := filepath.Join(dir, "out")
		if err := Generate(templatesFS, bc, target); err != nil {
			errs = append(errs, fmt.Errorf("%+v: generate: %w", c, err))
			os.RemoveAll(dir)
			continue
		}
		if smokeCheckScript != "" {
			cmd := exec.Command(smokeCheckScript, target)
			if out, err := cmd.CombinedOutput(); err != nil {
				errs = append(errs, fmt.Errorf("%+v: smoke check: %w\n%s", c, err, out))
			}
		}
		os.RemoveAll(dir)
	}
	return errs
}
```

- [ ] **Step 3: Run tests, wrap as a standalone command, commit**

```go
// cmd/validate-templates/main.go
package main

import (
	"fmt"
	"os"
	"path/filepath"

	"projectgen/internal/engine"
	"projectgen/templates"
)

func main() {
	engine.RegisterFastAPIComposition(templates.FS)
	engine.RegisterFlaskComposition(templates.FS)
	engine.RegisterLitestarComposition(templates.FS)
	engine.RegisterDjangoComposition(templates.FS)
	engine.RegisterRobynComposition(templates.FS)

	scriptPath, _ := filepath.Abs("scripts/smoke_check.sh")
	errs := engine.ValidateAllCombinations(templates.FS, scriptPath)
	if len(errs) == 0 {
		fmt.Println("all framework/db/layout combinations rendered and booted successfully")
		return
	}
	for _, err := range errs {
		fmt.Fprintln(os.Stderr, err)
	}
	os.Exit(1)
}
```

```bash
go test ./...
git add internal/engine/validate.go internal/engine/validate_test.go cmd/validate-templates
git commit -m "Add deterministic combination validator that runs the real smoke check"
```

---

### Task 37: CI workflow

**Files:** `.github/workflows/generator-ci.yml`

- [ ] **Step 1: Write and commit the workflow**

```yaml
name: generator-ci

on: [push, pull_request]

jobs:
  go-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with: { go-version: "1.22" }
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: go build ./...
      - run: go test ./...
      - run: go run ./cmd/validate-templates

  golden-smoke:
    runs-on: ubuntu-latest
    needs: go-test
    strategy:
      matrix:
        fixture:
          - fastapi-multitenant-feature-first
          - fastapi-nontenant-layer-first
          - flask-nontenant-feature-first
          - litestar-nontenant-feature-first
          - django-nontenant-feature-first
          - fastapi-mysql-feature-first
          - fastapi-mongodb-feature-first
          - robyn-nontenant-feature-first
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: ./scripts/smoke_check.sh internal/engine/testdata/golden/${{ matrix.fixture }}
```

No `|| true` anywhere.

```bash
git add .github/workflows/generator-ci.yml
git commit -m "Add CI: Go build/test/validate, plus real per-fixture Python boot checks"
```

---

## Final Self-Review Notes (for the executing agent)

- Every kernel axis's `protocol/dishka/` fragment is written **once** and
  consumed by every framework whose `compat.ProtocolsFor` includes
  `"dishka"` — never clone a fragment across framework directories.
  Finding a `cp` loop targeting a framework-named directory anywhere in a
  later change is a sign the protocol model has regressed to Rev 2's.
- A kernel axis's inbound HTTP code (routes, presenters, and the Dishka
  `Provider` that wires them) belongs under `protocol/<protocol>/`, not
  under the axis's ordinary content — verify this by checking whether the
  file imports the web framework directly before deciding where it goes.
- The same applies to any file that imports `dishka` itself, even with no
  web-framework import at all (round-6 critic Critical #1): `DbProvider`,
  `AuthentikProvider`, `OpenBAOProvider`, and `TemporalProvider` all
  import only `dishka`, no web framework, and all four were found as
  ordinary content in an earlier draft — rendering unconditionally into
  Django/Robyn projects that never install `dishka`. The test is "does
  this module import a package no `db=none`/`auth=self-hosted`/
  `secrets=none`/`temporal=off` combination is guaranteed to install",
  not "does this module import FastAPI specifically."
- `team` requires `tenancy=true`, `auth=authentik`, and `framework=fastapi`
  by explicit, enforced constraint (`compat.EntityRequirements`) — this
  is a real domain-fit fact about the demo entity, verified against the
  live codebase, not a workaround. `tenancy=true` itself now carries the
  same kind of framework constraint (`compat.ValidateTenancyFrameworkSupport`,
  Task 3) — an axis, not just an entity, can require a specific framework.
- Per the user's requested review process: this revision is to be sent
  through `oh-my-claudecode:critic` and `oh-my-claudecode:architect`
  again, iterating until both converge, before execution begins.
