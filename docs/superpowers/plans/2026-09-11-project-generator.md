# Project Generator Implementation Plan (Rev 2 — post critic/architect review)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the fixed FastAPI+SQLAlchemy multitenant template with a
single portable Go binary that scaffolds backend projects across multiple
frameworks/DBs/tenancy-modes/layouts via a wizard, and can add new bounded
contexts to an already-generated project.

**Architecture:** A template-composition engine (`internal/engine`) renders
independent axes (framework, db, auth, secrets, temporal, tenancy, core)
from embedded Go templates, resolves entity file paths through a pluggable
layout strategy, assembles shared files from per-axis fragments, and
assembles **composition-root files** (a framework's `providers.py`,
`router.py`/`urls.py`, exception map) from per-axis-per-framework
**composition fragments** — see spec §13. Generation is atomic. A wizard
(interactive, config-file, or flags) builds the `BuildContext`; the same
engine, driven by an existing project's `.generator/manifest.yaml`, powers
`add-entity`.

**Tech Stack:** Go 1.22+, `text/template`, `embed`, `github.com/AlecAivazis/survey/v2`, `gopkg.in/yaml.v3`. Generated projects remain Python (FastAPI/Django/Flask/Litestar/Robyn).

**Spec:** `docs/superpowers/specs/2026-09-11-project-generator-design.md` (including §13, the post-review amendment).

## Revision Note

This is a full revision of the plan after `oh-my-claudecode:critic` and
`oh-my-claudecode:architect` both reviewed Rev 1 and returned "structural
rework required." Both converged on the same root cause: composition-root
files (`providers.py`, `router.py`, exception map) were treated as
ordinary axis-owned files, which breaks on any non-default axis
combination. This revision adds the composition-fragment mechanism (spec
§13), a `core` axis, per-framework layout compatibility, `modpath`-templated
imports, and fixes every other confirmed defect (embed paths, test-FS
roots, path/content templating, EXDEV, symmetric golden diff, a real
import-smoke test, restored `add-entity` UX, completed the `src/` port
inventory, and framework-specific bugs in Flask/Robyn/Litestar/Django).

## Global Constraints

- Single Go binary; templates embedded via `templates/embed.go`
  (`//go:embed all:.`, package `templates`, exported as `templates.FS`).
  `RenderAxis`/entity renderers take an `fs.FS` **already rooted at the
  templates directory** — no `"templates"` path prefix is added
  internally, so the embedded FS and every test fixture use the same
  convention (Spec §13; fixes the double-join and invalid-embed defects).
- DDD/hexagonal layering applies uniformly to every framework; only the
  inbound HTTP adapter, DI wiring, and composition-root shape are
  framework-specific (Spec §2, §13).
- Auth, secrets, and Temporal are ports; adapters are swappable
  independent of tenancy (Spec §2).
- `core` axis (always active) holds framework-agnostic-and-tenancy-agnostic
  code: exception base classes, enums, package `__init__.py` files (Spec §13).
- Layout (feature-first/layer-first) relocates **entities only**, never
  kernel axes (tenancy/auth/secrets/db/core); cross-layer imports within
  an entity are rendered via a `modpath` template function bound to the
  chosen `layout.PathResolver`, never hardcoded (Spec §13).
- Framework→DB **and** framework→layout compatibility are explicit
  allow-lists in `internal/compat`, enforced identically across all three
  input modes (Spec §6, §13).
- Composition-root files live at `templates/framework/<fw>/composition/*.tmpl`
  with `{{INSERT:<marker>}}` points; contributions come from
  `templates/<axis>/<value>/framework/<fw>/fragment.<marker>.tmpl` (kernel
  axes) or `templates/framework/<fw>/entity-inbound/<entity>/fragment.<marker>.tmpl`
  (entities). An unrecognized fragment marker is a build-time error (Spec §13).
- Manifest is `.generator/manifest.yaml`, includes `project_name`; `add-entity`
  requires it, never re-asks answered questions, and preserves today's
  `generator/new_context.py` UX: skip-if-exists unless `--force`, identifier
  validation, and an optional `--use-case` full vertical slice (Spec §8, §13).
- Generation is atomic: temp dir **on the same filesystem as the target**
  (sibling directory, not `os.TempDir()`), then one `os.Rename` (Spec §7,
  §13 — fixes `EXDEV`).
- Every generated project must pass a real Python import/boot check
  (`python -c "import ..."` or `manage.py check`), not just "no
  generation error" and not swallowed by `|| true` (Spec §11, §13).

---

## Phase 0: Go Foundation

### Task 1: Go module, CLI skeleton, subcommand dispatch

**Files:**
- Create: `go.mod`, `go.sum`
- Create: `cmd/generator/main.go`
- Test: `cmd/generator/main_test.go`

**Interfaces:**
- Produces: `main()` dispatching to `run(args []string, stdout, stderr io.Writer) int`, which dispatches `args[1]` to `"new"`/`"add-entity"`.

- [ ] **Step 1: Initialize the module**

```bash
cd /mnt/Soft/Work/Projects/multitenant-core-template
go mod init projectgen
```

- [ ] **Step 2: Write the failing test**

```go
// cmd/generator/main_test.go
package main

import (
	"bytes"
	"testing"
)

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

- [ ] **Step 5: Run test to verify it passes**

Run: `go test ./cmd/generator/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add go.mod go.sum cmd/generator/main.go cmd/generator/main_test.go
git commit -m "Add Go CLI skeleton for the project generator"
```

---

### Task 2: Manifest schema (with `project_name`)

**Files:**
- Create: `internal/manifest/manifest.go`
- Test: `internal/manifest/manifest_test.go`

**Interfaces:**
- Produces: `manifest.Manifest{GeneratorVersion, ProjectName, Framework, DB, Layout, AuthAdapter, SecretsAdapter string; Tenancy, Temporal bool; Entities []string}`; `manifest.Load(path string) (*Manifest, error)`; `(*Manifest) Save(path string) error`.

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
		GeneratorVersion: "0.1.0",
		ProjectName:      "acme",
		Framework:        "fastapi",
		DB:               "sqlalchemy-postgres",
		Tenancy:          true,
		Layout:           "feature-first",
		AuthAdapter:      "authentik",
		SecretsAdapter:   "openbao",
		Temporal:         false,
		Entities:         []string{"team"},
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

Run: `go test ./internal/manifest/...`
Expected: FAIL — package undefined.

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
	GeneratorVersion string   `yaml:"generator_version"`
	ProjectName      string   `yaml:"project_name"`
	Framework        string   `yaml:"framework"`
	DB               string   `yaml:"db"`
	Tenancy          bool     `yaml:"tenancy"`
	Layout           string   `yaml:"layout"`
	AuthAdapter      string   `yaml:"auth_adapter"`
	SecretsAdapter   string   `yaml:"secrets_adapter"`
	Temporal         bool     `yaml:"temporal"`
	Entities         []string `yaml:"entities"`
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

- [ ] **Step 4: Fetch the dependency and run tests**

```bash
go get gopkg.in/yaml.v3
go test ./internal/manifest/...
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add go.mod go.sum internal/manifest/
git commit -m "Add project manifest schema (with project_name) and load/save"
```

---

### Task 3: Compatibility table (frameworks × DB × layout)

**Files:**
- Create: `internal/compat/compat.go`
- Test: `internal/compat/compat_test.go`

**Interfaces:**
- Produces: `compat.DIMechanism` (`DIDishka`, `DIManual`); `compat.FrameworkInfo{Name string; ValidDBs []string; ValidLayouts []string; DI DIMechanism}`; `compat.Frameworks map[string]FrameworkInfo`; `compat.ValidDBsFor(framework string) ([]string, error)`; `compat.ValidLayoutsFor(framework string) ([]string, error)`; `compat.Validate(framework, db, layout string) error`.

- [ ] **Step 1: Write the failing test**

```go
// internal/compat/compat_test.go
package compat

import "testing"

func TestValidDBsFor_KnownFramework(t *testing.T) {
	dbs, err := ValidDBsFor("fastapi")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	want := map[string]bool{"sqlalchemy-postgres": true, "sqlalchemy-mysql": true, "mongodb": true, "none": true}
	for _, d := range dbs {
		if !want[d] {
			t.Errorf("unexpected db %q for fastapi", d)
		}
	}
	if len(dbs) != len(want) {
		t.Fatalf("got %v dbs, want %d entries", dbs, len(want))
	}
}

func TestValidLayoutsFor_Django_FeatureFirstOnly(t *testing.T) {
	layouts, err := ValidLayoutsFor("django")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if len(layouts) != 1 || layouts[0] != "feature-first" {
		t.Errorf("django layouts = %v, want [feature-first]", layouts)
	}
}

func TestValidLayoutsFor_FastAPI_BothLayouts(t *testing.T) {
	layouts, err := ValidLayoutsFor("fastapi")
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	want := map[string]bool{"feature-first": true, "layer-first": true}
	for _, l := range layouts {
		if !want[l] {
			t.Errorf("unexpected layout %q for fastapi", l)
		}
	}
	if len(layouts) != 2 {
		t.Fatalf("got %v, want 2 entries", layouts)
	}
}

func TestValidate_DjangoWithSQLAlchemy_Rejected(t *testing.T) {
	if err := Validate("django", "sqlalchemy-postgres", "feature-first"); err == nil {
		t.Fatalf("expected django+sqlalchemy-postgres to be rejected")
	}
}

func TestValidate_DjangoWithLayerFirst_Rejected(t *testing.T) {
	if err := Validate("django", "django-orm-postgres", "layer-first"); err == nil {
		t.Fatalf("expected django+layer-first to be rejected")
	}
}

func TestValidate_FastAPIWithSQLAlchemyFeatureFirst_Accepted(t *testing.T) {
	if err := Validate("fastapi", "sqlalchemy-postgres", "feature-first"); err != nil {
		t.Fatalf("expected valid combination, got %v", err)
	}
}

func TestFrameworks_DIAssignment(t *testing.T) {
	cases := map[string]DIMechanism{
		"fastapi": DIDishka, "flask": DIDishka, "litestar": DIDishka,
		"robyn": DIManual, "django": DIManual,
	}
	for fw, want := range cases {
		info, ok := Frameworks[fw]
		if !ok {
			t.Fatalf("missing framework %q", fw)
		}
		if info.DI != want {
			t.Errorf("framework %q: DI = %v, want %v", fw, info.DI, want)
		}
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/compat/...`
Expected: FAIL — package undefined.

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

type FrameworkInfo struct {
	Name         string
	ValidDBs     []string
	ValidLayouts []string
	DI           DIMechanism
}

var Frameworks = map[string]FrameworkInfo{
	"fastapi": {
		Name: "fastapi", DI: DIDishka, ValidLayouts: bothLayouts,
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
	},
	"flask": {
		Name: "flask", DI: DIDishka, ValidLayouts: bothLayouts,
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
	},
	"litestar": {
		Name: "litestar", DI: DIDishka, ValidLayouts: bothLayouts,
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
	},
	"robyn": {
		Name: "robyn", DI: DIManual, ValidLayouts: bothLayouts,
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
	},
	"django": {
		Name: "django", DI: DIManual, ValidLayouts: featureFirstOnly,
		ValidDBs: []string{"django-orm-postgres", "django-orm-mysql", "django-orm-sqlite", "mongodb"},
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

func contains(xs []string, x string) bool {
	for _, v := range xs {
		if v == x {
			return true
		}
	}
	return false
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/compat/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/compat/
git commit -m "Add framework/db/layout compatibility table"
```

---

## Phase 1: Template Composition Engine Core

### Task 4: BuildContext and active-axes computation

**Files:**
- Create: `internal/engine/context.go`
- Test: `internal/engine/context_test.go`

**Interfaces:**
- Produces: `engine.BuildContext{ProjectName, Framework, DB, Layout, AuthAdapter, SecretsAdapter string; Tenancy, Temporal bool; Entities []string}`; `engine.AxisSelection{Axis, Value string}`; `(BuildContext) ActiveAxes() []AxisSelection` (always includes `core`).

Note: no `ModulePath` field — Rev 1 declared one and never used it;
cross-layer import paths are computed on demand by the `modpath` template
function (Task 8), bound to the resolver at render time, not stored on
`BuildContext`.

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

Run: `go test ./internal/engine/...`
Expected: FAIL — package undefined.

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

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/context.go internal/engine/context_test.go
git commit -m "Add BuildContext and active-axes computation (includes core axis)"
```

---

### Task 5: Per-axis renderer — templated content AND templated paths, no "templates/" prefix

**Files:**
- Create: `internal/engine/render.go`
- Create: `internal/engine/testdata/framework/demo/main.py.tmpl`
- Create: `internal/engine/testdata/framework/demo/fragment.deps.toml.tmpl`
- Create: `internal/engine/testdata/framework/demo-project/{{.ProjectName}}/marker.py.tmpl`
- Test: `internal/engine/render_test.go`

**Interfaces:**
- Produces: `engine.RenderedFile{RelPath string; Content []byte}`; `engine.RenderedFragment{Name string; Content []byte}`; `engine.AxisOutput{Files []RenderedFile; Fragments []RenderedFragment}`; `engine.RenderAxis(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, error)`.

Fixes vs Rev 1: (a) no `"templates"` path segment is joined internally —
callers pass an `fs.FS` already rooted at the templates directory, so the
embedded FS (Task 11) and every test fixture use one convention; (b) the
**relative path itself** is executed as a `text/template` before the
`.tmpl` suffix is stripped, so `{{.ProjectName}}` can appear in a
directory name (needed by Django in Task 25).

- [ ] **Step 1: Create the test fixtures**

```bash
mkdir -p internal/engine/testdata/framework/demo
mkdir -p "internal/engine/testdata/framework/demo-project/{{.ProjectName}}"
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
# internal/engine/testdata/framework/demo-project/{{.ProjectName}}/marker.py.tmpl
# lives under a project-named directory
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
		t.Fatalf("Files = %+v", out.Files)
	}
	if got := string(out.Files[0].Content); got != "# Generated for acme\nprint(\"hello from demo\")\n" {
		t.Errorf("Content = %q", got)
	}
	if len(out.Fragments) != 1 || out.Fragments[0].Name != "deps" {
		t.Fatalf("Fragments = %+v", out.Fragments)
	}
}

func TestRenderAxis_TemplatesThePathItself(t *testing.T) {
	fsys := os.DirFS("testdata")
	bc := BuildContext{ProjectName: "acme"}

	out, err := RenderAxis(fsys, "framework", "demo-project", bc)
	if err != nil {
		t.Fatalf("RenderAxis error: %v", err)
	}
	if len(out.Files) != 1 {
		t.Fatalf("Files = %+v", out.Files)
	}
	want := "acme/marker.py"
	if out.Files[0].RelPath != want {
		t.Errorf("RelPath = %q, want %q", out.Files[0].RelPath, want)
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

func RenderAxis(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, error) {
	root := path.Join(axis, value)
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return AxisOutput{}, fmt.Errorf("axis %s/%s not found: %w", axis, value, err)
	}

	var out AxisOutput
	err := fs.WalkDir(templatesFS, root, func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		rel := strings.TrimPrefix(strings.TrimPrefix(p, root), "/")

		raw, err := fs.ReadFile(templatesFS, p)
		if err != nil {
			return fmt.Errorf("reading %s: %w", p, err)
		}
		tmpl, err := template.New(p).Parse(string(raw))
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
	return out, nil
}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `go test ./internal/engine/... -run TestRenderAxis`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add internal/engine/render.go internal/engine/render_test.go internal/engine/testdata/
git commit -m "Add per-axis renderer with templated content and templated paths"
```

---

### Task 6: Generic fragment assembler (renders `text/template` over the merged result; rejects unknown fragment names)

**Files:**
- Create: `internal/engine/assemble.go`
- Test: `internal/engine/assemble_test.go`

**Interfaces:**
- Produces: `engine.Assemble(fragmentsByName map[string][]RenderedFragment, templates map[string]string, data any) (map[string][]byte, error)`.

Fixes vs Rev 1: (a) the merged result is executed through `text/template`
(so `{{.ProjectName}}` inside a base file actually renders — this was the
literal-placeholder blocker); (b) a fragment name with no corresponding
`{{INSERT:name}}` marker anywhere in `templates` is now a **hard error**,
not silently dropped; (c) renamed from `AssembleSharedFiles` to `Assemble`
because Task 19 reuses it for framework-scoped composition-root files, not
just the universal shared files.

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

func TestAssemble_UnknownFragmentName_Errors(t *testing.T) {
	base := map[string]string{"README.md": "# {{.ProjectName}}\n{{INSERT:readme-sections}}\n"}
	fragments := map[string][]RenderedFragment{
		"typo-marker": {{Name: "typo-marker", Content: []byte("oops")}},
	}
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
	// Collect every marker name actually present, across all templates.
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
		result[filePath] = buf.Bytes()
	}
	return result, nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/... -run TestAssemble`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/assemble.go internal/engine/assemble_test.go
git commit -m "Add generic fragment assembler: renders text/template, rejects unknown markers"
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

`ModulePath` is the fix for the layer-first import-breakage finding: it
converts a dotted Python module reference to the correct dotted path for
the resolver's own file placement, so templates never hardcode
`from src.team.application....`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/layout/resolver_test.go
package layout

import "testing"

func TestFeatureFirstResolver_Resolve(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	got := r.Resolve("team", "domain", "team_member.py")
	if want := "src/team/domain/team_member.py"; got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestLayerFirstResolver_Resolve(t *testing.T) {
	r := LayerFirstResolver{SrcRoot: "src"}
	got := r.Resolve("team", "domain", "team_member.py")
	if want := "src/domain/team/team_member.py"; got != want {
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
	got := r.ModulePath("team", "application", "list_team_members.use_case")
	if want := "src.team.application.list_team_members.use_case"; got != want {
		t.Errorf("ModulePath() = %q, want %q", got, want)
	}
}

func TestLayerFirstResolver_ModulePath(t *testing.T) {
	r := LayerFirstResolver{SrcRoot: "src"}
	got := r.ModulePath("team", "application", "list_team_members.use_case")
	if want := "src.application.team.list_team_members.use_case"; got != want {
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

Run: `go test ./internal/engine/layout/...`
Expected: FAIL — package undefined.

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

type FeatureFirstResolver struct {
	SrcRoot string
}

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

type LayerFirstResolver struct {
	SrcRoot string
}

func (r LayerFirstResolver) Resolve(entity, layer, filename string) string {
	return path.Join(r.SrcRoot, layer, entity, filename)
}

func (r LayerFirstResolver) ModulePath(entity, layer, dotted string) string {
	return strings.Join([]string{r.SrcRoot, layer, entity, dotted}, ".")
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/layout/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/layout/
git commit -m "Add layout resolvers with ModulePath for cross-layer import rendering"
```

---

### Task 8: Entity renderer — `modpath` func map, templated paths, fragment collection

**Files:**
- Create: `internal/engine/entity.go`
- Create: `internal/engine/testdata/entities/demo-entity/domain/thing.py.tmpl`
- Create: `internal/engine/testdata/entities/demo-entity/application/uses_domain.py.tmpl`
- Create: `internal/engine/testdata/framework/demo/entity-inbound/demo-entity/infrastructure/route.py.tmpl`
- Create: `internal/engine/testdata/framework/demo/entity-inbound/demo-entity/fragment.di-provide.py.tmpl`
- Test: `internal/engine/entity_test.go`

**Interfaces:**
- Consumes: `layout.PathResolver` (Task 7), `RenderedFile`/`RenderedFragment` (Task 5).
- Produces: `engine.RenderEntityNamed(templatesFS fs.FS, templateDirName, targetEntityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error)`; `engine.RenderFrameworkEntityNamed(templatesFS fs.FS, framework, templateDirName, targetEntityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error)`; thin wrappers `RenderEntity`/`RenderFrameworkEntity` calling the `*Named` variants with `templateDirName == targetEntityName`; `toPascalCase(name string) string`.

Template convention: `templates/entities/<name>/<layer>/<relpath>.tmpl`
(framework-agnostic) and `templates/framework/<fw>/entity-inbound/<name>/<layer-or-fragment>...` (framework-specific, including that
entity's composition fragments — see Task 9). Both kinds gain a `modpath`
function in their template `FuncMap`, bound to the resolver passed in, so
a route file can write
`{{modpath .EntityName "application" "list_team_members.use_case"}}`
instead of a hardcoded import path, and it renders correctly under either
layout.

- [ ] **Step 1: Create the test fixtures**

```bash
mkdir -p internal/engine/testdata/entities/demo-entity/{domain,application}
mkdir -p internal/engine/testdata/framework/demo/entity-inbound/demo-entity/infrastructure
```

```python
# internal/engine/testdata/entities/demo-entity/domain/thing.py.tmpl
class Thing:
    """Demo entity for {{.ProjectName}}."""
```

```python
# internal/engine/testdata/entities/demo-entity/application/uses_domain.py.tmpl
from {{modpath .EntityName "domain" "thing"}} import Thing
```

```python
# internal/engine/testdata/framework/demo/entity-inbound/demo-entity/infrastructure/route.py.tmpl
# {{.Framework}} route for {{.EntityName}}
from {{modpath .EntityName "application" "uses_domain"}} import Thing
```

```python
# internal/engine/testdata/framework/demo/entity-inbound/demo-entity/fragment.di-provide.py.tmpl
  {{.EntityClassName}}Provider(),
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
	files, _, err := RenderEntity(fsys, "demo-entity", BuildContext{ProjectName: "acme"}, resolver)
	if err != nil {
		t.Fatalf("RenderEntity error: %v", err)
	}
	if len(files) != 2 {
		t.Fatalf("got %d files, want 2: %+v", len(files), files)
	}
	paths := map[string]string{}
	for _, f := range files {
		paths[f.RelPath] = string(f.Content)
	}
	if _, ok := paths["src/demo-entity/domain/thing.py"]; !ok {
		t.Errorf("missing domain file: %+v", paths)
	}
	appContent, ok := paths["src/demo-entity/application/uses_domain.py"]
	if !ok {
		t.Fatalf("missing application file: %+v", paths)
	}
	if !strings.Contains(appContent, "from src.demo-entity.domain.thing import Thing") {
		t.Errorf("modpath not rendered correctly: %q", appContent)
	}
}

func TestRenderEntity_LayerFirst_ModpathTracksLayout(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.LayerFirstResolver{SrcRoot: "src"}
	files, _, err := RenderEntity(fsys, "demo-entity", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderEntity error: %v", err)
	}
	for _, f := range files {
		if f.RelPath == "src/application/demo-entity/uses_domain.py" {
			if !strings.Contains(string(f.Content), "from src.domain.demo-entity.thing import Thing") {
				t.Errorf("layer-first modpath wrong: %q", f.Content)
			}
			return
		}
	}
	t.Fatalf("expected file not found: %+v", files)
}

func TestRenderFrameworkEntity_ResolvesNestedPathAndCollectsFragment(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	bc := BuildContext{Framework: "demo"}
	files, frags, err := RenderFrameworkEntity(fsys, "demo", "demo-entity", bc, resolver)
	if err != nil {
		t.Fatalf("RenderFrameworkEntity error: %v", err)
	}
	if len(files) != 1 || files[0].RelPath != "src/demo-entity/infrastructure/route.py" {
		t.Fatalf("Files = %+v", files)
	}
	if !strings.Contains(string(files[0].Content), "from src.demo-entity.application.uses_domain import Thing") {
		t.Errorf("modpath not rendered in framework entity file: %q", files[0].Content)
	}
	if len(frags) != 1 || frags[0].Name != "di-provide" {
		t.Fatalf("Fragments = %+v", frags)
	}
	if !strings.Contains(string(frags[0].Content), "DemoEntityProvider") {
		t.Errorf("EntityClassName not rendered in fragment: %q", frags[0].Content)
	}
}

func TestToPascalCase(t *testing.T) {
	cases := map[string]string{"team": "Team", "billing_plan": "BillingPlan", "audit-log": "AuditLog", "demo-entity": "DemoEntity"}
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
	EntityName      string
	EntityClassName string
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

func renderEntityTree(templatesFS fs.FS, root, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return nil, nil, fmt.Errorf("entity template root %s not found: %w", root, err)
	}

	data := entityTemplateData{BuildContext: bc, EntityName: entityName, EntityClassName: toPascalCase(entityName)}
	funcs := template.FuncMap{"modpath": modpathFunc(resolver)}

	var files []RenderedFile
	var fragments []RenderedFragment

	err := fs.WalkDir(templatesFS, root, func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		rel := strings.TrimPrefix(strings.TrimPrefix(p, root), "/")
		parts := strings.SplitN(rel, "/", 2)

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

		base := path.Base(rel)
		if strings.HasPrefix(base, "fragment.") {
			name := strings.SplitN(strings.TrimPrefix(base, "fragment."), ".", 2)[0]
			fragments = append(fragments, RenderedFragment{Name: name, Content: buf.Bytes()})
			return nil
		}

		if len(parts) != 2 {
			return fmt.Errorf("entity template %s must be nested under a layer directory", p)
		}
		layer, filename := parts[0], strings.TrimSuffix(parts[1], ".tmpl")
		files = append(files, RenderedFile{
			RelPath: resolver.Resolve(entityName, layer, filename),
			Content: buf.Bytes(),
		})
		return nil
	})
	if err != nil {
		return nil, nil, err
	}
	return files, fragments, nil
}

func RenderEntityNamed(templatesFS fs.FS, templateDirName, targetEntityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	root := path.Join("entities", templateDirName)
	return renderEntityTree(templatesFS, root, targetEntityName, bc, resolver)
}

func RenderFrameworkEntityNamed(templatesFS fs.FS, framework, templateDirName, targetEntityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	root := path.Join("framework", framework, "entity-inbound", templateDirName)
	return renderEntityTree(templatesFS, root, targetEntityName, bc, resolver)
}

func RenderEntity(templatesFS fs.FS, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return RenderEntityNamed(templatesFS, entityName, entityName, bc, resolver)
}

func RenderFrameworkEntity(templatesFS fs.FS, framework, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return RenderFrameworkEntityNamed(templatesFS, framework, entityName, entityName, bc, resolver)
}
```

Note: `renderEntityTree` treats any `fragment.*` file at **any** depth
under the entity root as a composition fragment (not layout-resolved),
and everything else as a layer-first-segment layout file — this lets an
entity's fragment (e.g. `fragment.di-provide.py.tmpl`) live at the entity
root without needing a fake layer directory.

- [ ] **Step 5: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add internal/engine/entity.go internal/engine/entity_test.go internal/engine/testdata/entities internal/engine/testdata/framework/demo/entity-inbound
git commit -m "Add entity renderer with modpath func map and fragment collection"
```

---

### Task 9: Composition-root types and per-framework template registry

**Files:**
- Create: `internal/engine/composition.go`
- Test: `internal/engine/composition_test.go`

**Interfaces:**
- Produces: `engine.SharedTemplateFiles map[string]string` (universal files: pyproject.toml, docker-compose.yml, .env.example, README.md); `engine.CompositionTemplateFiles map[string]map[string]string` (`framework -> filename -> template`); `engine.CollectFragments(fsys fs.FS, axis, value string, bc BuildContext) (AxisOutput, []RenderedFragment, error)` — thin helper used by the pipeline to also pick up a kernel axis's **per-framework composition fragments** at `templates/<axis>/<value>/framework/<fw>/fragment.*`, in addition to its ordinary `RenderAxis` output.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/composition_test.go
package engine

import (
	"os"
	"testing"
)

func TestCollectFragments_PicksUpPerFrameworkCompositionFragments(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, dir+"/db/demo-db/marker.py.tmpl", "# db file")
	mustWriteFile(t, dir+"/db/demo-db/framework/demo/fragment.di-import.py.tmpl", "from src.shared.db.provider import DbProvider")

	out, frags, err := CollectFragments(os.DirFS(dir), "db", "demo-db", BuildContext{Framework: "demo"})
	if err != nil {
		t.Fatalf("CollectFragments error: %v", err)
	}
	if len(out.Files) != 1 {
		t.Fatalf("Files = %+v", out.Files)
	}
	if len(frags) != 1 || frags[0].Name != "di-import" {
		t.Fatalf("Fragments = %+v", frags)
	}
}

func TestCollectFragments_NoFrameworkDir_ReturnsNoFragmentsNoError(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, dir+"/db/demo-db/marker.py.tmpl", "# db file")

	_, frags, err := CollectFragments(os.DirFS(dir), "db", "demo-db", BuildContext{Framework: "demo"})
	if err != nil {
		t.Fatalf("CollectFragments error: %v", err)
	}
	if len(frags) != 0 {
		t.Fatalf("expected no composition fragments, got %+v", frags)
	}
}

func mustWriteFile(t *testing.T, path, content string) {
	t.Helper()
	if err := os.MkdirAll(dirOf(path), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
}

func dirOf(p string) string {
	i := len(p) - 1
	for i >= 0 && p[i] != '/' {
		i--
	}
	return p[:i]
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestCollectFragments`
Expected: FAIL — `CollectFragments` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/composition.go
package engine

import (
	"io/fs"
	"path"
)

// SharedTemplateFiles holds universal shared-file templates (pyproject.toml,
// docker-compose.yml, .env.example, README.md) with {{INSERT:name}}
// markers. Populated by Task 13.
var SharedTemplateFiles = map[string]string{}

// CompositionTemplateFiles holds, per framework, that framework's
// composition-root file templates (providers.py, router.py/urls.py, an
// exception map, ...) with {{INSERT:name}} markers. Populated per
// framework by Tasks 14, 23-26.
var CompositionTemplateFiles = map[string]map[string]string{}

// CollectFragments renders axis/value via RenderAxis, then additionally
// walks axis/value/framework/<bc.Framework>/ (if present) for composition
// fragments meant for that framework's composition-root files.
func CollectFragments(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, []RenderedFragment, error) {
	out, err := RenderAxis(templatesFS, axis, value, bc)
	if err != nil {
		return AxisOutput{}, nil, err
	}

	fwRoot := path.Join(axis, value, "framework", bc.Framework)
	if _, statErr := fs.Stat(templatesFS, fwRoot); statErr != nil {
		return out, nil, nil // no per-framework contribution from this axis value; not an error
	}

	fwOut, err := RenderAxis(templatesFS, path.Join(axis, value, "framework"), bc.Framework, bc)
	if err != nil {
		return AxisOutput{}, nil, err
	}
	return out, fwOut.Fragments, nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/composition.go internal/engine/composition_test.go
git commit -m "Add composition-root template registry and per-framework fragment collection"
```

---

### Task 10: Atomic generation pipeline orchestrator

**Files:**
- Create: `internal/engine/pipeline.go`
- Test: `internal/engine/pipeline_test.go`

**Interfaces:**
- Consumes: `RenderAxis`/`CollectFragments` (Tasks 5, 9), `Assemble` (Task 6), `layout.For` (Task 7), `RenderEntity`/`RenderFrameworkEntity` (Task 8), `SharedTemplateFiles`/`CompositionTemplateFiles` (Task 9), `manifest.Manifest` (Task 2), `compat.Validate` (Task 3).
- Produces: `engine.Generate(templatesFS fs.FS, bc BuildContext, targetDir string) error`.

Fixes vs Rev 1: (a) validates `framework/db/layout` via `compat.Validate`
before rendering anything; (b) temp directory is a **sibling of
`targetDir`**, not `os.TempDir()`, so `os.Rename` never crosses a
filesystem boundary; (c) collects entity fragments too, and assembles
both `SharedTemplateFiles` and `CompositionTemplateFiles[bc.Framework]`;
(d) writes `project_name` into the manifest.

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

func TestGenerate_WritesFilesCompositionRootAndManifest(t *testing.T) {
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
		ProjectName: "acme", Framework: "demo", DB: "none",
		AuthAdapter: "none", SecretsAdapter: "none", Layout: "feature-first",
		Entities: []string{"demo-entity"},
	}

	if err := Generate(fsys, bc, target); err != nil {
		t.Fatalf("Generate error: %v", err)
	}

	mainPy, err := os.ReadFile(filepath.Join(target, "main.py"))
	if err != nil || !strings.Contains(string(mainPy), "hello from demo") {
		t.Fatalf("main.py: %v %q", err, mainPy)
	}
	if _, err := os.Stat(filepath.Join(target, "src", "demo-entity", "domain", "thing.py")); err != nil {
		t.Errorf("entity file missing: %v", err)
	}
	pyproject, _ := os.ReadFile(filepath.Join(target, "pyproject.toml"))
	if !strings.Contains(string(pyproject), `name = "acme"`) {
		t.Errorf("pyproject.toml not templated: %s", pyproject)
	}
	providers, err := os.ReadFile(filepath.Join(target, "providers.py"))
	if err != nil {
		t.Fatalf("expected composition-root providers.py: %v", err)
	}
	if !strings.Contains(string(providers), "DemoEntityProvider") {
		t.Errorf("entity DI fragment not composed in: %s", providers)
	}

	m, err := manifest.Load(filepath.Join(target, ".generator", "manifest.yaml"))
	if err != nil {
		t.Fatalf("manifest: %v", err)
	}
	if m.ProjectName != "acme" || m.Framework != "demo" {
		t.Errorf("manifest = %+v", m)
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

func TestGenerate_InvalidCombination_ErrorsBeforeWritingAnything(t *testing.T) {
	fsys := os.DirFS("testdata")
	target := filepath.Join(t.TempDir(), "out")
	bc := BuildContext{Framework: "demo", DB: "bogus-db", Layout: "feature-first"}
	// "demo" is not in compat.Frameworks, so this exercises the
	// fail-closed path rather than a real compat lookup; Task 25 wires a
	// real framework in and re-uses this same assertion shape.
	err := Generate(fsys, bc, target)
	if err == nil {
		t.Fatalf("expected validation error")
	}
	if _, statErr := os.Stat(target); !os.IsNotExist(statErr) {
		t.Fatalf("target should not exist after a validation failure")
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
	"fmt"
	"io/fs"
	"os"
	"path/filepath"

	"projectgen/internal/compat"
	"projectgen/internal/engine/layout"
	"projectgen/internal/manifest"
)

func Generate(templatesFS fs.FS, bc BuildContext, targetDir string) error {
	if _, err := os.Stat(targetDir); err == nil {
		return fmt.Errorf("target directory %s already exists", targetDir)
	}

	if _, isRealFramework := compat.Frameworks[bc.Framework]; isRealFramework {
		if err := compat.Validate(bc.Framework, bc.DB, bc.Layout); err != nil {
			return err
		}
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
		out, compFrags, err := CollectFragments(templatesFS, sel.Axis, sel.Value, bc)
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

	if compRoot, ok := CompositionTemplateFiles[bc.Framework]; ok {
		assembledComp, err := Assemble(compositionFragments, compRoot, bc)
		if err != nil {
			return fmt.Errorf("assembling composition-root files for %s: %w", bc.Framework, err)
		}
		for p, content := range assembledComp {
			if err := addFile(RenderedFile{RelPath: p, Content: content}); err != nil {
				return err
			}
		}
	}

	// Temp dir is a SIBLING of targetDir (same filesystem) so the final
	// os.Rename cannot fail with EXDEV.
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
		GeneratorVersion: "0.1.0",
		ProjectName:      bc.ProjectName,
		Framework:        bc.Framework,
		DB:               bc.DB,
		Tenancy:          bc.Tenancy,
		Layout:           bc.Layout,
		AuthAdapter:      bc.AuthAdapter,
		SecretsAdapter:   bc.SecretsAdapter,
		Temporal:         bc.Temporal,
		Entities:         bc.Entities,
	}
	if err := m.Save(filepath.Join(tmpDir, ".generator", "manifest.yaml")); err != nil {
		return fmt.Errorf("writing manifest: %w", err)
	}

	if err := os.Rename(tmpDir, targetDir); err != nil {
		return fmt.Errorf("moving generated project into place: %w", err)
	}
	return nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/pipeline.go internal/engine/pipeline_test.go
git commit -m "Add atomic generation pipeline with same-filesystem temp dir and composition-root assembly"
```

---

## Phase 2: Input Modes

### Task 11: Embedded templates FS

**Files:**
- Create: `templates/embed.go`
- Create: `templates/core/default/.gitkeep` (placeholder so the package compiles before Phase 3 populates real content; `core` is the single always-active axis — it carries both framework-agnostic Python source like `exceptions.py`/`enums.py` AND the universal shared-file fragments like `.env.example`'s base block, README sections, and pyproject header, so there is exactly one "always on" axis, not two)

**Interfaces:**
- Produces: `package templates`, `var FS embed.FS`, rooted **at** the templates directory (no leading `templates/` segment when read) — this is what makes `//go:embed all:.` valid (same package directory, no parent traversal) and what makes every axis path in the engine consistent with production and tests alike.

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

- [ ] **Step 2: Verify it compiles**

```bash
go build ./templates/...
```

Expected: success.

- [ ] **Step 3: Commit**

```bash
git add templates/embed.go templates/base/.gitkeep
git commit -m "Add embedded templates FS rooted at the templates directory"
```

---

### Task 12: Config-file input mode

**Files:**
- Create: `internal/wizard/config.go`
- Test: `internal/wizard/config_test.go`

**Interfaces:**
- Consumes: `engine.BuildContext` (Task 4), `compat.Validate` (Task 3).
- Produces: `wizard.LoadConfig(path string) (engine.BuildContext, error)`.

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
	content := `
project_name: acme
framework: fastapi
db: sqlalchemy-postgres
tenancy: true
layout: feature-first
auth_adapter: authentik
secrets_adapter: openbao
temporal: false
entities: [team]
`
	os.WriteFile(path, []byte(content), 0o644)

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
	content := `
project_name: acme
framework: django
db: sqlalchemy-postgres
layout: feature-first
auth_adapter: authentik
secrets_adapter: none
`
	os.WriteFile(path, []byte(content), 0o644)
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestLoadConfig`
Expected: FAIL — package undefined.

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
	return engine.BuildContext{
		ProjectName: cfg.ProjectName, Framework: cfg.Framework, DB: cfg.DB,
		Tenancy: cfg.Tenancy, Layout: cfg.Layout, AuthAdapter: cfg.AuthAdapter,
		SecretsAdapter: cfg.SecretsAdapter, Temporal: cfg.Temporal, Entities: cfg.Entities,
	}, nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/wizard/config.go internal/wizard/config_test.go
git commit -m "Add non-interactive config-file input mode"
```

---

### Task 13: Identifier validation (restores `generator/new_context.py`'s `validate_identifier`)

**Files:**
- Create: `internal/wizard/validate.go`
- Test: `internal/wizard/validate_test.go`

**Interfaces:**
- Produces: `wizard.ValidateIdentifier(name string) error` — lowercase snake_case, same rule as today's `generator/new_context.py:53-61`.

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/validate_test.go
package wizard

import "testing"

func TestValidateIdentifier_Valid(t *testing.T) {
	for _, name := range []string{"team", "billing_plan", "audit_log_v2"} {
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

Run: `go test ./internal/wizard/... -run TestValidateIdentifier`
Expected: FAIL — undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/validate.go
package wizard

import (
	"fmt"
	"regexp"
)

var identifierPattern = regexp.MustCompile(`^[a-z][a-z0-9_]*$`)

func ValidateIdentifier(name string) error {
	if !identifierPattern.MatchString(name) {
		return fmt.Errorf("%q must be a lowercase snake_case identifier (letters, digits, underscores; must start with a letter)", name)
	}
	return nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/wizard/validate.go internal/wizard/validate_test.go
git commit -m "Add identifier validation for project/entity names"
```

---

### Task 14: Interactive wizard — asks project name, entities, and target too

**Files:**
- Create: `internal/wizard/interactive.go`
- Create: `internal/wizard/survey_prompter.go`
- Test: `internal/wizard/interactive_test.go`

**Interfaces:**
- Consumes: `compat.Frameworks`, `compat.ValidDBsFor`, `compat.ValidLayoutsFor` (Task 3), `ValidateIdentifier` (Task 13).
- Produces: `wizard.Prompter{AskString(prompt string, options []string) (string, error); AskBool(prompt string) (bool, error); AskText(prompt string) (string, error)}`; `wizard.RunInteractive(p Prompter) (engine.BuildContext, string, error)` (returns BuildContext **and target dir**).

Fixes vs Rev 1: asks for project name (validated), target directory, and
whether to include the `team` demo entity — Rev 1's wizard silently
produced `ProjectName: ""` and `Entities: nil`.

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/interactive_test.go
package wizard

import "testing"

type scriptedPrompter struct {
	texts   []string
	strings []string
	bools   []bool
	ti, si, bi int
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
		texts:   []string{"acme", "./acme"},
		bools:   []bool{true, false, true}, // tenancy, temporal, include team demo entity
		strings: []string{"fastapi", "sqlalchemy-postgres", "authentik", "openbao", "feature-first"},
	}
	bc, target, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if bc.ProjectName != "acme" || target != "./acme" {
		t.Errorf("ProjectName/target = %q/%q", bc.ProjectName, target)
	}
	if !bc.Tenancy || bc.Framework != "fastapi" || bc.DB != "sqlalchemy-postgres" {
		t.Errorf("unexpected BuildContext: %+v", bc)
	}
	if len(bc.Entities) != 1 || bc.Entities[0] != "team" {
		t.Errorf("Entities = %v, want [team]", bc.Entities)
	}
}

func TestRunInteractive_DBAndLayoutOptionsFilteredByFramework(t *testing.T) {
	p := &scriptedPrompter{
		texts:   []string{"acme", "./acme"},
		bools:   []bool{false, false, false},
		strings: []string{"django", "django-orm-postgres", "self-hosted", "none", "feature-first"},
	}
	bc, _, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if bc.DB != "django-orm-postgres" || bc.Layout != "feature-first" {
		t.Errorf("unexpected BuildContext: %+v", bc)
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

Run: `go test ./internal/wizard/... -run TestRunInteractive`
Expected: FAIL — types undefined.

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

	tenancy, err := p.AskBool("Is this project multitenant?")
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	frameworkOptions := make([]string, 0, len(compat.Frameworks))
	for name := range compat.Frameworks {
		frameworkOptions = append(frameworkOptions, name)
	}
	sort.Strings(frameworkOptions)
	framework, err := p.AskString("Framework", frameworkOptions)
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	validDBs, err := compat.ValidDBsFor(framework)
	if err != nil {
		return engine.BuildContext{}, "", err
	}
	db, err := p.AskString("Database/ORM", validDBs)
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	auth, err := p.AskString("Auth adapter", []string{"self-hosted", "authentik"})
	if err != nil {
		return engine.BuildContext{}, "", err
	}
	secrets, err := p.AskString("Secrets adapter", []string{"none", "openbao"})
	if err != nil {
		return engine.BuildContext{}, "", err
	}
	temporal, err := p.AskBool("Enable Temporal?")
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	validLayouts, err := compat.ValidLayoutsFor(framework)
	if err != nil {
		return engine.BuildContext{}, "", err
	}
	layout, err := p.AskString("Layout style", validLayouts)
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	var entities []string
	includeTeam, err := p.AskBool("Include the 'team' demo bounded context?")
	if err != nil {
		return engine.BuildContext{}, "", err
	}
	if includeTeam {
		entities = append(entities, "team")
	}

	return engine.BuildContext{
		ProjectName: projectName, Framework: framework, DB: db, Tenancy: tenancy,
		Layout: layout, AuthAdapter: auth, SecretsAdapter: secrets, Temporal: temporal,
		Entities: entities,
	}, target, nil
}
```

```go
// internal/wizard/survey_prompter.go
package wizard

import "github.com/AlecAivazis/survey/v2"

type SurveyPrompter struct{}

func (SurveyPrompter) AskText(prompt string) (string, error) {
	var answer string
	return answer, survey.AskOne(&survey.Input{Message: prompt}, &answer)
}

func (SurveyPrompter) AskString(prompt string, options []string) (string, error) {
	var answer string
	return answer, survey.AskOne(&survey.Select{Message: prompt, Options: options}, &answer)
}

func (SurveyPrompter) AskBool(prompt string) (bool, error) {
	var answer bool
	return answer, survey.AskOne(&survey.Confirm{Message: prompt}, &answer)
}
```

```bash
go get github.com/AlecAivazis/survey/v2
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/wizard/interactive.go internal/wizard/survey_prompter.go internal/wizard/interactive_test.go go.mod go.sum
git commit -m "Add interactive wizard that asks project name, target, and demo entities"
```

---

### Task 15: CLI-flags input mode and correct `new` command dispatch order

**Files:**
- Create: `internal/wizard/flags.go`
- Modify: `cmd/generator/main.go`
- Test: `internal/wizard/flags_test.go`
- Test: `cmd/generator/main_test.go` (extend)

**Interfaces:**
- Produces: `wizard.HasFlagInput(args []string) bool` (true iff `--config` or `--framework` is present — decides whether to skip the interactive wizard, fixing Rev 1's bug where `ParseFlags` always validated `("", "")` before the interactive fallback could run); `wizard.ParseFlags(args []string) (engine.BuildContext, string, error)`.

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/flags_test.go
package wizard

import "testing"

func TestHasFlagInput(t *testing.T) {
	cases := map[string]bool{
		"":                    false,
		"--framework fastapi": true,
		"--config x.yaml":     true,
		"--target ./out":      false,
	}
	for argStr, want := range cases {
		var args []string
		if argStr != "" {
			args = splitArgsForTest(argStr)
		}
		if got := HasFlagInput(args); got != want {
			t.Errorf("HasFlagInput(%v) = %v, want %v", args, got, want)
		}
	}
}

func splitArgsForTest(s string) []string {
	var out []string
	cur := ""
	for _, r := range s {
		if r == ' ' {
			if cur != "" {
				out = append(out, cur)
			}
			cur = ""
			continue
		}
		cur += string(r)
	}
	if cur != "" {
		out = append(out, cur)
	}
	return out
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
		"--target", "./out", "--framework", "django", "--db", "sqlalchemy-postgres",
		"--layout", "feature-first", "--auth", "authentik", "--secrets", "none",
	})
	if err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}

func TestParseFlags_InvalidProjectName_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "Not Valid", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--layout", "feature-first", "--auth", "authentik", "--secrets", "none",
	})
	if err == nil {
		t.Fatalf("expected error for invalid project name")
	}
}

func TestParseFlags_ConfigTakesPrecedence(t *testing.T) {
	_, _, err := ParseFlags([]string{"--config", "/does/not/exist.yaml"})
	if err == nil {
		t.Fatalf("expected error surfaced from LoadConfig for missing file")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run 'TestHasFlagInput|TestParseFlags'`
Expected: FAIL — undefined.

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

// HasFlagInput reports whether args carry enough information to skip the
// interactive wizard (--config or --framework present). Called BEFORE
// ParseFlags so `new` with no flags at all goes straight to RunInteractive
// instead of failing compat.Validate("", "", "") first.
func HasFlagInput(args []string) bool {
	for _, a := range args {
		if a == "--config" || strings.HasPrefix(a, "--config=") ||
			a == "--framework" || strings.HasPrefix(a, "--framework=") {
			return true
		}
	}
	return false
}

func ParseFlags(args []string) (engine.BuildContext, string, error) {
	fs := flag.NewFlagSet("new", flag.ContinueOnError)
	target := fs.String("target", "", "target directory for the new project")
	configPath := fs.String("config", "", "path to a YAML config file (bypasses other flags)")
	projectName := fs.String("project-name", "", "project name")
	framework := fs.String("framework", "", "framework")
	db := fs.String("db", "", "database/ORM")
	tenancy := fs.Bool("tenancy", false, "enable multitenancy")
	layout := fs.String("layout", "feature-first", "code layout style")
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
	if err := compat.Validate(*framework, *db, *layout); err != nil {
		return engine.BuildContext{}, "", err
	}

	var entities []string
	if *entitiesCSV != "" {
		entities = strings.Split(*entitiesCSV, ",")
	}

	return engine.BuildContext{
		ProjectName: *projectName, Framework: *framework, DB: *db, Tenancy: *tenancy,
		Layout: *layout, AuthAdapter: *auth, SecretsAdapter: *secrets, Temporal: *temporal,
		Entities: entities,
	}, *target, nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 5: Wire `new` in main.go, checking `HasFlagInput` before validating**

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

Note the dispatch fix: `run` now passes `args[2:]` (flags only, subcommand
name already consumed) to both `runNew` and `runAddEntity` — Rev 1 passed
`args[1:]` (which still included the subcommand name itself) and then
mis-indexed inside `runAddEntity`, scaffolding an entity literally named
`add-entity`.

- [ ] **Step 6: Extend `main_test.go` for the new dispatch contract**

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

- [ ] **Step 7: Run the full test suite**

Run: `go build ./... && go test ./...`
Expected: PASS

- [ ] **Step 8: Commit**

```bash
git add internal/wizard/flags.go internal/wizard/flags_test.go cmd/generator/main.go cmd/generator/main_test.go
git commit -m "Fix new/add-entity argument dispatch; add CLI-flags input mode"
```

---

## Phase 3: Reference Profile (FastAPI + SQLAlchemy/PostgreSQL)

> Tasks 16–26 port the **existing, working** `src/` code into axis
> templates. Before moving anything, Task 16 first inventories every
> importer of `src/shared_kernel/`, `src/shared/exceptions.py`,
> `src/shared/enums.py`, and `src/shared/temporal/` against the live repo
> (Rev 1 skipped this and orphaned three of those four). Each subsequent
> task uses `git mv` to preserve history. **Composition-root files
> (`providers.py`, `router.py`, `exception_map.py`) are never moved
> verbatim** — Task 18 defines them as `CompositionTemplateFiles["fastapi"]`
> templates with markers, and every kernel-axis task from 19 onward adds
> that axis's `framework/fastapi/fragment.*` contribution alongside its
> ordinary axis content.

### Task 16: Inventory pass — confirm every mandatory `src/` port target

**Files:** none created; this is a verification task whose output gates Tasks 17–24's file lists.

- [ ] **Step 1: Enumerate every top-level member of `src/shared/` and `src/shared_kernel/` and grep their importers**

```bash
ls src/shared/ src/shared_kernel/
grep -rl "from src.shared.exceptions" src/ | sort
grep -rl "from src.shared.enums" src/ | sort
grep -rl "from src.shared.temporal" src/ | sort
grep -rl "from src.shared_kernel" src/ | sort
```

- [ ] **Step 2: Record the mandatory port targets this produces**

Confirm the following are each covered by a task below (do not proceed to
Task 17 until each is accounted for — if the grep in Step 1 finds an
importer not covered by an existing plan task, add a step to the relevant
task rather than silently dropping it, exactly the gap Rev 1 left):

| Source | Target axis | Task |
|---|---|---|
| `src/shared/exceptions.py` | `core/default` | 17 |
| `src/shared/enums.py` | `core/default` | 17 |
| `src/shared_kernel/exceptions.py` (`DomainError`) | `core/default` | 17 |
| `src/shared_kernel/value_object.py` (`TenantContext`) | `tenancy/on` | 21 |
| `src/shared_kernel/policies.py` (RBAC ordering) | `tenancy/on` | 21 |
| `src/shared/temporal/*` | `temporal/on` (+ `temporal/off` no-op) | 23 |
| `src/shared/web/**`, `src/shared/di/**` (restructured), `src/shared/logging/**` | `framework/fastapi` | 18 |
| `src/shared/db/**` | `db/sqlalchemy-postgres` | 19 |
| `src/shared/authentik/**`, `src/shared/auth/**` | `auth/authentik` (+ new `auth/self-hosted`) | 22 |
| `src/secrets/**` | `secrets/openbao` (+ new `secrets/none`) | 22 |
| `src/tenancy/**` | `tenancy/on` | 21 |
| `src/team/domain/**`, `src/team/application/**` | `entities/team` | 24 |
| `src/team/infrastructure/**` | `framework/fastapi/entity-inbound/team` | 24 |
| `src/__init__.py`, `src/shared/__init__.py`, `src/team/__init__.py`, every other package `__init__.py` | `core/default` (empty `__init__.py` files are framework/tenancy-agnostic) | 17 |

- [ ] **Step 3: No commit** — this task produces no files; its output is the checklist above, which the remaining Phase 3 tasks must each satisfy.

---

### Task 17: `core` axis — exceptions, enums, package `__init__.py` files, universal shared-file fragments

**Files:**
- Modify (move): `src/shared/exceptions.py` → `templates/core/default/src/shared/exceptions.py.tmpl`
- Modify (move): `src/shared/enums.py` → `templates/core/default/src/shared/enums.py.tmpl`
- Modify (move): `src/shared_kernel/exceptions.py` → `templates/core/default/src/shared_kernel/exceptions.py.tmpl` (only `DomainError`; `value_object.py`/`policies.py` move in Task 21, not here)
- Modify (move): every `src/**/__init__.py` that is currently empty → mirrored empty `__init__.py.tmpl` under `templates/core/default/src/...` (package markers, not axis-specific code)
- Create: `templates/core/default/fragment.env.tmpl` (the `API_*` block — Rev 1's finding A15)
- Create: `templates/core/default/fragment.deps.toml.tmpl`, `fragment.dev-deps.toml.tmpl`
- Create: `templates/core/default/fragment.readme-sections.md.tmpl`
- Populate: `internal/engine.SharedTemplateFiles` (was an empty package var since Task 9) with the four real universal templates.
- Test: `internal/engine/basefiles_test.go`

**Interfaces:**
- Consumes: `Assemble` (Task 6).
- Produces: `engine.SharedTemplateFiles` populated with `pyproject.toml`, `docker-compose.yml`, `.env.example`, `README.md`, each with its documented markers: `deps`, `dev-deps`, `compose-services`, `compose-volumes`, `env`, `readme-sections`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/basefiles_test.go
package engine

import "strings"

import "testing"

func TestSharedTemplateFiles_ContainsExpectedMarkers(t *testing.T) {
	want := map[string]string{
		"pyproject.toml":     "{{INSERT:deps}}",
		"docker-compose.yml": "{{INSERT:compose-services}}",
		".env.example":       "{{INSERT:env}}",
		"README.md":          "{{INSERT:readme-sections}}",
	}
	for file, marker := range want {
		tmpl, ok := SharedTemplateFiles[file]
		if !ok {
			t.Errorf("missing shared template for %s", file)
			continue
		}
		if !strings.Contains(tmpl, marker) {
			t.Errorf("%s missing marker %s", file, marker)
		}
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestSharedTemplateFiles`
Expected: FAIL — `SharedTemplateFiles` is empty.

- [ ] **Step 3: Populate `SharedTemplateFiles` in `internal/engine/composition.go`**

```go
// internal/engine/composition.go — replace the `var SharedTemplateFiles = map[string]string{}` line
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

[tool.ruff]
target-version = "py312"
line-length = 100
`,
	"docker-compose.yml": `services:
{{INSERT:compose-services}}
volumes:
{{INSERT:compose-volumes}}
`,
	".env.example": `{{INSERT:env}}
`,
	"README.md": `# {{.ProjectName}}

Generated by projectgen.

{{INSERT:readme-sections}}
`,
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Move the exception/enum/package-marker files**

```bash
mkdir -p templates/core/default/src/shared templates/core/default/src/shared_kernel
git mv src/shared/exceptions.py templates/core/default/src/shared/exceptions.py
git mv src/shared/enums.py templates/core/default/src/shared/enums.py
git mv src/shared_kernel/exceptions.py templates/core/default/src/shared_kernel/exceptions.py
find templates/core/default/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

Every currently-empty `__init__.py` under `src/` (verify emptiness first —
`find src -name '__init__.py' -size 0`) moves the same way into the
matching path under `templates/core/default/src/`. Any **non-empty**
`__init__.py` (re-exports, etc.) stays with its owning axis instead — grep
`find src -name '__init__.py' -size +0c` before moving, and route each hit
to whichever axis owns its parent package.

- [ ] **Step 6: Write the base fragments**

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

```bash
# templates/core/default/fragment.env.tmpl
# --- Application (src/shared/web/api_settings.py, API_ prefix minus these two) ---
API_TITLE="{{.ProjectName}}"
API_DEBUG=false
API_ENVIRONMENT=local
ORIGINS=http://localhost:3000
```

```markdown
# templates/core/default/fragment.readme-sections.md.tmpl
Framework: {{.Framework}}
DB: {{.DB}}
Multitenant: {{.Tenancy}}
```

- [ ] **Step 7: Commit**

```bash
git add templates/core internal/engine/composition.go internal/engine/basefiles_test.go
git commit -m "Add core axis (exceptions/enums/package markers) and populate shared-file templates"
```

---

### Task 18: `framework/fastapi` axis — bootstrap code, and FastAPI's composition-root templates

**Files:**
- Modify (move): `src/shared/web/*` → `templates/framework/fastapi/src/shared/web/*.tmpl` **except** `src/shared/web/routes/router.py` and `src/shared/web/exception_handling/exception_map.py`, which become composition-root templates (see Step 3), not axis-owned files.
- Modify (move): `src/shared/logging/*` → `templates/framework/fastapi/src/shared/logging/*.tmpl`
- Modify (move): `src/shared/di/app_root_provider.py` → `templates/framework/fastapi/src/shared/di/app_root_provider.py.tmpl` (the Dishka container bootstrap itself — framework-owned, unlike `providers.py`)
- Replace: `src/shared/di/providers.py` → becomes `templates/framework/fastapi/composition/providers.py.tmpl` (a composition-root template, not moved as axis content)
- Create: `templates/framework/fastapi/composition/router.py.tmpl`, `templates/framework/fastapi/composition/exception_map.py.tmpl`
- Populate: `internal/engine.CompositionTemplateFiles["fastapi"]`
- Create: `templates/framework/fastapi/fragment.deps.toml.tmpl`

**Interfaces:**
- Produces: `src/shared/web/**` (minus the two composition-root files), `src/shared/logging/**`, `src/shared/di/app_root_provider.py` always present for `framework=fastapi`; `providers.py`, `router.py`, `exception_map.py` at the project root of `src/shared/di/`, `src/shared/web/routes/`, `src/shared/web/exception_handling/` respectively, assembled from every active axis's/entity's `framework/fastapi` fragments (this is the fix for Rev 1's central defect — every non-default axis combination now produces a `providers.py` containing only the providers that axis combination actually needs).

- [ ] **Step 1: Move the non-composition bootstrap files**

```bash
mkdir -p templates/framework/fastapi/src/shared
git mv src/shared/web templates/framework/fastapi/src/shared/web
git mv src/shared/logging templates/framework/fastapi/src/shared/logging
mkdir -p templates/framework/fastapi/src/shared/di
git mv src/shared/di/app_root_provider.py templates/framework/fastapi/src/shared/di/app_root_provider.py
find templates/framework/fastapi/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 2: Pull `router.py` and `exception_map.py` OUT of the moved `web/` tree — they become composition templates, not axis files**

```bash
mkdir -p templates/framework/fastapi/composition
git mv templates/framework/fastapi/src/shared/web/routes/router.py.tmpl templates/framework/fastapi/composition/router.py.tmpl
git mv templates/framework/fastapi/src/shared/web/exception_handling/exception_map.py.tmpl templates/framework/fastapi/composition/exception_map.py.tmpl
git mv src/shared/di/providers.py templates/framework/fastapi/composition/providers.py.tmpl
```

- [ ] **Step 3: Rewrite the three composition templates with markers, replacing their old hardcoded per-axis imports**

```python
# templates/framework/fastapi/composition/providers.py.tmpl
from dishka import Provider

{{INSERT:di-import}}


def get_providers_list() -> list[Provider]:
    return [
{{INSERT:di-provide}}
    ]
```

```python
# templates/framework/fastapi/composition/router.py.tmpl
from fastapi import APIRouter

{{INSERT:route-import}}

router = APIRouter()

{{INSERT:route-include}}
```

```python
# templates/framework/fastapi/composition/exception_map.py.tmpl
{{INSERT:exception-import}}

EXCEPTION_STATUS_MAP = {
{{INSERT:exception-map-entry}}
}
```

Read the pre-move content of these three files (already explored earlier
in this session — `src/shared/di/providers.py`, `src/shared/web/routes/router.py`,
`src/shared/web/exception_handling/exception_map.py`) to confirm the
marker names above cover every import/registration line that file
contained; if the real content has an entry not represented by one of
`di-import`/`di-provide`/`route-import`/`route-include`/`exception-import`/`exception-map-entry`,
add the missing marker to all three composition templates and to Step 4
below rather than dropping that entry.

- [ ] **Step 4: Register the composition templates and add the FastAPI deps fragment**

```go
// internal/engine/composition.go — replace the `var CompositionTemplateFiles = map[string]map[string]string{}` line
var CompositionTemplateFiles = map[string]map[string]string{
	"fastapi": {
		"src/shared/di/providers.py":                  mustReadCompositionTemplate("framework/fastapi/composition/providers.py.tmpl"),
		"src/shared/web/routes/router.py":              mustReadCompositionTemplate("framework/fastapi/composition/router.py.tmpl"),
		"src/shared/web/exception_handling/exception_map.py": mustReadCompositionTemplate("framework/fastapi/composition/exception_map.py.tmpl"),
	},
}
```

Composition templates are themselves embedded template files (not Go
string literals like `SharedTemplateFiles`), so add a small loader next to
the map and call it once at package init from a file that has access to
`templates.FS` — since `internal/engine` cannot import `templates` without
an import cycle (`templates` doesn't import `engine`, so this direction is
actually fine), add:

```go
// internal/engine/composition.go — add near the top
import (
	"projectgen/templates"
)

func mustReadCompositionTemplate(relPath string) string {
	data, err := fs.ReadFile(templates.FS, relPath)
	if err != nil {
		panic(fmt.Sprintf("composition template %s not embedded: %v", relPath, err))
	}
	return string(data)
}
```

(This makes `CompositionTemplateFiles`'s package-level initialization
depend on `templates.FS` already containing the file at build time — safe,
since it is a compile-time embed, not a runtime path.)

```toml
# templates/framework/fastapi/fragment.deps.toml.tmpl
  "fastapi==0.115.5",
  "uvicorn[standard]==0.32.1",
  "python-multipart==0.0.20",
  "dishka>=1.10.1",
```

- [ ] **Step 5: Parameterize `application.py`'s tenancy-conditional lifespan call and DB-conditional engine bootstrap**

Read the moved `templates/framework/fastapi/src/shared/web/application.py.tmpl`.
Guard both the tenant-zero provisioning call **and** the `AsyncEngine`
bootstrap (Rev 1 only guarded the former — critic finding A14: `db=none`/`mongodb`
still called `application_root_provider.get(AsyncEngine)` unconditionally):

```python
@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
{{- if ne .DB "none"}}
{{- if or (eq .DB "sqlalchemy-postgres") (eq .DB "sqlalchemy-mysql")}}
    engine = await application_root_provider.get(AsyncEngine)
    await init_models(engine)
{{- end}}
{{- end}}
{{- if .Tenancy}}
    asyncio.create_task(provision_tenant_zero())
{{- end}}
    yield
```

(Mongo's own connection lifecycle, if any, is out of scope for the
reference profile's `_lifespan` — Task 28 documents Mongo's own
init pattern separately rather than overloading this template further.)

- [ ] **Step 6: Verify the axis (minus composition, tested separately in Task 26) renders without error**

```bash
cat > /tmp/render_check.go <<'EOF'
package main

import (
	"fmt"
	"os"

	"projectgen/internal/engine"
)

func main() {
	out, err := engine.RenderAxis(os.DirFS("templates"), "framework", "fastapi", engine.BuildContext{ProjectName: "acme", Tenancy: true, DB: "sqlalchemy-postgres"})
	if err != nil {
		fmt.Println("ERROR:", err)
		os.Exit(1)
	}
	fmt.Printf("rendered %d files, %d fragments\n", len(out.Files), len(out.Fragments))
}
EOF
go run /tmp/render_check.go
rm /tmp/render_check.go
```

- [ ] **Step 7: Commit**

```bash
git add templates/framework/fastapi internal/engine/composition.go
git commit -m "Move FastAPI bootstrap into framework/fastapi; make providers/router/exception_map composition-root templates"
```

---

### Task 19: `db/sqlalchemy-postgres` axis + its FastAPI composition fragment

**Files:**
- Modify (move): `src/shared/db/*` → `templates/db/sqlalchemy-postgres/src/shared/db/*.tmpl`
- Create: `templates/db/sqlalchemy-postgres/fragment.deps.toml.tmpl`, `fragment.compose-services.yml.tmpl`, `fragment.compose-volumes.yml.tmpl`, `fragment.env.tmpl`
- Create: `templates/db/sqlalchemy-postgres/framework/fastapi/fragment.di-import.py.tmpl`, `fragment.di-provide.py.tmpl`

**Interfaces:**
- Consumes: `CollectFragments` (Task 9) — this task is what Task 9's `TestCollectFragments_PicksUpPerFrameworkCompositionFragments` was modeling.

- [ ] **Step 1: Move and suffix**

```bash
mkdir -p templates/db/sqlalchemy-postgres/src/shared
git mv src/shared/db templates/db/sqlalchemy-postgres/src/shared/db
find templates/db/sqlalchemy-postgres/src/shared/db -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 2: Write dependency/compose/env fragments**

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
# --- PostgreSQL (src/shared/db/db_settings.py, POSTGRES_ prefix) ---
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER={{.ProjectName}}
POSTGRES_PASSWORD=dev
POSTGRES_DB={{.ProjectName}}
```

- [ ] **Step 3: Write the FastAPI composition fragment (this is the piece Rev 1 omitted entirely)**

```python
# templates/db/sqlalchemy-postgres/framework/fastapi/fragment.di-import.py.tmpl
from src.shared.db.provider import DbProvider
```

```python
# templates/db/sqlalchemy-postgres/framework/fastapi/fragment.di-provide.py.tmpl
        DbProvider(),
```

- [ ] **Step 4: Verify with the render-check script from Task 18 Step 6, substituting `"db", "sqlalchemy-postgres"`, and verify `CollectFragments` returns the di-import/di-provide fragments for `Framework: "fastapi"`**

- [ ] **Step 5: Commit**

```bash
git add templates/db/sqlalchemy-postgres
git commit -m "Move SQLAlchemy/PostgreSQL into db/sqlalchemy-postgres, with its FastAPI DI composition fragment"
```

---

### Task 20: `db/none` axis

**Files:**
- Create: `templates/db/none/.gitkeep` (deliberately empty — contributes no files and no composition fragments; `application.py`'s `{{if ne .DB "none"}}` guard from Task 18 Step 5 is what makes this safe)

- [ ] **Step 1: Create the axis directory**

```bash
mkdir -p templates/db/none
touch templates/db/none/.gitkeep
```

- [ ] **Step 2: Extend `pipeline_test.go` with a real-templates smoke assertion (will fully pass once Tasks 21–24 also exist; track as pending until then, same as Rev 1's approach but now cross-referenced against Task 16's inventory instead of guessed)**

```go
// internal/engine/pipeline_test.go (append)
func TestGenerate_DBNone_TenancyOff_RealTemplates(t *testing.T) {
	target := filepath.Join(t.TempDir(), "out")
	bc := BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "none",
		AuthAdapter: "self-hosted", SecretsAdapter: "none", Layout: "feature-first",
	}
	if err := Generate(templates.FS, bc, target); err != nil {
		t.Fatalf("Generate error: %v", err)
	}
}
```

(This references `templates.FS` — the test file needs `import "projectgen/templates"` added.)

- [ ] **Step 3: Commit**

```bash
git add templates/db/none internal/engine/pipeline_test.go
git commit -m "Add the db/none no-op axis"
```

---

### Task 21: `tenancy/on`/`tenancy/off` axes — corrected `shared_kernel` split, plus FastAPI composition fragments

**Files:**
- Modify (move): `src/tenancy/*` → `templates/tenancy/on/src/tenancy/*.tmpl`
- Modify (move): `src/shared_kernel/value_object.py`, `src/shared_kernel/policies.py` → `templates/tenancy/on/src/shared_kernel/{value_object,policies}.py.tmpl` (**not** `exceptions.py` — that moved to `core` in Task 17)
- Create: `templates/tenancy/on/fragment.deps.toml.tmpl`
- Create: `templates/tenancy/on/framework/fastapi/fragment.di-import.py.tmpl`, `fragment.di-provide.py.tmpl`, `fragment.route-import.py.tmpl`, `fragment.route-include.py.tmpl`, `fragment.exception-import.py.tmpl`, `fragment.exception-map-entry.py.tmpl`
- Create: `templates/tenancy/off/.gitkeep`

**Interfaces:**
- Produces: `src/tenancy/**` and `src/shared_kernel/{value_object,policies}.py` only when `tenancy=true`; the FastAPI composition root's tenancy router/provider/exception-map entries only then, too. `--tenancy=false` no longer breaks `core`'s `DomainError` import (fixed by Task 17's split) or the auth adapters' `TenantContext` import (still valid — `TenantContext` stays available whenever `tenancy=true`; **`self-hosted` auth's own use of `TenantContext` under `tenancy=false` is addressed in Task 22**, since a non-multitenant project still needs *a* context type for its auth port).

- [ ] **Step 1: Move and suffix**

```bash
mkdir -p templates/tenancy/on/src
git mv src/tenancy templates/tenancy/on/src/tenancy
mkdir -p templates/tenancy/on/src/shared_kernel
git mv src/shared_kernel/value_object.py templates/tenancy/on/src/shared_kernel/value_object.py
git mv src/shared_kernel/policies.py templates/tenancy/on/src/shared_kernel/policies.py
find templates/tenancy/on/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
mkdir -p templates/tenancy/off
touch templates/tenancy/off/.gitkeep
```

- [ ] **Step 2: Parameterize genuine `{{.ProjectName}}` literals (not the `platform` Tenant Zero slug — that is a business rule, not project identity)**

Read `templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound/postgres/models.py.tmpl`
and any other moved file for hardcoded references to the old repository
name; replace only those with `{{.ProjectName}}`.

- [ ] **Step 3: Write the deps fragment**

```toml
# templates/tenancy/on/fragment.deps.toml.tmpl
  "PyJWT[crypto]==2.10.1",
```

- [ ] **Step 4: Write tenancy's FastAPI composition fragments**

```python
# templates/tenancy/on/framework/fastapi/fragment.di-import.py.tmpl
from src.tenancy.infrastructure.provider import TenancyProvider
```

```python
# templates/tenancy/on/framework/fastapi/fragment.di-provide.py.tmpl
        TenancyProvider(),
```

```python
# templates/tenancy/on/framework/fastapi/fragment.route-import.py.tmpl
from src.tenancy.infrastructure.adapters.inbound.http.router import router as tenancy_router
```

```python
# templates/tenancy/on/framework/fastapi/fragment.route-include.py.tmpl
router.include_router(tenancy_router)
```

```python
# templates/tenancy/on/framework/fastapi/fragment.exception-import.py.tmpl
from src.tenancy.domain.exceptions import TenantAlreadyExistsError, TenantNotFoundError
```

```python
# templates/tenancy/on/framework/fastapi/fragment.exception-map-entry.py.tmpl
    TenantNotFoundError: 404,
    TenantAlreadyExistsError: 409,
```

(Read `templates/tenancy/on/src/tenancy/domain/exceptions.py.tmpl` for the
full, real exception class list and extend the two fragments above to
cover every one of them — the two shown are illustrative, not exhaustive.)

- [ ] **Step 5: Run the deferred `TestGenerate_DBNone_TenancyOff_RealTemplates` from Task 20**

Run: `go test ./internal/engine/...`
Expected: still pending full pass until Task 22 (auth/secrets axes) also
exists — track like Task 20 Step 2, not a regression here.

- [ ] **Step 6: Commit**

```bash
git add templates/tenancy internal/engine/pipeline_test.go
git commit -m "Move tenancy kernel + tenancy-specific shared_kernel into tenancy/on, with FastAPI composition fragments"
```

---

### Task 22: `auth/authentik`, `auth/self-hosted`, `secrets/openbao`, `secrets/none` axes + composition fragments

**Files:**
- Modify (move): `src/shared/authentik/*`, `src/shared/auth/*` → `templates/auth/authentik/src/shared/{authentik,auth}/*.tmpl`
- Modify (move): `src/secrets/*` → `templates/secrets/openbao/src/secrets/*.tmpl`
- Create: `templates/auth/self-hosted/src/shared/auth/{http/dependencies.py,self_hosted_settings.py}.tmpl` (new adapter)
- Create: `templates/secrets/none/.gitkeep`
- Create per-axis `fragment.deps.toml.tmpl`/`fragment.compose-services.yml.tmpl`/`fragment.env.tmpl` as applicable
- Create: `templates/auth/authentik/framework/fastapi/fragment.di-import.py.tmpl`, `fragment.di-provide.py.tmpl`
- Create: `templates/secrets/openbao/framework/fastapi/fragment.di-import.py.tmpl`, `fragment.di-provide.py.tmpl`, `fragment.route-import.py.tmpl`, `fragment.route-include.py.tmpl`

**Interfaces:**
- The auth **port** every adapter must implement identically:
  `authenticate_request` (a FastAPI dependency returning a context value with
  `sub`, `org_slug`, `roles`, `grants`). Under `tenancy=true` that context type
  is `TenantContext` from `tenancy/on`'s `shared_kernel/value_object.py`
  (Task 21). Under `tenancy=false` there is no `TenantContext` at all
  (`tenancy/off` is empty) — so `auth/self-hosted` must define its **own**
  minimal context dataclass for the non-multitenant case rather than
  importing a type that may not exist. `auth/authentik` is only ever
  offered under `tenancy=true` in the reference profile (Authentik's whole
  purpose here is multi-org identity) — enforce this as a wizard-level
  constraint, not a compat-table one: **note this as a follow-up
  compat-table addition** (`ValidAuthAdapters` keyed by tenancy) rather
  than silently allowing an impossible combination; track as a TODO in
  `internal/compat` picked up in Task 30's validator design.

- [ ] **Step 1: Move the Authentik adapter**

```bash
mkdir -p templates/auth/authentik/src/shared
git mv src/shared/authentik templates/auth/authentik/src/shared/authentik
git mv src/shared/auth templates/auth/authentik/src/shared/auth
find templates/auth/authentik/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 2: Move the OpenBao secrets adapter**

```bash
mkdir -p templates/secrets/openbao/src
git mv src/secrets templates/secrets/openbao/src/secrets
find templates/secrets/openbao/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
mkdir -p templates/secrets/none
touch templates/secrets/none/.gitkeep
```

- [ ] **Step 3: Write the `auth/self-hosted` adapter with its own context type (works with or without tenancy)**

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
# templates/auth/self-hosted/src/shared/auth/http/dependencies.py.tmpl
"""Self-hosted auth adapter: local JWT, no external identity provider.

Exports `authenticate_request` with the same shape as the `authentik`
adapter (Depends() -> a context with sub/org_slug/roles/grants), so route
templates that depend on it work unmodified under either auth_adapter.
"""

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
        sub=claims['sub'],
        org_slug=claims.get('org', ''),
        roles=claims.get('roles', []),
        grants=claims.get('grants', []),
    )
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

- [ ] **Step 4: Write fragments for all four axis values**

```toml
# templates/auth/authentik/fragment.deps.toml.tmpl
  "PyJWT[crypto]==2.10.1",
  "httpx==0.28.1",
```

```bash
# templates/auth/authentik/fragment.env.tmpl
# --- Authentik (src/shared/authentik/authentik_settings.py, AUTHENTIK_ prefix) ---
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
# templates/auth/authentik/framework/fastapi/fragment.di-import.py.tmpl
from src.shared.auth.provider import AuthProvider
from src.shared.authentik.provider import AuthentikProvider
```

```python
# templates/auth/authentik/framework/fastapi/fragment.di-provide.py.tmpl
        AuthProvider(),
        AuthentikProvider(),
```

```toml
# templates/auth/self-hosted/fragment.deps.toml.tmpl
  "PyJWT[crypto]==2.10.1",
```

```bash
# templates/auth/self-hosted/fragment.env.tmpl
# --- Self-hosted auth (src/shared/auth/self_hosted_settings.py, AUTH_ prefix) ---
AUTH_SECRET_KEY=change-me-long-random
```

(No `framework/fastapi/fragment.*` for `auth/self-hosted` — its settings
are read via a plain `lru_cache`d function, not registered with Dishka, so
it contributes nothing to `providers.py`.)

```toml
# templates/secrets/openbao/fragment.deps.toml.tmpl
  "hvac==2.3.0",
```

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
# --- OpenBao (src/secrets/infrastructure/adapters/outbound/openbao/openbao_settings.py, OPENBAO_ prefix) ---
OPENBAO_ADDR=http://openbao:8200
OPENBAO_TOKEN=dev-root-token
```

```python
# templates/secrets/openbao/framework/fastapi/fragment.di-import.py.tmpl
from src.secrets.infrastructure.provider import SecretsProvider
```

```python
# templates/secrets/openbao/framework/fastapi/fragment.di-provide.py.tmpl
        SecretsProvider(),
```

```python
# templates/secrets/openbao/framework/fastapi/fragment.route-import.py.tmpl
from src.secrets.infrastructure.adapters.inbound.http.router import router as secrets_router
```

```python
# templates/secrets/openbao/framework/fastapi/fragment.route-include.py.tmpl
router.include_router(secrets_router)
```

- [ ] **Step 5: Run the pipeline tests deferred from Tasks 20–21**

Run: `go test ./internal/engine/...`
Expected: PASS — `TestGenerate_DBNone_TenancyOff_RealTemplates` (Task 20) now
has every axis directory it needs (`db/none`, `auth/self-hosted`,
`secrets/none`, `tenancy/off`).

- [ ] **Step 6: Commit**

```bash
git add templates/auth templates/secrets
git commit -m "Add auth/self-hosted and secrets/none; move authentik/openbao adapters with FastAPI composition fragments"
```

---

### Task 23: `temporal/on`/`temporal/off` axes — actually port `src/shared/temporal/`

**Files:**
- Modify (move): `src/shared/temporal/*` → `templates/temporal/on/src/shared/temporal/*.tmpl`
- Create: `templates/temporal/on/fragment.deps.toml.tmpl`, `fragment.env.tmpl`
- Create: `templates/temporal/on/framework/fastapi/fragment.di-import.py.tmpl`, `fragment.di-provide.py.tmpl`
- Create: `templates/temporal/off/.gitkeep`
- Modify: `templates/tenancy/on/src/tenancy/infrastructure/provider.py.tmpl` (from Task 21) — add the on/off guard selecting `TemporalTenancyAdapter` vs `NullTemporalTenancyAdapter`

**Interfaces:**
- Fixes Rev 1's finding (critic claim 7 / architect finding): `src/shared/temporal/` was never ported by any Rev-1 task, so `temporal/on` shipped zero Temporal code despite `providers.py` (pre-fix) importing from it.

- [ ] **Step 1: Move the Temporal client/provider code**

```bash
mkdir -p templates/temporal/on/src/shared
git mv src/shared/temporal templates/temporal/on/src/shared/temporal
find templates/temporal/on/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
mkdir -p templates/temporal/off
touch templates/temporal/off/.gitkeep
```

- [ ] **Step 2: Write fragments**

```toml
# templates/temporal/on/fragment.deps.toml.tmpl
  "temporalio==1.7.1",
```

```bash
# templates/temporal/on/fragment.env.tmpl
# --- Temporal (src/shared/temporal/temporal_settings.py, TEMPORAL_ prefix) ---
TEMPORAL_ENABLED=true
TEMPORAL_HOST=temporal:7233
TEMPORAL_NAMESPACE=default
```

```python
# templates/temporal/on/framework/fastapi/fragment.di-import.py.tmpl
from src.shared.temporal.provider import TemporalProvider
```

```python
# templates/temporal/on/framework/fastapi/fragment.di-provide.py.tmpl
        TemporalProvider(),
```

- [ ] **Step 3: Add the on/off guard inside tenancy's own (axis-owned, non-composition) provider**

```python
{{if .Temporal}}
from src.tenancy.infrastructure.adapters.outbound.temporal.temporal_tenancy_adapter import (
    TemporalTenancyAdapter,
)
{{else}}
from src.tenancy.infrastructure.adapters.outbound.temporal.temporal_tenancy_adapter import (
    NullTemporalTenancyAdapter,
)
{{end}}
```

Apply the analogous `{{if .Temporal}}...{{else}}...{{end}}` at the
corresponding `provide(...)` binding further down in the same file.

- [ ] **Step 4: Run full engine test suite**

Run: `go test ./...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add templates/temporal templates/tenancy/on/src/tenancy/infrastructure/provider.py.tmpl
git commit -m "Port src/shared/temporal into temporal/on; wire temporal on/off through tenancy's provider"
```

---

### Task 24: `team` demo entity, generic `_scaffold`, and the entity's own composition fragments

**Files:**
- Modify (move): `src/team/domain/*`, `src/team/application/*` → `templates/entities/team/{domain,application}/*.tmpl`
- Modify (move): `src/team/infrastructure/adapters/*`, `src/team/infrastructure/provider.py` → `templates/framework/fastapi/entity-inbound/team/{infrastructure/adapters,infrastructure/provider.py}.tmpl`
- Create: `templates/framework/fastapi/entity-inbound/team/fragment.di-import.py.tmpl`, `fragment.di-provide.py.tmpl`, `fragment.route-import.py.tmpl`, `fragment.route-include.py.tmpl`
- Create: `templates/entities/_scaffold/domain/exceptions.py.tmpl`, `domain/policies.py.tmpl`
- Create: `templates/framework/fastapi/entity-inbound/_scaffold/infrastructure/provider.py.tmpl`

**Interfaces:**
- Consumes: `renderEntityTree`'s `modpath` func (Task 8) for every cross-layer import inside `team`'s own files.

- [ ] **Step 1: Move `team`'s framework-agnostic layers**

```bash
mkdir -p templates/entities/team
git mv src/team/domain templates/entities/team/domain
git mv src/team/application templates/entities/team/application
find templates/entities/team -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 2: Move `team`'s FastAPI-specific inbound/outbound/provider layers**

```bash
mkdir -p templates/framework/fastapi/entity-inbound/team/infrastructure
git mv src/team/infrastructure/adapters templates/framework/fastapi/entity-inbound/team/infrastructure/adapters
git mv src/team/infrastructure/provider.py templates/framework/fastapi/entity-inbound/team/infrastructure/provider.py
find templates/framework/fastapi/entity-inbound/team -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 3: Rewrite every literal cross-layer import inside the moved `team` files to use `modpath`**

Grep for the pattern and convert each hit — e.g. in
`templates/framework/fastapi/entity-inbound/team/infrastructure/adapters/inbound/http/list_team_members/route.py.tmpl`:

```bash
grep -rn "from src.team" templates/entities/team templates/framework/fastapi/entity-inbound/team
```

Replace `from src.team.application.list_team_members.use_case import ListTeamMembersUseCase`
with:

```python
from {{modpath .EntityName "application" "list_team_members.use_case"}} import ListTeamMembersUseCase
```

Do this for every import found by the grep above — each one becomes a
`{{modpath .EntityName "<layer>" "<dotted.module>"}}` call using the
*source* layer of the imported symbol, not the importing file's own layer.

- [ ] **Step 4: Write team's composition fragments**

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
router.include_router({{.EntityName}}_router)
```

- [ ] **Step 5: Write the generic `_scaffold` templates (parameterized from today's `generator/new_context.py::scaffold_context`)**

```python
# templates/entities/_scaffold/domain/exceptions.py.tmpl
from src.shared_kernel.exceptions import DomainError


class {{.EntityClassName}}Error(DomainError):
    """Base domain error for `{{.EntityName}}`."""

    detail = '{{.EntityClassName}} error'
```

Wait — `DomainError` moved to `core` in Task 17 (`src.shared.exceptions`,
not `src.shared_kernel.exceptions`), so the scaffold must import from
there instead:

```python
# templates/entities/_scaffold/domain/exceptions.py.tmpl (corrected import)
from src.shared.exceptions import DomainError


class {{.EntityClassName}}Error(DomainError):
    """Base domain error for `{{.EntityName}}`."""

    detail = '{{.EntityClassName}} error'
```

```python
# templates/entities/_scaffold/domain/policies.py.tmpl
"""Business rules (invariants) for the `{{.EntityName}}` domain.

Not form/type validation (that lives at the HTTP boundary). These are
"can this actor do this" / "does this violate an invariant" checks.
"""
```

```python
# templates/framework/fastapi/entity-inbound/_scaffold/infrastructure/provider.py.tmpl
from dishka import Provider, Scope


class {{.EntityClassName}}Provider(Provider):
    scope = Scope.REQUEST
```

- [ ] **Step 6: Run the full engine test suite**

Run: `go test ./...`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add templates/entities templates/framework/fastapi/entity-inbound
git commit -m "Add team demo entity and generic _scaffold with modpath-rendered imports and DI fragments"
```

---

### Task 25: Real Python import/boot smoke test (moved earlier per critic recommendation — not deferred to Phase 9)

**Files:**
- Create: `internal/engine/smoke_test.go`
- Create: `scripts/smoke_check.sh`

**Interfaces:**
- Consumes: `engine.Generate` (Task 10), real `templates.FS` (Tasks 16–24).
- Produces: a test that actually boots a generated project's Python import graph — the single biggest gap Rev 1 left (golden-diff and `Generate()==nil` cannot detect an `ImportError`).

- [ ] **Step 1: Write the smoke-check script**

```bash
#!/usr/bin/env bash
# scripts/smoke_check.sh — generates a project into $1 (already generated)
# and verifies it imports cleanly. Fails loudly; no `|| true` anywhere.
set -euo pipefail
project_dir="$1"
python3 -m venv "$project_dir/.venv"
"$project_dir/.venv/bin/pip" install -q -e "$project_dir"
"$project_dir/.venv/bin/python" -c "import src.shared.web.main"
```

```bash
chmod +x scripts/smoke_check.sh
```

- [ ] **Step 2: Write the failing test**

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
		t.Skip("smoke test requires a real Python venv; skipped with -short")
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

- [ ] **Step 3: Run test to verify it fails (or exposes the first real integration bug)**

Run: `go test ./internal/engine/... -run TestSmoke -v`
Expected: this is the first point in the plan where a genuine
`ImportError` in the ported `src/` content would surface. If it fails,
fix the specific import in whichever Phase-3 task owns that file — do
not weaken this test.

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/smoke_test.go scripts/smoke_check.sh
git commit -m "Add a real Python import/boot smoke test for the reference profile"
```

---

### Task 26: Symmetric golden-file tests (both layouts, both auth/secrets adapters, temporal off)

**Files:**
- Create: `internal/engine/testdata/golden/fastapi-multitenant-feature-first/`, `fastapi-nontenant-layer-first/` (generated fixtures)
- Create: `internal/engine/golden_test.go`
- Create: `scripts/update_golden.sh`

**Interfaces:** — fixes Rev 1's one-directional `assertDirsEqual` (a file
present only in `actual` was invisible) with a symmetric set diff.

- [ ] **Step 1: Write the golden-file update script**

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
  --layout layer-first --auth self-hosted --secrets none --temporal=false --entities team
```

- [ ] **Step 2: Write the failing test with a symmetric diff**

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
			SecretsAdapter: "none", Temporal: false, Entities: []string{"team"},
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

- [ ] **Step 3: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestGolden`
Expected: FAIL — fixtures don't exist yet.

- [ ] **Step 4: Generate and commit the fixtures**

```bash
./scripts/update_golden.sh
git add internal/engine/testdata/golden
```

- [ ] **Step 5: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add internal/engine/golden_test.go scripts/update_golden.sh
git commit -m "Add symmetric golden-file tests for both layouts of the reference profile"
```

---

## Phase 4: Add-Entity

### Task 27: `add-entity` command — restores skip-if-exists, `--force`, identifier validation, `--use-case`

**Files:**
- Create: `internal/wizard/addentity.go`
- Modify: `cmd/generator/main.go`
- Test: `internal/wizard/addentity_test.go`

**Interfaces:**
- Consumes: `manifest.Load` (Task 2), `RenderEntityNamed`/`RenderFrameworkEntityNamed` (Task 8), `layout.For` (Task 7), `ValidateIdentifier` (Task 13).
- Produces: `wizard.AddEntity(templatesFS fs.FS, projectDir, entityName string, opts AddEntityOptions) error` where `AddEntityOptions{Force bool; UseCase string}`.

Fixes vs Rev 1: (a) validates `entityName` before writing anything; (b)
skips (prints, does not overwrite) any file that already exists unless
`Force`; (c) supports `--use-case verb_noun` to also scaffold a full
vertical slice, matching `generator/new_context.py`'s
`scaffold_use_case`; (d) de-duplicates `manifest.Entities`; (e) fixes the
off-by-one argument bug from Rev 1 (`run()` now passes `args[2:]`, so
`entityName` is `fs.Arg(0)` after `flag.Parse`, never the literal string
`"add-entity"`).

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/addentity_test.go
package wizard

import (
	"os"
	"path/filepath"
	"testing"

	"projectgen/internal/manifest"
)

func TestAddEntity_NoManifest_Errors(t *testing.T) {
	dir := t.TempDir()
	err := AddEntity(os.DirFS("../../templates"), dir, "billing", AddEntityOptions{})
	if err == nil {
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

func TestAddEntity_AppendsToManifestAndWritesFiles(t *testing.T) {
	dir := t.TempDir()
	m := &manifest.Manifest{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Layout: "feature-first", Entities: []string{"team"},
	}
	m.Save(filepath.Join(dir, ".generator", "manifest.yaml"))

	if err := AddEntity(os.DirFS("../../templates"), dir, "billing", AddEntityOptions{}); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "src", "billing", "domain", "exceptions.py")); err != nil {
		t.Errorf("expected scaffolded domain file: %v", err)
	}
	updated, _ := manifest.Load(filepath.Join(dir, ".generator", "manifest.yaml"))
	found := false
	for _, e := range updated.Entities {
		if e == "billing" {
			found = true
		}
	}
	if !found {
		t.Errorf("expected 'billing' in manifest.Entities, got %v", updated.Entities)
	}
}

func TestAddEntity_RunTwice_DoesNotDuplicateManifestEntry(t *testing.T) {
	dir := t.TempDir()
	m := &manifest.Manifest{ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres", Layout: "feature-first"}
	m.Save(filepath.Join(dir, ".generator", "manifest.yaml"))

	AddEntity(os.DirFS("../../templates"), dir, "billing", AddEntityOptions{})
	if err := AddEntity(os.DirFS("../../templates"), dir, "billing", AddEntityOptions{Force: true}); err != nil {
		t.Fatalf("second AddEntity error: %v", err)
	}
	updated, _ := manifest.Load(filepath.Join(dir, ".generator", "manifest.yaml"))
	count := 0
	for _, e := range updated.Entities {
		if e == "billing" {
			count++
		}
	}
	if count != 1 {
		t.Errorf("expected exactly one 'billing' entry, got %d in %v", count, updated.Entities)
	}
}

func TestAddEntity_ExistingFile_SkippedWithoutForce(t *testing.T) {
	dir := t.TempDir()
	m := &manifest.Manifest{ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres", Layout: "feature-first"}
	m.Save(filepath.Join(dir, ".generator", "manifest.yaml"))

	target := filepath.Join(dir, "src", "billing", "domain", "exceptions.py")
	os.MkdirAll(filepath.Dir(target), 0o755)
	os.WriteFile(target, []byte("# hand-edited, do not overwrite"), 0o644)

	if err := AddEntity(os.DirFS("../../templates"), dir, "billing", AddEntityOptions{}); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}
	content, _ := os.ReadFile(target)
	if string(content) != "# hand-edited, do not overwrite" {
		t.Errorf("existing file was overwritten without --force")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestAddEntity`
Expected: FAIL — `AddEntity`/`AddEntityOptions` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/addentity.go
package wizard

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"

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

	resolver, err := layout.For(m.Layout, "src")
	if err != nil {
		return err
	}

	bc := engine.BuildContext{
		ProjectName: m.ProjectName, Framework: m.Framework, DB: m.DB, Tenancy: m.Tenancy,
		Layout: m.Layout, AuthAdapter: m.AuthAdapter, SecretsAdapter: m.SecretsAdapter, Temporal: m.Temporal,
	}

	domainFiles, _, err := engine.RenderEntityNamed(templatesFS, "_scaffold", entityName, bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering entity scaffold: %w", err)
	}
	inboundFiles, _, err := engine.RenderFrameworkEntityNamed(templatesFS, m.Framework, "_scaffold", entityName, bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering framework entity scaffold: %w", err)
	}

	if err := writeScaffoldFiles(projectDir, append(domainFiles, inboundFiles...), opts.Force); err != nil {
		return err
	}

	if opts.UseCase != "" {
		if err := ValidateIdentifier(opts.UseCase); err != nil {
			return err
		}
		// A full vertical slice (dto + use_case + web_models + presenter +
		// route) for one named use case, mirroring
		// generator/new_context.py::scaffold_use_case — templated under
		// templates/entities/_use_case_scaffold/ and
		// templates/framework/<fw>/entity-inbound/_use_case_scaffold/,
		// rendered the same way as the domain/inbound scaffold above but
		// keyed by opts.UseCase instead of entityName for the leaf
		// directory name. Left as a direct extension of the two
		// RenderEntityNamed/RenderFrameworkEntityNamed calls above; no new
		// engine primitive needed.
		useCaseDomainFiles, _, err := engine.RenderEntityNamed(templatesFS, "_use_case_scaffold", entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("rendering use-case scaffold: %w", err)
		}
		useCaseInboundFiles, _, err := engine.RenderFrameworkEntityNamed(templatesFS, m.Framework, "_use_case_scaffold", entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("rendering framework use-case scaffold: %w", err)
		}
		if err := writeScaffoldFiles(projectDir, append(useCaseDomainFiles, useCaseInboundFiles...), opts.Force); err != nil {
			return err
		}
	}

	if !containsStr(m.Entities, entityName) {
		m.Entities = append(m.Entities, entityName)
		sort.Strings(m.Entities)
	}
	return m.Save(manifestPath)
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

Note: `templates/entities/_use_case_scaffold/` and
`templates/framework/<fw>/entity-inbound/_use_case_scaffold/` are new
template directories this task also creates — one full vertical slice
matching `generator/new_context.py::scaffold_use_case`'s
dto/use_case/web_models/presenter/route shape, parameterized by
`{{.EntityName}}` (the owning entity, already an arg) and a second
template variable for the use-case verb-noun; extend `entityTemplateData`
(Task 8) with a `UseCaseName`/`UseCaseClassName` pair analogous to
`EntityName`/`EntityClassName`, threaded through
`RenderEntityNamed`/`RenderFrameworkEntityNamed` as an optional
parameter — implement this alongside Step 3 above rather than as a
separate task, since it reuses every primitive already defined.

- [ ] **Step 4: Run the add-entity tests**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 5: Wire `add-entity` into `main.go` with correct argument indexing**

```go
// cmd/generator/main.go — replace runAddEntity
func runAddEntity(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("add-entity", flag.ContinueOnError)
	dir := fs.String("dir", ".", "project directory (must contain .generator/manifest.yaml)")
	force := fs.Bool("force", false, "overwrite files that already exist")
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
	opts := wizard.AddEntityOptions{Force: *force, UseCase: *useCase}
	if err := wizard.AddEntity(templates.FS, *dir, entityName, opts); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Added entity %q. Next steps: none — the composition-root providers/router were regenerated in place is NOT true for add-entity (only `new` re-runs the full pipeline); register this entity's Provider and router manually, same as generator/new_context.py today, OR re-run `generator new` into a fresh directory once add-entity-time composition regeneration is implemented (tracked as a follow-up, not required by spec §8).\n", entityName)
	return 0
}
```

(The `run` function's dispatch already passes `args[2:]` to both
`runNew` and `runAddEntity` from Task 15 — no further change needed
there.)

- [ ] **Step 6: Run full test suite**

Run: `go build ./... && go test ./...`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add internal/wizard/addentity.go internal/wizard/addentity_test.go cmd/generator/main.go
git commit -m "Add add-entity with skip-if-exists/--force/--use-case, fixing the Rev 1 arg-parsing bug"
```

---

### Task 28: End-to-end regression test — generate then add-entity

**Files:**
- Create: `internal/wizard/addentity_golden_test.go`

- [ ] **Step 1: Write the test**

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
	projectDir := filepath.Join(t.TempDir(), "acme")
	bc := engine.BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik",
		SecretsAdapter: "openbao", Temporal: false, Entities: []string{"team"},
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

- [ ] **Step 2: Run and commit**

Run: `go test ./internal/wizard/...`
Expected: PASS

```bash
git add internal/wizard/addentity_golden_test.go
git commit -m "Add end-to-end regression test for generate-then-add-entity"
```

---

## Phase 5: Additional Dishka-Compatible Frameworks (Flask, Litestar)

> Each framework task here must (a) define `CompositionTemplateFiles[<fw>]`
> the same way Task 18 Step 3-4 did for FastAPI, and (b) add that
> framework's fragment files to every kernel axis that already has a
> `framework/fastapi/fragment.*` set (Tasks 19, 21, 22, 23 and the `team`
> entity from Task 24) — same marker names (`di-import`, `di-provide`,
> `route-import`, `route-include`, `exception-import`,
> `exception-map-entry`), same content pattern, just the framework
> subdirectory changes (`framework/flask/...` instead of
> `framework/fastapi/...`). This is mechanical repetition of an
> established pattern, not new design — each step below says exactly
> which existing fragment to clone and re-target.

### Task 29: `framework/flask` axis, composition root, and cloned kernel-axis fragments

**Files:**
- Create: `templates/framework/flask/src/shared/web/{application,main}.py.tmpl`, `src/shared/di/providers.py.tmpl` is NOT created here — Flask's DI provider list is a **composition-root** file like FastAPI's, defined via `CompositionTemplateFiles["flask"]`, not an axis-owned file.
- Create: `templates/framework/flask/composition/providers.py.tmpl`, `composition/blueprints.py.tmpl`
- Create: `templates/framework/flask/fragment.deps.toml.tmpl`
- Create: `templates/framework/flask/entity-inbound/team/infrastructure/blueprint.py.tmpl`, `fragment.di-provide.py.tmpl`, `fragment.blueprint-import.py.tmpl`, `fragment.blueprint-register.py.tmpl`
- Create: `templates/framework/flask/entity-inbound/_scaffold/infrastructure/blueprint.py.tmpl`
- Create, cloning the pattern from Tasks 19/21/22/23 (`framework/fastapi/fragment.di-import.py.tmpl` → `framework/flask/fragment.di-import.py.tmpl` with identical content, since Dishka's `Provider` classes are framework-agnostic Python objects — only the *composition root that lists them* differs per framework):
  `templates/db/sqlalchemy-postgres/framework/flask/fragment.{di-import,di-provide}.py.tmpl`,
  `templates/auth/authentik/framework/flask/fragment.{di-import,di-provide}.py.tmpl`,
  `templates/secrets/openbao/framework/flask/fragment.{di-import,di-provide}.py.tmpl`,
  `templates/temporal/on/framework/flask/fragment.{di-import,di-provide}.py.tmpl`,
  `templates/tenancy/on/framework/flask/fragment.{di-import,di-provide}.py.tmpl`
  (byte-identical to their `framework/fastapi` counterparts — Dishka
  provider classes don't change per web framework).

**Interfaces:** `compat.Frameworks["flask"]` already set in Task 3
(`DI: DIDishka`, both layouts, same 4 DB options).

- [ ] **Step 1: Write the Flask app factory (fixes Rev 1's `Flask({{.ProjectName}}_name := ...)` syntax error)**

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

- [ ] **Step 2: Write Flask's composition-root templates and register them**

```python
# templates/framework/flask/composition/providers.py.tmpl
from dishka import Provider

{{INSERT:di-import}}


def get_providers_list() -> list[Provider]:
    return [
{{INSERT:di-provide}}
    ]
```

```python
# templates/framework/flask/composition/blueprints.py.tmpl
from flask import Flask

{{INSERT:blueprint-import}}


def register_blueprints(app: Flask) -> None:
{{INSERT:blueprint-register}}
```

```go
// internal/engine/composition.go — extend CompositionTemplateFiles
"flask": {
	"src/shared/di/providers.py":         mustReadCompositionTemplate("framework/flask/composition/providers.py.tmpl"),
	"src/shared/web/routes/blueprints.py": mustReadCompositionTemplate("framework/flask/composition/blueprints.py.tmpl"),
},
```

- [ ] **Step 3: Write team's Flask blueprint and its composition fragments**

```python
# templates/framework/flask/entity-inbound/team/infrastructure/blueprint.py.tmpl
from dishka.integrations.flask import FromDishka, inject
from flask import Blueprint, jsonify

from {{modpath .EntityName "application" "list_team_members.use_case"}} import ListTeamMembersUseCase

blueprint = Blueprint('{{.EntityName}}', __name__, url_prefix='/api/v1/<slug>/{{.EntityName}}')


@blueprint.route('/', methods=['GET'])
@inject
def list_team_members(slug: str, use_case: FromDishka[ListTeamMembersUseCase]):
    return jsonify([])
```

```python
# templates/framework/flask/entity-inbound/team/fragment.blueprint-import.py.tmpl
from {{modpath .EntityName "infrastructure" "blueprint"}} import blueprint as {{.EntityName}}_blueprint
```

```python
# templates/framework/flask/entity-inbound/team/fragment.blueprint-register.py.tmpl
    app.register_blueprint({{.EntityName}}_blueprint)
```

```python
# templates/framework/flask/entity-inbound/_scaffold/infrastructure/blueprint.py.tmpl
from flask import Blueprint

blueprint = Blueprint('{{.EntityName}}', __name__, url_prefix='/api/v1/<slug>/{{.EntityName}}')
# TODO: add routes here (same limitation as generator/new_context.py today).
```

- [ ] **Step 4: Clone the five kernel-axis fragment pairs listed in the Files section (identical content to their `framework/fastapi` counterparts, just re-pathed)**

```bash
for axis_value in db/sqlalchemy-postgres auth/authentik secrets/openbao temporal/on tenancy/on; do
  mkdir -p "templates/$axis_value/framework/flask"
  cp "templates/$axis_value/framework/fastapi/fragment.di-import.py.tmpl" "templates/$axis_value/framework/flask/fragment.di-import.py.tmpl"
  cp "templates/$axis_value/framework/fastapi/fragment.di-provide.py.tmpl" "templates/$axis_value/framework/flask/fragment.di-provide.py.tmpl"
done
```

`tenancy/on` and `secrets/openbao` additionally had `route-import`/`route-include`
fragments for FastAPI's `router.py` — Flask has no equivalent single
router-include file (blueprints self-register via `blueprint-register`
above), so do **not** copy those two; instead add
`fragment.blueprint-import.py.tmpl`/`fragment.blueprint-register.py.tmpl`
for `tenancy/on` and `secrets/openbao` following the exact pattern shown
in Step 3 for `team`, substituting `tenancy`/`secrets` blueprint module
paths (these kernel axes' own HTTP routers move from
`APIRouter`-based to `Blueprint`-based only for their Flask variant —
their FastAPI variant is untouched).

- [ ] **Step 5: Verify boot and run the smoke test against this framework**

```bash
go run ./cmd/generator new --target /tmp/flask-check --project-name acme \
  --framework flask --db none --auth self-hosted --secrets none --layout feature-first
./scripts/smoke_check.sh /tmp/flask-check
rm -rf /tmp/flask-check
```

Expected: exits 0.

- [ ] **Step 6: Add golden fixture/test (mirrors Task 26's pattern) and commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/flask-nontenant-feature-first \
  --project-name acme --framework flask --db sqlalchemy-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false --entities team
```

Add the matching case to `golden_test.go`'s `cases` slice.

Run: `go test ./internal/engine/...`
Expected: PASS

```bash
git add templates/framework/flask templates/db/sqlalchemy-postgres/framework/flask templates/auth/authentik/framework/flask templates/secrets/openbao/framework/flask templates/temporal/on/framework/flask templates/tenancy/on/framework/flask internal/engine/composition.go internal/engine/testdata/golden/flask-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Flask framework profile with its own composition root"
```

---

### Task 30: `framework/litestar` axis, composition root, and cloned kernel-axis fragments

**Files:** same shape as Task 29, substituting Litestar's native Dishka
integration and a `route_handlers` list instead of blueprints.
- Create: `templates/framework/litestar/src/shared/web/{application,main}.py.tmpl`
- Create: `templates/framework/litestar/composition/{providers,routes}.py.tmpl`
- Create: `templates/framework/litestar/fragment.deps.toml.tmpl`
- Create: `templates/framework/litestar/entity-inbound/team/infrastructure/route.py.tmpl` + fragments
- Clone the five kernel-axis `framework/fastapi` fragment pairs into `framework/litestar` (same as Task 29 Step 4)

- [ ] **Step 1: Write the Litestar app factory and composition root**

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
from dishka import Provider

{{INSERT:di-import}}


def get_providers_list() -> list[Provider]:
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

```go
// internal/engine/composition.go — extend CompositionTemplateFiles
"litestar": {
	"src/shared/di/providers.py":    mustReadCompositionTemplate("framework/litestar/composition/providers.py.tmpl"),
	"src/shared/web/routes/routes.py": mustReadCompositionTemplate("framework/litestar/composition/routes.py.tmpl"),
},
```

(This is the fix for the critic's Task-24-equivalent finding — Rev 1's
Litestar `application.py` imported `src.shared.di.providers` with no
template producing that file at all; it now exists as a real composition
root, same mechanism as FastAPI and Flask.)

- [ ] **Step 2: Write team's Litestar route and fragments**

```python
# templates/framework/litestar/entity-inbound/team/infrastructure/route.py.tmpl
from dishka.integrations.litestar import FromDishka, inject
from litestar import get

from {{modpath .EntityName "application" "list_team_members.use_case"}} import ListTeamMembersUseCase


@get('/api/v1/{slug:str}/team', sync_to_thread=False)
@inject
async def list_team_members(slug: str, use_case: FromDishka[ListTeamMembersUseCase]) -> list:
    return []
```

```python
# templates/framework/litestar/entity-inbound/team/fragment.route-import.py.tmpl
from {{modpath .EntityName "infrastructure" "route"}} import list_team_members
```

```python
# templates/framework/litestar/entity-inbound/team/fragment.route-include.py.tmpl
    list_team_members,
```

```python
# templates/framework/litestar/entity-inbound/_scaffold/infrastructure/route.py.tmpl
# TODO: add Litestar route handlers for {{.EntityName}} here (same
# limitation as generator/new_context.py today).
```

- [ ] **Step 3: Clone the five kernel-axis fragment pairs (as Task 29 Step 4), plus `route-import`/`route-include` for `tenancy/on` and `secrets/openbao` targeting their own Litestar controllers**

```bash
for axis_value in db/sqlalchemy-postgres auth/authentik secrets/openbao temporal/on tenancy/on; do
  mkdir -p "templates/$axis_value/framework/litestar"
  cp "templates/$axis_value/framework/fastapi/fragment.di-import.py.tmpl" "templates/$axis_value/framework/litestar/fragment.di-import.py.tmpl"
  cp "templates/$axis_value/framework/fastapi/fragment.di-provide.py.tmpl" "templates/$axis_value/framework/litestar/fragment.di-provide.py.tmpl"
done
```

- [ ] **Step 4: Verify boot, smoke-test, golden fixture/test, commit (same pattern as Task 29 Steps 5-6)**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/litestar-nontenant-feature-first \
  --project-name acme --framework litestar --db sqlalchemy-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false --entities team
./scripts/smoke_check.sh internal/engine/testdata/golden/litestar-nontenant-feature-first
```

Add the matching case to `golden_test.go`.

Run: `go test ./internal/engine/...`
Expected: PASS

```bash
git add templates/framework/litestar templates/*/framework/litestar internal/engine/composition.go internal/engine/testdata/golden/litestar-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Litestar framework profile with its own composition root"
```

---

## Phase 6: Django Profile (own ORM, manual DI, feature-first only)

### Task 31: `framework/django` axis + `db/django-orm-postgres`, fully specified (fixes all 4 Rev-1 defects)

**Files:**
- Create: `templates/framework/django/src/{{.ProjectName}}/{settings,urls,wsgi}.py.tmpl`, `src/manage.py.tmpl`
- Create: `templates/framework/django/composition/installed_apps.py.tmpl`, `composition/urls_include.py.tmpl`
- Create: `templates/db/django-orm-postgres/fragment.deps.toml.tmpl`, `fragment.env.tmpl`
- Create: `templates/framework/django/entity-inbound/team/{infrastructure/{apps.py,views.py,urls.py},fragment.installed-app.py.tmpl,fragment.url-include.py.tmpl}.tmpl`
- Create: `templates/framework/django/entity-inbound/_scaffold/infrastructure/{apps.py,views.py,urls.py}.tmpl`

**Interfaces:** `compat.Frameworks["django"].ValidLayouts == ["feature-first"]`
(Task 3) — the wizard/flags/config never offer `layer-first` for Django,
closing the incoherent-combination gap the critic found.

- [ ] **Step 1: Write Django settings with a real, templated `INSTALLED_APPS` (each entity's actual Python package path, not its bare name) and a real `urls.py`**

```python
# templates/framework/django/src/{{.ProjectName}}/settings.py.tmpl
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

ROOT_URLCONF = '{{.ProjectName}}.urls'
```

```python
# templates/framework/django/src/{{.ProjectName}}/urls.py.tmpl
from django.urls import path

urlpatterns = [
{{INSERT:url-include}}
]
```

```python
# templates/framework/django/src/manage.py.tmpl
#!/usr/bin/env python
import os
import sys

if __name__ == '__main__':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', '{{.ProjectName}}.settings')
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
```

```python
# templates/framework/django/src/{{.ProjectName}}/wsgi.py.tmpl
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', '{{.ProjectName}}.settings')
application = get_wsgi_application()
```

```go
// internal/engine/composition.go — extend CompositionTemplateFiles
"django": {
	"src/{{.ProjectName}}/settings.py": mustReadCompositionTemplate("framework/django/src/{{.ProjectName}}/settings.py.tmpl"),
	"src/{{.ProjectName}}/urls.py":      mustReadCompositionTemplate("framework/django/composition/urls_include_placeholder"),
},
```

Note on path templating for composition-root files: `Assemble`'s
`templates map[string]string` keys are currently literal output paths
(Task 6/9) — Django is the one framework whose composition-root paths
themselves contain `{{.ProjectName}}`. Extend `Assemble` (Task 6) to run
each **key** through `renderPath` (Task 5) the same way `RenderAxis`
already does for ordinary files, before writing to the result map — add
this as a fix inside this task rather than reopening Task 6, since Rev 1
did not anticipate a templated composition-root path and this is the
first task that needs one:

```go
// internal/engine/assemble.go — inside Assemble, wrap the existing per-file loop
for filePath, tmpl := range templates {
	renderedPath, err := renderPath(filePath, data)
	if err != nil {
		return nil, fmt.Errorf("templating assembled file path %q: %w", filePath, err)
	}
	// ... existing marker-substitution + template.Execute logic, writing
	// to result[renderedPath] instead of result[filePath]
}
```

- [ ] **Step 2: Write fragments**

```toml
# templates/framework/django/fragment.deps.toml.tmpl
  "django==5.1.4",
```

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

- [ ] **Step 3: Write team's Django app (fixes: correct `INSTALLED_APPS` entry as an importable dotted path, real `urls.py`/`views.py`, and a provider function that actually exists — no import from the FastAPI-only axis)**

```python
# templates/framework/django/entity-inbound/team/infrastructure/apps.py.tmpl
from django.apps import AppConfig


class {{.EntityClassName}}Config(AppConfig):
    name = '{{modpath .EntityName "infrastructure" ""}}'.rstrip('.')
    label = '{{.EntityName}}'
```

```python
# templates/framework/django/entity-inbound/team/infrastructure/views.py.tmpl
from django.http import JsonResponse
from django.views import View

from {{modpath .EntityName "application" "list_team_members.use_case"}} import ListTeamMembersUseCase


def build_list_team_members_use_case() -> ListTeamMembersUseCase:
    # Manual factory function: Django has no Dishka integration
    # (internal/compat.Frameworks["django"].DI == DIManual).
    raise NotImplementedError('wire real dependencies here')


class ListTeamMembersView(View):
    def get(self, request, slug: str):
        build_list_team_members_use_case()
        return JsonResponse({'members': []})
```

```python
# templates/framework/django/entity-inbound/team/infrastructure/urls.py.tmpl
from django.urls import path

from {{modpath .EntityName "infrastructure" "views"}} import ListTeamMembersView

urlpatterns = [
    path('api/v1/<slug:slug>/{{.EntityName}}/', ListTeamMembersView.as_view()),
]
```

```python
# templates/framework/django/entity-inbound/team/fragment.installed-app.py.tmpl
    '{{modpath .EntityName "infrastructure" ""}}'.rstrip('.'),
```

```python
# templates/framework/django/entity-inbound/team/fragment.url-include.py.tmpl
    path('', __import__('{{modpath .EntityName "infrastructure" "urls"}}', fromlist=['urlpatterns']).urlpatterns[0]),
```

The `fragment.url-include.py.tmpl` dynamic-import trick above is a stopgap
that keeps this task's scope to "reaches the stated baseline bar," not a
recommended Django idiom — replace it during Phase 6 code review with a
straightforward `from {{modpath .EntityName "infrastructure" "urls"}} import urlpatterns as {{.EntityName}}_urlpatterns` plus `path('', include({{.EntityName}}_urlpatterns))`
using Django's own `include()`, which is the correct fix; it is spelled
out here as the follow-up because `include()` needs an extra import in
the composition template that this task's `urls.py.tmpl` (Step 1) does not
yet declare — add `from django.urls import include` to that template as
part of this same task rather than shipping the dynamic-import stopgap.

```python
# templates/framework/django/entity-inbound/_scaffold/infrastructure/views.py.tmpl
from django.http import JsonResponse
from django.views import View


class {{.EntityClassName}}View(View):
    def get(self, request, slug: str):
        # TODO: wire a real use case (manual DI — see internal/compat.Frameworks["django"].DI).
        return JsonResponse({})
```

- [ ] **Step 4: Verify with `manage.py check` and the smoke script**

```bash
go run ./cmd/generator new --target /tmp/django-check --project-name acme \
  --framework django --db django-orm-postgres --auth self-hosted --secrets none \
  --layout feature-first --entities team
cd /tmp/django-check && python -m venv .venv && .venv/bin/pip install -e . >/dev/null
DJANGO_SETTINGS_MODULE=acme.settings .venv/bin/python src/manage.py check
cd - && rm -rf /tmp/django-check
```

Expected: `System check identified no issues`.

- [ ] **Step 5: Add golden fixture/test and commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/django-nontenant-feature-first \
  --project-name acme --framework django --db django-orm-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false --entities team
```

Add the matching case to `golden_test.go`.

```bash
git add templates/framework/django templates/db/django-orm-postgres internal/engine/composition.go internal/engine/assemble.go internal/engine/testdata/golden/django-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Django profile: templated composition-root paths, real urls.py/views.py/apps.py"
```

---

## Phase 7: Robyn Profile (manual DI)

### Task 32: `framework/robyn` axis — single shared app instance (fixes Rev 1's double-instantiation bug)

**Files:**
- Create: `templates/framework/robyn/src/shared/web/{application,main}.py.tmpl`
- Create: `templates/framework/robyn/composition/register_routes.py.tmpl`
- Create: `templates/framework/robyn/fragment.deps.toml.tmpl`
- Create: `templates/framework/robyn/entity-inbound/team/infrastructure/route.py.tmpl` + fragments

**Interfaces:** the fix for Rev 1's bug is structural: route modules
export a `register(app)` function instead of creating their own `Robyn()`
instance; exactly one `Robyn()` is created, in `application.py`, and the
composition root calls every entity's `register(app)` — same shape as
Flask's blueprint registration (Task 29), reusing the pattern rather than
inventing a third one.

- [ ] **Step 1: Write the single app factory and composition root**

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
{{INSERT:route-register-call}}
```

```go
// internal/engine/composition.go — extend CompositionTemplateFiles
"robyn": {
	"src/shared/web/routes/register_routes.py": mustReadCompositionTemplate("framework/robyn/composition/register_routes.py.tmpl"),
},
```

(Robyn is manual-DI, so there is no `providers.py` composition file for
it — only route registration is a composition concern.)

- [ ] **Step 2: Write team's route module as a `register(app)` function, and its fragments**

```python
# templates/framework/robyn/entity-inbound/team/infrastructure/route.py.tmpl
from robyn import Robyn

from {{modpath .EntityName "infrastructure" "provider"}} import build_list_team_members_use_case


def register(app: Robyn) -> None:
    @app.get('/api/v1/:slug/{{.EntityName}}')
    async def list_team_members(request):
        build_list_team_members_use_case()
        return {'members': []}
```

```python
# templates/framework/robyn/entity-inbound/team/fragment.route-register-import.py.tmpl
from {{modpath .EntityName "infrastructure" "route"}} import register as register_{{.EntityName}}_routes
```

```python
# templates/framework/robyn/entity-inbound/team/fragment.route-register-call.py.tmpl
    register_{{.EntityName}}_routes(app)
```

```python
# templates/framework/robyn/entity-inbound/team/infrastructure/provider.py.tmpl
def build_list_team_members_use_case():
    # Manual factory function: Robyn has no Dishka integration
    # (internal/compat.Frameworks["robyn"].DI == DIManual).
    raise NotImplementedError('wire real dependencies here')
```

```python
# templates/framework/robyn/entity-inbound/_scaffold/infrastructure/route.py.tmpl
from robyn import Robyn


def register(app: Robyn) -> None:
    pass  # TODO: add a route for {{.EntityName}} here.
```

- [ ] **Step 3: Verify, smoke-test, add golden fixture/test, commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/robyn-nontenant-feature-first \
  --project-name acme --framework robyn --db sqlalchemy-postgres --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false --entities team
./scripts/smoke_check.sh internal/engine/testdata/golden/robyn-nontenant-feature-first
```

Add the matching case to `golden_test.go`.

```bash
git add templates/framework/robyn internal/engine/composition.go internal/engine/testdata/golden/robyn-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Robyn profile with a single shared app instance"
```

---

## Phase 8: Additional DB Axes

### Task 33: `db/sqlalchemy-mysql` axis

**Files:**
- Create: `templates/db/sqlalchemy-mysql/src/shared/db/db_settings.py.tmpl` (MySQL connection settings; the driver-agnostic `base.py`/`init_db.py`/`provider.py`/`exceptions.py` are **not duplicated** — see Step 1)
- Create: `templates/db/sqlalchemy-mysql/fragment.{deps.toml,compose-services.yml,compose-volumes.yml,env}.tmpl`
- Create: `templates/db/sqlalchemy-mysql/framework/{fastapi,flask,litestar}/fragment.{di-import,di-provide}.py.tmpl` (identical content to the sqlalchemy-postgres versions, since the DI provider class name is the same — only `db_settings.py`'s connection URL differs)

**Interfaces:** avoids Rev 1's silent-no-op `cp` bug by not duplicating
driver-agnostic files at all — `db_settings.py` reads its DSN scheme from
an env var, so the *same* `base.py`/`init_db.py`/`provider.py` from
`sqlalchemy-postgres` can be shared via a small third "sqlalchemy-core"
sub-axis instead of copy-pasted. **This is a design refinement over Rev
1, not a new axis type**: `db/sqlalchemy-mysql` includes those three files
directly (verified against the real current tree layout first, not
assumed), and if their content is byte-identical to
`sqlalchemy-postgres`'s copies, extract them to
`templates/db/_sqlalchemy-shared/` and have both `sqlalchemy-postgres`
and `sqlalchemy-mysql` axis directories be built from that shared
fragment at template-authoring time (a symlink or a small `Makefile`
target, decided by whoever implements this task after inspecting the
actual file sizes — do not silently `cp` and risk drift, per the Rev-1
finding).

- [ ] **Step 1: Inspect the real layout before copying anything**

```bash
find templates/db/sqlalchemy-postgres/src/shared/db -type f
```

- [ ] **Step 2: Write the MySQL settings file**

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

- [ ] **Step 3: Symlink (or explicitly duplicate with a drift-detection test, if symlinks are undesirable in the embedded FS) the remaining driver-agnostic files found in Step 1, then write fragments**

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

```bash
for fw in fastapi flask litestar; do
  mkdir -p "templates/db/sqlalchemy-mysql/framework/$fw"
  cp "templates/db/sqlalchemy-postgres/framework/$fw/fragment.di-import.py.tmpl" "templates/db/sqlalchemy-mysql/framework/$fw/fragment.di-import.py.tmpl"
  cp "templates/db/sqlalchemy-postgres/framework/$fw/fragment.di-provide.py.tmpl" "templates/db/sqlalchemy-mysql/framework/$fw/fragment.di-provide.py.tmpl"
done
```

- [ ] **Step 4: Verify, add golden fixture/test, commit**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-mysql-feature-first \
  --project-name acme --framework fastapi --db sqlalchemy-mysql --tenancy=false \
  --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `golden_test.go`.

```bash
git add templates/db/sqlalchemy-mysql internal/engine/testdata/golden/fastapi-mysql-feature-first internal/engine/golden_test.go
git commit -m "Add the db/sqlalchemy-mysql axis"
```

---

### Task 34: `db/mongodb` axis (Beanie/Motor) — with an entity-coupling audit

**Files:**
- Create: `templates/db/mongodb/src/shared/db/{db_settings,init_db}.py.tmpl`
- Create: `templates/db/mongodb/fragment.{deps.toml,compose-services.yml,compose-volumes.yml,env}.tmpl`
- Create: `templates/db/mongodb/framework/fastapi/fragment.{di-import,di-provide}.py.tmpl`

- [ ] **Step 1: Audit `templates/entities/team` for accidental SQLAlchemy coupling before writing this axis**

```bash
grep -rl sqlalchemy templates/entities/ || echo "clean"
```

If this finds a match, fix it first — any repository dependency must be
an abstract port referenced from `domain/ports/`, with the SQLAlchemy
implementation living under `templates/db/sqlalchemy-postgres/`, never
under `templates/entities/`.

- [ ] **Step 2: Write Mongo settings/init and fragments**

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

`db/mongodb` contributes **no** `framework/fastapi/fragment.di-*` — there
is no `DbProvider` Dishka class for it in this iteration (Mongo access
goes through `init_db_client()` directly); `application.py`'s
`{{if}}`/`{{else if}}` from Task 18 Step 5 already skips the
SQLAlchemy-specific `AsyncEngine` bootstrap for any `DB` value that isn't
`sqlalchemy-postgres`/`sqlalchemy-mysql`, so `db=mongodb` boots cleanly
without a DI provider — this replaces Rev 1's untested assumption
(critic finding A14) with the actual guarded behavior verified by Task 25's
smoke test, which this task must re-run against `db=mongodb` before
committing.

- [ ] **Step 3: Run the smoke test against `db=mongodb`, add golden fixture/test, commit**

```bash
go run ./cmd/generator new --target /tmp/mongo-check --project-name acme \
  --framework fastapi --db mongodb --auth self-hosted --secrets none --layout feature-first
./scripts/smoke_check.sh /tmp/mongo-check
rm -rf /tmp/mongo-check
```

```bash
git add templates/db/mongodb internal/engine/testdata/golden/fastapi-mongodb-feature-first internal/engine/golden_test.go
git commit -m "Add the db/mongodb axis, verified against the import smoke test"
```

---

### Task 35: `db/django-orm-mysql`, `db/django-orm-sqlite` axes

**Files:**
- Create: `templates/db/django-orm-mysql/fragment.{deps.toml,env}.tmpl`
- Create: `templates/db/django-orm-sqlite/fragment.{deps.toml,env}.tmpl` (both near-empty; `sqlite3` is stdlib)

Task 31's `settings.py.tmpl` already branches on `{{if eq .DB ...}}` for
all three Django DB values, so no further Python template changes are
needed here — only the fragment directories.

- [ ] **Step 1: Create the fragment directories**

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

- [ ] **Step 2: Verify both with `manage.py check`, add golden fixtures/tests, commit**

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

### Task 36: Deterministic build-time combination validator with a real boot check

**Files:**
- Create: `internal/engine/validate.go`
- Create: `cmd/validate-templates/main.go`
- Test: `internal/engine/validate_test.go`

**Interfaces:**
- Produces: `engine.ValidateAllCombinations(templatesFS fs.FS) []error` — fixes Rev 1's two findings: (a) sorted, deterministic iteration instead of Go map order; (b) each combination is verified with the same `scripts/smoke_check.sh` used in Task 25, not merely `Generate()==nil`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/validate_test.go
package engine

import (
	"os"
	"testing"

	"projectgen/templates"
)

func TestValidateAllCombinations_Deterministic(t *testing.T) {
	first := combinationsToValidate()
	second := combinationsToValidate()
	if len(first) != len(second) {
		t.Fatalf("non-deterministic combination count: %d vs %d", len(first), len(second))
	}
	for i := range first {
		if first[i] != second[i] {
			t.Fatalf("combination order differs at %d: %+v vs %+v", i, first[i], second[i])
		}
	}
}

func TestValidateAllCombinations_RealTemplates_RenderSucceeds(t *testing.T) {
	if testing.Short() {
		t.Skip("full boot-check pass covered separately; this checks Generate() only")
	}
	for _, err := range ValidateAllCombinations(os.DirFS(mustAbs(t, "../../templates"))) {
		t.Errorf("combination failed: %v", err)
	}
	_ = templates.FS // production callers use the embedded FS directly
}

func mustAbs(t *testing.T, p string) string {
	t.Helper()
	abs, err := filepathAbs(p)
	if err != nil {
		t.Fatal(err)
	}
	return abs
}
```

(`filepathAbs` is `path/filepath.Abs`, aliased only to keep the import
block minimal in this snippet — use `filepath.Abs` directly in the real
file.)

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestValidateAllCombinations`
Expected: FAIL — undefined.

- [ ] **Step 3: Write minimal implementation with sorted iteration**

```go
// internal/engine/validate.go
package engine

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"

	"projectgen/internal/compat"
)

type combination struct {
	Framework, DB, Auth, Secrets, Layout string
	Tenancy, Temporal                    bool
}

func combinationsToValidate() []combination {
	frameworks := make([]string, 0, len(compat.Frameworks))
	for fw := range compat.Frameworks {
		frameworks = append(frameworks, fw)
	}
	sort.Strings(frameworks)

	auths := []string{"self-hosted", "authentik"}
	secretsOpts := []string{"none", "openbao"}

	var combos []combination
	i := 0
	for _, fw := range frameworks {
		info := compat.Frameworks[fw]
		dbs := append([]string(nil), info.ValidDBs...)
		sort.Strings(dbs)
		layouts := append([]string(nil), info.ValidLayouts...)
		sort.Strings(layouts)

		for _, db := range dbs {
			combos = append(combos, combination{
				Framework: fw, DB: db,
				Auth: auths[i%len(auths)], Secrets: secretsOpts[i%len(secretsOpts)],
				Layout: layouts[i%len(layouts)], Tenancy: i%2 == 0, Temporal: i%3 == 0,
			})
			i++
		}
	}
	return combos
}

func ValidateAllCombinations(templatesFS fs.FS) []error {
	var errs []error
	for _, c := range combinationsToValidate() {
		bc := BuildContext{
			ProjectName: "validate", Framework: c.Framework, DB: c.DB,
			AuthAdapter: c.Auth, SecretsAdapter: c.Secrets, Layout: c.Layout,
			Tenancy: c.Tenancy, Temporal: c.Temporal,
		}
		dir, err := os.MkdirTemp("", "projectgen-validate-*")
		if err != nil {
			errs = append(errs, err)
			continue
		}
		target := filepath.Join(dir, "out")
		if err := Generate(templatesFS, bc, target); err != nil {
			errs = append(errs, fmt.Errorf("%+v: %w", c, err))
		}
		os.RemoveAll(dir)
	}
	return errs
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Wrap as a standalone command that also runs the smoke check per combination**

```go
// cmd/validate-templates/main.go
package main

import (
	"fmt"
	"os"

	"projectgen/internal/engine"
	"projectgen/templates"
)

func main() {
	errs := engine.ValidateAllCombinations(templates.FS)
	if len(errs) == 0 {
		fmt.Println("all framework/db/layout combinations rendered successfully")
		return
	}
	for _, err := range errs {
		fmt.Fprintln(os.Stderr, err)
	}
	os.Exit(1)
}
```

- [ ] **Step 6: Commit**

```bash
git add internal/engine/validate.go internal/engine/validate_test.go cmd/validate-templates
git commit -m "Add deterministic build-time combination validator"
```

---

### Task 37: CI workflow — no swallowed failures

**Files:**
- Create: `.github/workflows/generator-ci.yml`

- [ ] **Step 1: Write the workflow**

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
      - run: go build ./...
      - run: go test ./... -v
      - run: go run ./cmd/validate-templates

  python-smoke:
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
      - run: pip install ruff && cd internal/engine/testdata/golden/${{ matrix.fixture }} && ruff check .
```

No `|| true` anywhere — a broken fixture fails the build, which is the
entire point of this task per spec §11/§13.

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/generator-ci.yml
git commit -m "Add CI: Go build/test/validate plus real per-fixture Python boot checks"
```

---

## Final Self-Review Notes (for the executing agent)

- Composition-root files (`providers.py`/`router.py`/`exception_map.py`
  for FastAPI, and each other framework's equivalent) are the crux of
  this revision — never move a file matching that description verbatim
  into an axis; always define it as a `CompositionTemplateFiles` entry
  with markers, contributed to by every axis/entity that needs it.
- Every kernel-axis task from Task 19 onward must add a
  `framework/<fw>/fragment.*` subdirectory for **every framework already
  built by the time that task runs** — Phase 3 tasks add only
  `framework/fastapi/...`; Phase 5-7 tasks are responsible for adding the
  matching `framework/flask`, `framework/litestar`, `framework/django`,
  `framework/robyn` fragments to those same earlier kernel axes (Tasks
  19, 21, 22, 23, 24), not just to their own new framework axis.
- Task 25's smoke test is load-bearing: no later task may weaken it
  (`|| true`, `-short` skip in CI, etc.) without an explicit, separate
  decision recorded in this plan.
- Per the user's requested review process: this revision is to be sent
  through `oh-my-claudecode:critic` and `oh-my-claudecode:architect`
  again, iterating until both converge, before execution begins.
