# Project Generator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the fixed FastAPI+SQLAlchemy multitenant template with a
single portable Go binary that scaffolds backend projects across multiple
frameworks/DBs/tenancy-modes/layouts via a wizard, and can add new bounded
contexts to an already-generated project.

**Architecture:** A template-composition engine (`internal/engine`) renders
independent "axes" (framework, db, auth, secrets, temporal, tenancy) from
embedded Go templates into an in-memory file set, resolves entity file
paths through a pluggable layout strategy (feature-first vs layer-first),
assembles shared files (pyproject/docker-compose/env/README) from
per-axis fragments, and writes the result atomically. A wizard
(interactive, config-file, or flags) builds the `BuildContext` that
drives the engine; the same engine, given an existing project's
`.generator/manifest.yaml`, powers `add-entity`.

**Tech Stack:** Go 1.22+, `text/template`, `embed`, `github.com/AlecAivazis/survey/v2` (interactive prompts), `gopkg.in/yaml.v3` (manifest + config). Generated projects remain Python (FastAPI/Django/Flask/Litestar/Robyn).

**Spec:** `docs/superpowers/specs/2026-09-11-project-generator-design.md`

## Global Constraints

- Single Go binary; all project templates embedded via `go:embed` — no external template files needed at runtime (`Spec §2`).
- DDD/hexagonal layering (`domain/application/infrastructure` per bounded context) applies uniformly to every framework, including Django and Flask; only the inbound HTTP adapter and DI wiring are framework-specific (`Spec §2`).
- Auth, secrets, and Temporal are ports; Authentik/OpenBao are one swappable adapter each, independent of the tenancy choice (`Spec §2`).
- Manifest file is always `.generator/manifest.yaml` at the generated project's root, with the exact fields in `Spec §5` (`generator_version`, `framework`, `db`, `tenancy`, `layout`, `auth_adapter`, `secrets_adapter`, `temporal`, `entities`).
- `add-entity` requires that manifest to exist and never re-asks questions it already answers (`Spec §8`).
- Framework→DB compatibility is an explicit allow-list (`Spec §6`), enforced identically in interactive, config-file, and flag input modes (`Spec §9`).
- Generation is atomic: render into a temp directory, then one `os.Rename` into the target; no partially-generated project on failure (`Spec §7`, `§10`).
- Two file-path axes exist for shared files: axis-owned files (collision = build error) and fragment-contributed files assembled at named insertion points (`Spec §7`).
- Testing uses pairwise/representative golden fixtures, not all 80+ combinations, plus lint/import smoke tests for Python profiles (`Spec §11`).

## Plan Structure Note

This plan is organized in phases within one continuous document, executed
end-to-end by the subagent team as agreed. Phases 0–4 build the engine and
bring up one fully working reference profile (FastAPI + SQLAlchemy/PostgreSQL,
exercising every other axis — tenancy on/off, both auth adapters, both
secrets adapters, temporal on/off, both layouts, add-entity, all three
input modes). Phases 5–8 add the remaining frameworks and DB axes by
reusing that engine unchanged — each such task is scoped to "one axis's
templates + its compatibility entry + its golden test," per the baseline
in spec §3 (bootable app, DDD layering, one demo bounded context, DI
wiring, ports wired to chosen adapters — not full feature parity with the
reference profile). Phase 9 wires CI.

---

## Phase 0: Go Foundation

### Task 1: Go module, CLI skeleton, subcommand dispatch

**Files:**
- Create: `go.mod`, `go.sum`
- Create: `cmd/generator/main.go`
- Test: `cmd/generator/main_test.go`

**Interfaces:**
- Produces: `main()` dispatching `os.Args[1]` to `"new"` or `"add-entity"`; a `run(args []string, stdout, stderr io.Writer) int` function that later tasks' commands plug into.

- [ ] **Step 1: Initialize the Go module**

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
Expected: FAIL — `run` is undefined.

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

### Task 2: Manifest schema

**Files:**
- Create: `internal/manifest/manifest.go`
- Test: `internal/manifest/manifest_test.go`

**Interfaces:**
- Consumes: nothing (leaf package).
- Produces: `manifest.Manifest` struct with fields `GeneratorVersion, Framework, DB string; Tenancy, Temporal bool; Layout, AuthAdapter, SecretsAdapter string; Entities []string`; `manifest.Load(path string) (*Manifest, error)`; `(*Manifest) Save(path string) error`.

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
		Framework:        "fastapi",
		DB:               "sqlalchemy-postgres",
		Tenancy:          true,
		Layout:           "feature-first",
		AuthAdapter:      "authentik",
		SecretsAdapter:   "openbao",
		Temporal:         false,
		Entities:         []string{"team", "secrets"},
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
Expected: FAIL — package/types undefined.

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

- [ ] **Step 4: Fetch the yaml dependency and run tests**

```bash
go get gopkg.in/yaml.v3
go test ./internal/manifest/...
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add go.mod go.sum internal/manifest/
git commit -m "Add project manifest schema and load/save"
```

---

### Task 3: Compatibility table

**Files:**
- Create: `internal/compat/compat.go`
- Test: `internal/compat/compat_test.go`

**Interfaces:**
- Consumes: nothing.
- Produces: `compat.DIMechanism` (`DIDishka`, `DIManual`); `compat.FrameworkInfo{Name string; ValidDBs []string; DI DIMechanism}`; `compat.Frameworks map[string]FrameworkInfo`; `compat.ValidDBsFor(framework string) ([]string, error)`; `compat.Validate(framework, db string) error`.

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
	if len(dbs) != len(want) {
		t.Fatalf("got %v dbs, want %d entries", dbs, len(want))
	}
	for _, d := range dbs {
		if !want[d] {
			t.Errorf("unexpected db %q for fastapi", d)
		}
	}
}

func TestValidDBsFor_UnknownFramework_Errors(t *testing.T) {
	if _, err := ValidDBsFor("bogus"); err == nil {
		t.Fatalf("expected error for unknown framework")
	}
}

func TestValidate_DjangoWithSQLAlchemy_Rejected(t *testing.T) {
	if err := Validate("django", "sqlalchemy-postgres"); err == nil {
		t.Fatalf("expected django+sqlalchemy-postgres to be rejected")
	}
}

func TestValidate_DjangoWithDjangoOrm_Accepted(t *testing.T) {
	if err := Validate("django", "django-orm-postgres"); err != nil {
		t.Fatalf("expected django+django-orm-postgres to be valid, got %v", err)
	}
}

func TestValidate_FastAPIWithSQLAlchemy_Accepted(t *testing.T) {
	if err := Validate("fastapi", "sqlalchemy-postgres"); err != nil {
		t.Fatalf("expected fastapi+sqlalchemy-postgres to be valid, got %v", err)
	}
}

func TestFrameworks_DIAssignment(t *testing.T) {
	cases := map[string]DIMechanism{
		"fastapi":  DIDishka,
		"flask":    DIDishka,
		"litestar": DIDishka,
		"robyn":    DIManual,
		"django":   DIManual,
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

type FrameworkInfo struct {
	Name     string
	ValidDBs []string
	DI       DIMechanism
}

var Frameworks = map[string]FrameworkInfo{
	"fastapi": {
		Name:     "fastapi",
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
		DI:       DIDishka,
	},
	"flask": {
		Name:     "flask",
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
		DI:       DIDishka,
	},
	"litestar": {
		Name:     "litestar",
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
		DI:       DIDishka,
	},
	"robyn": {
		Name:     "robyn",
		ValidDBs: []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"},
		DI:       DIManual,
	},
	"django": {
		Name:     "django",
		ValidDBs: []string{"django-orm-postgres", "django-orm-mysql", "django-orm-sqlite", "mongodb"},
		DI:       DIManual,
	},
}

func ValidDBsFor(framework string) ([]string, error) {
	info, ok := Frameworks[framework]
	if !ok {
		return nil, fmt.Errorf("unknown framework %q", framework)
	}
	return info.ValidDBs, nil
}

func Validate(framework, db string) error {
	dbs, err := ValidDBsFor(framework)
	if err != nil {
		return err
	}
	for _, d := range dbs {
		if d == db {
			return nil
		}
	}
	return fmt.Errorf("db %q is not valid for framework %q (valid: %v)", db, framework, dbs)
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/compat/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/compat/
git commit -m "Add framework/db compatibility table"
```

---

## Phase 1: Template Composition Engine Core

### Task 4: BuildContext and active-axes computation

**Files:**
- Create: `internal/engine/context.go`
- Test: `internal/engine/context_test.go`

**Interfaces:**
- Consumes: nothing new.
- Produces: `engine.BuildContext{Framework, DB, Layout, AuthAdapter, SecretsAdapter, ProjectName, ModulePath string; Tenancy, Temporal bool; Entities []string}`; `engine.AxisSelection{Axis, Value string}`; `(BuildContext) ActiveAxes() []AxisSelection`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/context_test.go
package engine

import "testing"

func TestActiveAxes_IncludesAllCoreAxes(t *testing.T) {
	bc := BuildContext{
		Framework:      "fastapi",
		DB:             "sqlalchemy-postgres",
		AuthAdapter:    "authentik",
		SecretsAdapter: "openbao",
		Tenancy:        true,
		Temporal:       false,
	}
	axes := bc.ActiveAxes()

	want := map[string]string{
		"base":     "default",
		"framework": "fastapi",
		"db":       "sqlalchemy-postgres",
		"auth":     "authentik",
		"secrets":  "openbao",
		"tenancy":  "on",
		"temporal": "off",
	}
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
	axes := bc.ActiveAxes()
	found := map[string]string{}
	for _, a := range axes {
		found[a.Axis] = a.Value
	}
	if found["tenancy"] != "off" {
		t.Errorf("tenancy axis = %q, want off", found["tenancy"])
	}
	if found["temporal"] != "on" {
		t.Errorf("temporal axis = %q, want on", found["temporal"])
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
	Framework      string
	DB             string
	Layout         string
	AuthAdapter    string
	SecretsAdapter string
	ProjectName    string
	ModulePath     string
	Tenancy        bool
	Temporal       bool
	Entities       []string
}

type AxisSelection struct {
	Axis  string
	Value string
}

func (bc BuildContext) ActiveAxes() []AxisSelection {
	tenancy := "off"
	if bc.Tenancy {
		tenancy = "on"
	}
	temporal := "off"
	if bc.Temporal {
		temporal = "on"
	}
	return []AxisSelection{
		{Axis: "base", Value: "default"},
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
git commit -m "Add BuildContext and active-axes computation"
```

---

### Task 5: Per-axis renderer over embedded templates

**Files:**
- Create: `internal/engine/render.go`
- Create: `internal/engine/testdata/templates/framework/demo/main.py.tmpl` (test fixture)
- Create: `internal/engine/testdata/templates/framework/demo/fragment.deps.toml.tmpl` (test fixture)
- Test: `internal/engine/render_test.go`

**Interfaces:**
- Consumes: `BuildContext` (Task 4).
- Produces: `engine.RenderedFile{RelPath string; Content []byte}`; `engine.RenderedFragment{Name string; Content []byte}`; `engine.AxisOutput{Files []RenderedFile; Fragments []RenderedFragment}`; `engine.RenderAxis(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, error)`.

- [ ] **Step 1: Create the test fixture templates**

```
mkdir -p internal/engine/testdata/templates/framework/demo
```

```python
# internal/engine/testdata/templates/framework/demo/main.py.tmpl
# Generated for {{.ProjectName}}
print("hello from {{.Framework}}")
```

```toml
# internal/engine/testdata/templates/framework/demo/fragment.deps.toml.tmpl
demo-framework = "1.0.0"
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

	if len(out.Files) != 1 {
		t.Fatalf("got %d files, want 1: %+v", len(out.Files), out.Files)
	}
	if out.Files[0].RelPath != "main.py" {
		t.Errorf("RelPath = %q, want %q", out.Files[0].RelPath, "main.py")
	}
	if got := string(out.Files[0].Content); got != "# Generated for acme\nprint(\"hello from demo\")\n" {
		t.Errorf("Content = %q", got)
	}

	if len(out.Fragments) != 1 {
		t.Fatalf("got %d fragments, want 1: %+v", len(out.Fragments), out.Fragments)
	}
	if out.Fragments[0].Name != "deps" {
		t.Errorf("Fragment name = %q, want %q", out.Fragments[0].Name, "deps")
	}
}

func TestRenderAxis_MissingAxisValue_Errors(t *testing.T) {
	fsys := os.DirFS("testdata")
	_, err := RenderAxis(fsys, "framework", "does-not-exist", BuildContext{})
	if err == nil {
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

func RenderAxis(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, error) {
	root := path.Join("templates", axis, value)
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return AxisOutput{}, fmt.Errorf("axis %s/%s not found: %w", axis, value, err)
	}

	var out AxisOutput
	err := fs.WalkDir(templatesFS, root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() {
			return nil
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

		base := path.Base(rel)
		outPath := strings.TrimSuffix(rel, ".tmpl")
		if strings.HasPrefix(base, "fragment.") {
			name := strings.TrimSuffix(strings.TrimPrefix(base, "fragment."), ".tmpl")
			name = strings.SplitN(name, ".", 2)[0]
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
git commit -m "Add per-axis template renderer"
```

---

### Task 6: File assembler (fragment merge)

**Files:**
- Create: `internal/engine/assemble.go`
- Test: `internal/engine/assemble_test.go`

**Interfaces:**
- Consumes: `RenderedFragment` (Task 5).
- Produces: `engine.AssembleSharedFiles(fragmentsByName map[string][]RenderedFragment, baseTemplates map[string]string) (map[string][]byte, error)`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/assemble_test.go
package engine

import (
	"strings"
	"testing"
)

func TestAssembleSharedFiles_MergesFragmentsAtMarker(t *testing.T) {
	base := map[string]string{
		"pyproject.toml": "[project]\ndependencies = [\n{{INSERT:deps}}\n]\n",
	}
	fragments := map[string][]RenderedFragment{
		"deps": {
			{Name: "deps", Content: []byte(`  "fastapi==0.115.5",`)},
			{Name: "deps", Content: []byte(`  "sqlalchemy==2.0.36",`)},
		},
	}

	out, err := AssembleSharedFiles(fragments, base)
	if err != nil {
		t.Fatalf("AssembleSharedFiles error: %v", err)
	}
	content := string(out["pyproject.toml"])
	if !strings.Contains(content, `"fastapi==0.115.5",`) || !strings.Contains(content, `"sqlalchemy==2.0.36",`) {
		t.Fatalf("expected both fragments merged, got:\n%s", content)
	}
	if strings.Contains(content, "{{INSERT:deps}}") {
		t.Fatalf("marker was not replaced:\n%s", content)
	}
}

func TestAssembleSharedFiles_NoFragmentsForMarker_LeavesEmpty(t *testing.T) {
	base := map[string]string{
		"README.md": "# Project\n{{INSERT:readme}}\n",
	}
	out, err := AssembleSharedFiles(map[string][]RenderedFragment{}, base)
	if err != nil {
		t.Fatalf("AssembleSharedFiles error: %v", err)
	}
	if strings.Contains(string(out["README.md"]), "{{INSERT:readme}}") {
		t.Fatalf("expected marker replaced with empty content")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestAssembleSharedFiles`
Expected: FAIL — `AssembleSharedFiles` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/assemble.go
package engine

import (
	"bytes"
	"fmt"
)

func AssembleSharedFiles(fragmentsByName map[string][]RenderedFragment, baseTemplates map[string]string) (map[string][]byte, error) {
	result := make(map[string][]byte, len(baseTemplates))
	for filePath, tmpl := range baseTemplates {
		content := tmpl
		for name, frags := range fragmentsByName {
			marker := fmt.Sprintf("{{INSERT:%s}}", name)
			var merged bytes.Buffer
			for i, f := range frags {
				if i > 0 {
					merged.WriteByte('\n')
				}
				merged.Write(f.Content)
			}
			content = replaceAll(content, marker, merged.String())
		}
		// Replace any remaining, unused markers with empty content.
		content = stripUnresolvedMarkers(content)
		result[filePath] = []byte(content)
	}
	return result, nil
}

func replaceAll(s, old, new string) string {
	for {
		idx := indexOf(s, old)
		if idx == -1 {
			return s
		}
		s = s[:idx] + new + s[idx+len(old):]
	}
}

func indexOf(s, sub string) int {
	return bytes.Index([]byte(s), []byte(sub))
}

func stripUnresolvedMarkers(s string) string {
	for {
		start := indexOf(s, "{{INSERT:")
		if start == -1 {
			return s
		}
		end := indexOf(s[start:], "}}")
		if end == -1 {
			return s
		}
		s = s[:start] + s[start+end+2:]
	}
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/... -run TestAssembleSharedFiles`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/assemble.go internal/engine/assemble_test.go
git commit -m "Add shared-file fragment assembler"
```

---

### Task 7: Layout resolvers

**Files:**
- Create: `internal/engine/layout/resolver.go`
- Create: `internal/engine/layout/feature_first.go`
- Create: `internal/engine/layout/layer_first.go`
- Test: `internal/engine/layout/resolver_test.go`

**Interfaces:**
- Consumes: nothing new.
- Produces: `layout.PathResolver` interface with `Resolve(entity, layer, filename string) string`; `layout.FeatureFirstResolver{SrcRoot string}`; `layout.LayerFirstResolver{SrcRoot string}`; `layout.For(name, srcRoot string) (PathResolver, error)`.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/layout/resolver_test.go
package layout

import "testing"

func TestFeatureFirstResolver_Resolve(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	got := r.Resolve("team", "domain", "team_member.py")
	want := "src/team/domain/team_member.py"
	if got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestLayerFirstResolver_Resolve(t *testing.T) {
	r := LayerFirstResolver{SrcRoot: "src"}
	got := r.Resolve("team", "domain", "team_member.py")
	want := "src/domain/team/team_member.py"
	if got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestFor_KnownLayouts(t *testing.T) {
	if _, err := For("feature-first", "src"); err != nil {
		t.Errorf("For(feature-first) error: %v", err)
	}
	if _, err := For("layer-first", "src"); err != nil {
		t.Errorf("For(layer-first) error: %v", err)
	}
}

func TestFor_UnknownLayout_Errors(t *testing.T) {
	if _, err := For("bogus", "src"); err == nil {
		t.Errorf("expected error for unknown layout")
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

import "path"

type FeatureFirstResolver struct {
	SrcRoot string
}

func (r FeatureFirstResolver) Resolve(entity, layer, filename string) string {
	return path.Join(r.SrcRoot, entity, layer, filename)
}
```

```go
// internal/engine/layout/layer_first.go
package layout

import "path"

type LayerFirstResolver struct {
	SrcRoot string
}

func (r LayerFirstResolver) Resolve(entity, layer, filename string) string {
	return path.Join(r.SrcRoot, layer, entity, filename)
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/layout/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add internal/engine/layout/
git commit -m "Add feature-first and layer-first path resolvers"
```

---

### Task 8: Entity renderer (framework-agnostic + framework-specific inbound)

**Files:**
- Create: `internal/engine/entity.go`
- Create: `internal/engine/testdata/templates/entities/demo-entity/domain/thing.py.tmpl`
- Create: `internal/engine/testdata/templates/framework/demo/entity-inbound/demo-entity/infrastructure/adapters/inbound/http/route.py.tmpl`
- Test: `internal/engine/entity_test.go`

**Interfaces:**
- Consumes: `layout.PathResolver` (Task 7), `RenderedFile` (Task 5).
- Produces: `engine.RenderEntity(templatesFS fs.FS, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error)`; `engine.RenderFrameworkEntity(templatesFS fs.FS, framework, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error)`.

Template layout convention (fixes an open item from spec §12): entity
templates live at `templates/entities/<name>/<layer>/<relative path>.tmpl`
for framework-agnostic domain/application code, and at
`templates/framework/<fw>/entity-inbound/<name>/<layer>/<relative path>.tmpl`
for the framework-specific inbound adapter of that same entity. Both are
resolved through the same `layout.PathResolver`, so one entity's files
land together regardless of which layout style was chosen.

- [ ] **Step 1: Create the test fixture templates**

```bash
mkdir -p internal/engine/testdata/templates/entities/demo-entity/domain
mkdir -p "internal/engine/testdata/templates/framework/demo/entity-inbound/demo-entity/infrastructure/adapters/inbound/http"
```

```python
# internal/engine/testdata/templates/entities/demo-entity/domain/thing.py.tmpl
class Thing:
    """Demo entity for {{.ProjectName}}."""
```

```python
# internal/engine/testdata/templates/framework/demo/entity-inbound/demo-entity/infrastructure/adapters/inbound/http/route.py.tmpl
# {{.Framework}} route for demo-entity
```

- [ ] **Step 2: Write the failing test**

```go
// internal/engine/entity_test.go
package engine

import (
	"os"
	"testing"

	"projectgen/internal/engine/layout"
)

func TestRenderEntity_FeatureFirst(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	bc := BuildContext{ProjectName: "acme"}

	files, err := RenderEntity(fsys, "demo-entity", bc, resolver)
	if err != nil {
		t.Fatalf("RenderEntity error: %v", err)
	}
	if len(files) != 1 {
		t.Fatalf("got %d files, want 1: %+v", len(files), files)
	}
	want := "src/demo-entity/domain/thing.py"
	if files[0].RelPath != want {
		t.Errorf("RelPath = %q, want %q", files[0].RelPath, want)
	}
}

func TestRenderEntity_LayerFirst(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.LayerFirstResolver{SrcRoot: "src"}
	files, err := RenderEntity(fsys, "demo-entity", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderEntity error: %v", err)
	}
	want := "src/domain/demo-entity/thing.py"
	if files[0].RelPath != want {
		t.Errorf("RelPath = %q, want %q", files[0].RelPath, want)
	}
}

func TestRenderFrameworkEntity_ResolvesNestedInboundPath(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, err := RenderFrameworkEntity(fsys, "demo", "demo-entity", BuildContext{Framework: "demo"}, resolver)
	if err != nil {
		t.Fatalf("RenderFrameworkEntity error: %v", err)
	}
	if len(files) != 1 {
		t.Fatalf("got %d files, want 1: %+v", len(files), files)
	}
	want := "src/demo-entity/infrastructure/adapters/inbound/http/route.py"
	if files[0].RelPath != want {
		t.Errorf("RelPath = %q, want %q", files[0].RelPath, want)
	}
}
```

- [ ] **Step 3: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestRenderEntity`
Expected: FAIL — `RenderEntity`/`RenderFrameworkEntity` undefined.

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

func renderEntityTree(templatesFS fs.FS, root, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error) {
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return nil, fmt.Errorf("entity template root %s not found: %w", root, err)
	}
	var out []RenderedFile
	err := fs.WalkDir(templatesFS, root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() {
			return nil
		}
		rel := strings.TrimPrefix(strings.TrimPrefix(p, root), "/")
		parts := strings.SplitN(rel, "/", 2)
		if len(parts) != 2 {
			return fmt.Errorf("entity template %s must be nested under a layer directory", p)
		}
		layer, filename := parts[0], strings.TrimSuffix(parts[1], ".tmpl")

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

		out = append(out, RenderedFile{
			RelPath: resolver.Resolve(entityName, layer, filename),
			Content: buf.Bytes(),
		})
		return nil
	})
	if err != nil {
		return nil, err
	}
	return out, nil
}

func RenderEntity(templatesFS fs.FS, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error) {
	root := path.Join("templates", "entities", entityName)
	return renderEntityTree(templatesFS, root, entityName, bc, resolver)
}

func RenderFrameworkEntity(templatesFS fs.FS, framework, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error) {
	root := path.Join("templates", "framework", framework, "entity-inbound", entityName)
	return renderEntityTree(templatesFS, root, entityName, bc, resolver)
}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add internal/engine/entity.go internal/engine/entity_test.go internal/engine/testdata/
git commit -m "Add layout-aware entity and framework-entity renderers"
```

---

### Task 9: Generation pipeline orchestrator

**Files:**
- Create: `internal/engine/pipeline.go`
- Test: `internal/engine/pipeline_test.go`

**Interfaces:**
- Consumes: `RenderAxis` (Task 5), `AssembleSharedFiles` (Task 6), `layout.For` (Task 7), `RenderEntity`/`RenderFrameworkEntity` (Task 8), `manifest.Manifest` (Task 2).
- Produces: `engine.BaseTemplateFiles map[string]string` (package var, populated by later template tasks); `engine.Generate(templatesFS fs.FS, bc BuildContext, targetDir string) error`.

- [ ] **Step 1: Add pipeline test fixtures**

Reuse the `internal/engine/testdata/templates` tree from Tasks 5 and 8
(axis `framework/demo`, entity `demo-entity`). Add one more fixture so the
test exercises the base-file assembler too:

```bash
mkdir -p internal/engine/testdata/templates/base/default
```

```toml
# internal/engine/testdata/templates/base/default/fragment.deps.toml.tmpl
base-dep = "1.0.0"
```

- [ ] **Step 2: Write the failing test**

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

func TestGenerate_WritesFilesManifestAndAssembledFile(t *testing.T) {
	fsys := os.DirFS("testdata")
	target := filepath.Join(t.TempDir(), "out")

	bc := BuildContext{
		ProjectName:    "acme",
		Framework:      "demo",
		DB:             "none",
		AuthAdapter:    "none",
		SecretsAdapter: "none",
		Layout:         "feature-first",
		Tenancy:        false,
		Temporal:       false,
		Entities:       []string{"demo-entity"},
	}

	savedBase := BaseTemplateFiles
	BaseTemplateFiles = map[string]string{
		"pyproject.toml": "[project]\ndependencies = [\n{{INSERT:deps}}\n]\n",
	}
	defer func() { BaseTemplateFiles = savedBase }()

	if err := Generate(fsys, bc, target); err != nil {
		t.Fatalf("Generate error: %v", err)
	}

	mainPy, err := os.ReadFile(filepath.Join(target, "main.py"))
	if err != nil {
		t.Fatalf("expected main.py to be written: %v", err)
	}
	if !strings.Contains(string(mainPy), "hello from demo") {
		t.Errorf("main.py content = %q", mainPy)
	}

	entityFile := filepath.Join(target, "src", "demo-entity", "domain", "thing.py")
	if _, err := os.Stat(entityFile); err != nil {
		t.Errorf("expected entity file at %s: %v", entityFile, err)
	}

	pyproject, err := os.ReadFile(filepath.Join(target, "pyproject.toml"))
	if err != nil {
		t.Fatalf("expected pyproject.toml: %v", err)
	}
	if !strings.Contains(string(pyproject), "base-dep") {
		t.Errorf("expected base fragment merged into pyproject.toml, got:\n%s", pyproject)
	}

	m, err := manifest.Load(filepath.Join(target, ".generator", "manifest.yaml"))
	if err != nil {
		t.Fatalf("expected manifest written: %v", err)
	}
	if m.Framework != "demo" {
		t.Errorf("manifest.Framework = %q, want %q", m.Framework, "demo")
	}
}

func TestGenerate_TargetAlreadyExists_Errors(t *testing.T) {
	fsys := os.DirFS("testdata")
	target := t.TempDir()
	bc := BuildContext{Framework: "demo", Layout: "feature-first"}
	if err := Generate(fsys, bc, target); err == nil {
		t.Fatalf("expected error when target directory already exists")
	}
}
```

- [ ] **Step 3: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestGenerate`
Expected: FAIL — `Generate`/`BaseTemplateFiles` undefined.

- [ ] **Step 4: Write minimal implementation**

```go
// internal/engine/pipeline.go
package engine

import (
	"bytes"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"

	"projectgen/internal/engine/layout"
	"projectgen/internal/manifest"
)

// BaseTemplateFiles holds the shared-file templates (pyproject.toml,
// docker-compose.yml, .env.example, README.md, ...) with {{INSERT:name}}
// markers. Populated by the base/framework/db/... template tasks; a
// package var so tests can substitute a minimal fixture set.
var BaseTemplateFiles = map[string]string{}

func Generate(templatesFS fs.FS, bc BuildContext, targetDir string) error {
	if _, err := os.Stat(targetDir); err == nil {
		return fmt.Errorf("target directory %s already exists", targetDir)
	}

	resolver, err := layout.For(bc.Layout, "src")
	if err != nil {
		return err
	}

	var allFiles []RenderedFile
	seen := map[string][]byte{}
	fragmentsByName := map[string][]RenderedFragment{}

	addFile := func(f RenderedFile) error {
		if prev, ok := seen[f.RelPath]; ok && !bytes.Equal(prev, f.Content) {
			return fmt.Errorf("file collision at %s between axes/entities", f.RelPath)
		}
		seen[f.RelPath] = f.Content
		allFiles = append(allFiles, f)
		return nil
	}

	for _, sel := range bc.ActiveAxes() {
		out, err := RenderAxis(templatesFS, sel.Axis, sel.Value, bc)
		if err != nil {
			return fmt.Errorf("render axis %s/%s: %w", sel.Axis, sel.Value, err)
		}
		for _, f := range out.Files {
			if err := addFile(f); err != nil {
				return err
			}
		}
		for _, frag := range out.Fragments {
			fragmentsByName[frag.Name] = append(fragmentsByName[frag.Name], frag)
		}
	}

	for _, entityName := range bc.Entities {
		entFiles, err := RenderEntity(templatesFS, entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("render entity %s: %w", entityName, err)
		}
		for _, f := range entFiles {
			if err := addFile(f); err != nil {
				return err
			}
		}

		fwEntFiles, err := RenderFrameworkEntity(templatesFS, bc.Framework, entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("render framework entity %s/%s: %w", bc.Framework, entityName, err)
		}
		for _, f := range fwEntFiles {
			if err := addFile(f); err != nil {
				return err
			}
		}
	}

	assembled, err := AssembleSharedFiles(fragmentsByName, BaseTemplateFiles)
	if err != nil {
		return fmt.Errorf("assembling shared files: %w", err)
	}
	for p, content := range assembled {
		if err := addFile(RenderedFile{RelPath: p, Content: content}); err != nil {
			return err
		}
	}

	tmpDir, err := os.MkdirTemp("", "projectgen-*")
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

	m := &manifest.Manifest{
		GeneratorVersion: "0.1.0",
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

	if err := os.MkdirAll(filepath.Dir(targetDir), 0o755); err != nil {
		return fmt.Errorf("creating parent of target dir: %w", err)
	}
	if err := os.Rename(tmpDir, targetDir); err != nil {
		return fmt.Errorf("moving generated project into place: %w", err)
	}
	return nil
}
```

- [ ] **Step 5: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add internal/engine/pipeline.go internal/engine/pipeline_test.go internal/engine/testdata/
git commit -m "Add atomic generation pipeline orchestrator"
```

---

## Phase 2: Input Modes

### Task 10: Config-file input mode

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
`
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatalf("setup: %v", err)
	}

	bc, err := LoadConfig(path)
	if err != nil {
		t.Fatalf("LoadConfig error: %v", err)
	}
	if bc.Framework != "fastapi" || bc.DB != "sqlalchemy-postgres" || !bc.Tenancy {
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
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatalf("setup: %v", err)
	}
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestLoadConfig`
Expected: FAIL — package/function undefined.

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
	ProjectName    string `yaml:"project_name"`
	Framework      string `yaml:"framework"`
	DB             string `yaml:"db"`
	Tenancy        bool   `yaml:"tenancy"`
	Layout         string `yaml:"layout"`
	AuthAdapter    string `yaml:"auth_adapter"`
	SecretsAdapter string `yaml:"secrets_adapter"`
	Temporal       bool   `yaml:"temporal"`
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
	if err := compat.Validate(cfg.Framework, cfg.DB); err != nil {
		return engine.BuildContext{}, err
	}
	return engine.BuildContext{
		ProjectName:    cfg.ProjectName,
		Framework:      cfg.Framework,
		DB:             cfg.DB,
		Tenancy:        cfg.Tenancy,
		Layout:         cfg.Layout,
		AuthAdapter:    cfg.AuthAdapter,
		SecretsAdapter: cfg.SecretsAdapter,
		Temporal:       cfg.Temporal,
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

### Task 11: CLI-flags input mode and `new` command wiring

**Files:**
- Create: `internal/wizard/flags.go`
- Modify: `cmd/generator/main.go`
- Test: `internal/wizard/flags_test.go`
- Test: `cmd/generator/main_test.go` (extend)

**Interfaces:**
- Consumes: `engine.BuildContext` (Task 4), `compat.Validate` (Task 3), `wizard.LoadConfig` (Task 10), `engine.Generate` (Task 9).
- Produces: `wizard.ParseFlags(args []string) (engine.BuildContext, string, error)` (returns BuildContext, target dir, error); wires `generator new` in `main.go`.

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/flags_test.go
package wizard

import "testing"

func TestParseFlags_BuildsContextFromFlags(t *testing.T) {
	bc, target, err := ParseFlags([]string{
		"new",
		"--target", "./out",
		"--project-name", "acme",
		"--framework", "fastapi",
		"--db", "sqlalchemy-postgres",
		"--tenancy=true",
		"--layout", "feature-first",
		"--auth", "authentik",
		"--secrets", "openbao",
		"--temporal=false",
	})
	if err != nil {
		t.Fatalf("ParseFlags error: %v", err)
	}
	if target != "./out" {
		t.Errorf("target = %q, want %q", target, "./out")
	}
	if bc.Framework != "fastapi" || bc.DB != "sqlalchemy-postgres" || !bc.Tenancy {
		t.Errorf("unexpected BuildContext: %+v", bc)
	}
}

func TestParseFlags_InvalidCombination_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"new",
		"--target", "./out",
		"--framework", "django",
		"--db", "sqlalchemy-postgres",
		"--layout", "feature-first",
		"--auth", "authentik",
		"--secrets", "none",
	})
	if err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}

func TestParseFlags_ConfigFileTakesPrecedenceOverIndividualFlags(t *testing.T) {
	// --config short-circuits to LoadConfig; individual flags are ignored.
	_, _, err := ParseFlags([]string{"new", "--config", "/does/not/exist.yaml"})
	if err == nil {
		t.Fatalf("expected error surfaced from LoadConfig for missing file")
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestParseFlags`
Expected: FAIL — `ParseFlags` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/flags.go
package wizard

import (
	"flag"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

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

	// args[0] is the subcommand name ("new"); flag parsing starts after it.
	if err := fs.Parse(args[1:]); err != nil {
		return engine.BuildContext{}, "", err
	}

	if *configPath != "" {
		bc, err := LoadConfig(*configPath)
		return bc, *target, err
	}

	if err := compat.Validate(*framework, *db); err != nil {
		return engine.BuildContext{}, "", err
	}

	bc := engine.BuildContext{
		ProjectName:    *projectName,
		Framework:      *framework,
		DB:             *db,
		Tenancy:        *tenancy,
		Layout:         *layout,
		AuthAdapter:    *auth,
		SecretsAdapter: *secrets,
		Temporal:       *temporal,
	}
	return bc, *target, nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 5: Wire the `new` command into main.go, with a failing test first**

```go
// cmd/generator/main_test.go (append)

func TestRun_New_MissingTarget_Fails(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run([]string{"generator", "new", "--framework", "fastapi", "--db", "sqlalchemy-postgres"}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit when --target is missing")
	}
}
```

Run: `go test ./cmd/generator/...`
Expected: FAIL (current `new` branch always prints "not implemented yet" and returns 1 for the *wrong* reason, but more importantly the next step changes behavior — verify this new case still fails before implementing the real dispatch logic, by temporarily asserting on stderr content):

```go
func TestRun_New_MissingTarget_Fails(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run([]string{"generator", "new", "--framework", "fastapi", "--db", "sqlalchemy-postgres"}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit when --target is missing")
	}
	if !bytes.Contains(errOut.Bytes(), []byte("target")) {
		t.Fatalf("expected error to mention missing target, got: %s", errOut.String())
	}
}
```

- [ ] **Step 6: Implement the `new` dispatch**

```go
// cmd/generator/main.go
package main

import (
	"embed"
	"fmt"
	"io"
	"os"

	"projectgen/internal/engine"
	"projectgen/internal/wizard"
)

//go:embed all:templates
var templatesFS embed.FS

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) < 2 {
		fmt.Fprintln(stderr, "usage: generator <new|add-entity> [flags]")
		return 1
	}
	switch args[1] {
	case "new":
		return runNew(args[1:], stdout, stderr)
	case "add-entity":
		fmt.Fprintln(stderr, "not implemented yet")
		return 1
	default:
		fmt.Fprintf(stderr, "unknown command %q\nusage: generator <new|add-entity> [flags]\n", args[1])
		return 1
	}
}

func runNew(args []string, stdout, stderr io.Writer) int {
	bc, target, err := wizard.ParseFlags(args)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if target == "" {
		fmt.Fprintln(stderr, "--target is required (or set it in the config file)")
		return 1
	}
	if err := engine.Generate(templatesFS, bc, target); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Generated project at %s\n", target)
	return 0
}

func main() {
	os.Exit(run(os.Args, os.Stdout, os.Stderr))
}
```

Note: `//go:embed all:templates` requires a `templates/` directory to
exist at build time; Task 12 creates it. Until then, add a placeholder
`templates/.gitkeep` so this compiles.

```bash
mkdir -p templates && touch templates/.gitkeep
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `go build ./... && go test ./...`
Expected: PASS

- [ ] **Step 8: Commit**

```bash
git add internal/wizard/flags.go internal/wizard/flags_test.go cmd/generator/main.go cmd/generator/main_test.go templates/.gitkeep
git commit -m "Wire CLI flags and the new command through the generation pipeline"
```

---

### Task 12: Interactive wizard

**Files:**
- Create: `internal/wizard/interactive.go`
- Test: `internal/wizard/interactive_test.go`

**Interfaces:**
- Consumes: `compat.Frameworks`, `compat.ValidDBsFor` (Task 3), `engine.BuildContext` (Task 4).
- Produces: `wizard.Prompter` interface (`AskString(prompt string, options []string) (string, error)`, `AskBool(prompt string) (bool, error)`) so tests can inject a scripted fake; `wizard.RunInteractive(p Prompter) (engine.BuildContext, error)`.

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/interactive_test.go
package wizard

import "testing"

type scriptedPrompter struct {
	strings []string
	bools   []bool
	si, bi  int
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
		bools:   []bool{true, false},           // tenancy=true, temporal=false
		strings: []string{"fastapi", "sqlalchemy-postgres", "authentik", "openbao", "feature-first"},
	}
	bc, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if !bc.Tenancy || bc.Framework != "fastapi" || bc.DB != "sqlalchemy-postgres" {
		t.Errorf("unexpected BuildContext: %+v", bc)
	}
	if bc.AuthAdapter != "authentik" || bc.SecretsAdapter != "openbao" {
		t.Errorf("unexpected adapters: %+v", bc)
	}
	if bc.Layout != "feature-first" {
		t.Errorf("layout = %q", bc.Layout)
	}
}

func TestRunInteractive_DBOptionsFilteredByFramework(t *testing.T) {
	p := &scriptedPrompter{
		bools:   []bool{false, false},
		strings: []string{"django", "django-orm-postgres", "self-hosted", "none", "layer-first"},
	}
	bc, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if bc.DB != "django-orm-postgres" {
		t.Errorf("DB = %q, want django-orm-postgres", bc.DB)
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
	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

type Prompter interface {
	AskString(prompt string, options []string) (string, error)
	AskBool(prompt string) (bool, error)
}

func RunInteractive(p Prompter) (engine.BuildContext, error) {
	tenancy, err := p.AskBool("Is this project multitenant?")
	if err != nil {
		return engine.BuildContext{}, err
	}

	frameworkOptions := make([]string, 0, len(compat.Frameworks))
	for name := range compat.Frameworks {
		frameworkOptions = append(frameworkOptions, name)
	}
	framework, err := p.AskString("Framework", frameworkOptions)
	if err != nil {
		return engine.BuildContext{}, err
	}

	validDBs, err := compat.ValidDBsFor(framework)
	if err != nil {
		return engine.BuildContext{}, err
	}
	db, err := p.AskString("Database/ORM", validDBs)
	if err != nil {
		return engine.BuildContext{}, err
	}

	auth, err := p.AskString("Auth adapter", []string{"self-hosted", "authentik"})
	if err != nil {
		return engine.BuildContext{}, err
	}
	secrets, err := p.AskString("Secrets adapter", []string{"none", "openbao"})
	if err != nil {
		return engine.BuildContext{}, err
	}
	temporal, err := p.AskBool("Enable Temporal?")
	if err != nil {
		return engine.BuildContext{}, err
	}
	layout, err := p.AskString("Layout style", []string{"feature-first", "layer-first"})
	if err != nil {
		return engine.BuildContext{}, err
	}

	return engine.BuildContext{
		Framework:      framework,
		DB:             db,
		Tenancy:        tenancy,
		Layout:         layout,
		AuthAdapter:    auth,
		SecretsAdapter: secrets,
		Temporal:       temporal,
	}, nil
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 5: Add the real `survey`-backed Prompter and wire it into `new` when no flags/config given**

```bash
go get github.com/AlecAivazis/survey/v2
```

```go
// internal/wizard/survey_prompter.go
package wizard

import "github.com/AlecAivazis/survey/v2"

type SurveyPrompter struct{}

func (SurveyPrompter) AskString(prompt string, options []string) (string, error) {
	var answer string
	q := &survey.Select{Message: prompt, Options: options}
	if err := survey.AskOne(q, &answer); err != nil {
		return "", err
	}
	return answer, nil
}

func (SurveyPrompter) AskBool(prompt string) (bool, error) {
	var answer bool
	q := &survey.Confirm{Message: prompt}
	if err := survey.AskOne(q, &answer); err != nil {
		return false, err
	}
	return answer, nil
}
```

Modify `cmd/generator/main.go`'s `runNew` so that when neither
`--config` nor `--framework` is supplied, it falls back to
`wizard.RunInteractive(wizard.SurveyPrompter{})` instead of erroring:

```go
func runNew(args []string, stdout, stderr io.Writer) int {
	bc, target, err := wizard.ParseFlags(args)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if bc.Framework == "" {
		bc, err = wizard.RunInteractive(wizard.SurveyPrompter{})
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
	}
	if target == "" {
		fmt.Fprintln(stderr, "--target is required (or set it in the config file)")
		return 1
	}
	if err := engine.Generate(templatesFS, bc, target); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Generated project at %s\n", target)
	return 0
}
```

- [ ] **Step 6: Run the full test suite**

Run: `go build ./... && go test ./...`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add internal/wizard/interactive.go internal/wizard/interactive_test.go internal/wizard/survey_prompter.go cmd/generator/main.go go.mod go.sum
git commit -m "Add interactive wizard and wire it as the no-flags default"
```

---

## Phase 3: Reference Profile Templates (FastAPI + SQLAlchemy/PostgreSQL)

> Tasks 13–20 port the **existing, already-working** `src/` code (explored
> at the start of this project) into axis templates rather than writing
> new Python from scratch. Each task's "Files: Modify" lines use `git mv`
> to preserve history, followed by parameterization edits.

### Task 13: `base` axis — universal files and their fragments

**Files:**
- Create: `templates/base/default/README.md.tmpl`
- Create: `templates/base/default/.gitignore.tmpl`
- Create: `templates/base/default/fragment.pyproject-header.toml.tmpl`
- Create: `templates/base/default/fragment.readme-header.md.tmpl`
- Modify: `internal/engine/pipeline.go` — populate real `BaseTemplateFiles` (replace the empty package var with actual base file templates for `pyproject.toml`, `docker-compose.yml`, `.env.example`, `README.md`, each containing the `{{INSERT:...}}` markers each later axis task targets).
- Test: `internal/engine/basefiles_test.go`

**Interfaces:**
- Consumes: `engine.AssembleSharedFiles` (Task 6).
- Produces: `engine.BaseTemplateFiles` populated with the four real shared-file templates, each documented with the marker names later tasks must use: `{{INSERT:deps}}` (pyproject dependencies), `{{INSERT:compose-services}}` (docker-compose services), `{{INSERT:env}}` (.env.example blocks), `{{INSERT:readme-sections}}` (README sections).

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/basefiles_test.go
package engine

import "testing"

func TestBaseTemplateFiles_ContainsExpectedMarkersAndFiles(t *testing.T) {
	want := map[string]string{
		"pyproject.toml":     "{{INSERT:deps}}",
		"docker-compose.yml": "{{INSERT:compose-services}}",
		".env.example":       "{{INSERT:env}}",
		"README.md":          "{{INSERT:readme-sections}}",
	}
	for file, marker := range want {
		tmpl, ok := BaseTemplateFiles[file]
		if !ok {
			t.Errorf("missing base template for %s", file)
			continue
		}
		if !contains(tmpl, marker) {
			t.Errorf("%s missing marker %s", file, marker)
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestBaseTemplateFiles`
Expected: FAIL — `BaseTemplateFiles` is empty.

- [ ] **Step 3: Populate `BaseTemplateFiles` in `pipeline.go`**

```go
// internal/engine/pipeline.go — replace the empty var declaration
var BaseTemplateFiles = map[string]string{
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

- [ ] **Step 5: Move over the current top-level docs into the `base` axis**

```bash
mkdir -p templates/base/default
git mv .gitignore templates/base/default/.gitignore.tmpl
```

Edit `templates/base/default/.gitignore.tmpl` only if it contains
nothing project-name-specific (verify with a quick read — no template
substitution needed if it's generic Python/IDE ignores).

- [ ] **Step 6: Commit**

```bash
git add templates/base internal/engine/pipeline.go internal/engine/basefiles_test.go
git commit -m "Populate shared base-file templates and marker contract"
```

---

### Task 14: `framework/fastapi` axis — port `src/shared/web`, `src/shared/di`, entrypoint

**Files:**
- Modify (move): `src/shared/web/*` → `templates/framework/fastapi/src/shared/web/*.tmpl`
- Modify (move): `src/shared/di/*` → `templates/framework/fastapi/src/shared/di/*.tmpl`
- Modify (move): `src/shared/logging/*` → `templates/framework/fastapi/src/shared/logging/*.tmpl`
- Modify (move): `src/__init__.py` → `templates/framework/fastapi/src/__init__.py.tmpl`
- Create: `templates/framework/fastapi/fragment.deps.toml.tmpl`
- Create: `templates/framework/fastapi/fragment.compose-services.yml.tmpl` (empty — FastAPI itself needs no extra compose service beyond what `db`/`auth`/`secrets` axes add)
- Test: golden test deferred to Task 20 (this task is a pure content move + parameterization; verified there).

**Interfaces:**
- Consumes: axis file convention from Task 5 (`templates/framework/fastapi/<path>.tmpl` → rendered to `<path>` with `.tmpl` stripped, files starting with `fragment.` treated as fragments).
- Produces: the FastAPI bootstrap file set at `src/shared/web/`, `src/shared/di/`, `src/shared/logging/` in every generated FastAPI project.

- [ ] **Step 1: Move the files, preserving git history**

```bash
mkdir -p templates/framework/fastapi/src/shared
git mv src/shared/web templates/framework/fastapi/src/shared/web
git mv src/shared/di templates/framework/fastapi/src/shared/di
git mv src/shared/logging templates/framework/fastapi/src/shared/logging
git mv src/__init__.py templates/framework/fastapi/src/__init__.py
```

- [ ] **Step 2: Add the `.tmpl` suffix to every moved file**

```bash
find templates/framework/fastapi/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 3: Parameterize `application.py` for optional tenancy/temporal/auth routing**

Read the moved `templates/framework/fastapi/src/shared/web/application.py.tmpl`
(originally `src/shared/web/application.py`, seen earlier — it calls
`provision_tenant_zero()` unconditionally in `_lifespan`). Wrap the
tenancy-specific bootstrap call so non-multitenant projects don't get it:

```python
# templates/framework/fastapi/src/shared/web/application.py.tmpl (excerpt — replace the existing lifespan body)
@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = await application_root_provider.get(AsyncEngine)
    await init_models(engine)
{{- if .Tenancy}}
    asyncio.create_task(provision_tenant_zero())
{{- end}}
    yield
```

(Keep the rest of the file — imports, `Application` class, middleware
wiring — as-is; only the `{{if .Tenancy}}` block around the tenant-zero
provisioning call changes. The `provision_tenant_zero` import itself
moves to being conditional too — guard it the same way in the imports
block, or leave the import unconditional if the symbol still exists
under `tenancy/off` as a no-op — resolved in Task 16.)

- [ ] **Step 4: Add the dependency and compose fragments**

```toml
# templates/framework/fastapi/fragment.deps.toml.tmpl
  "fastapi==0.115.5",
  "uvicorn[standard]==0.32.1",
  "pydantic-settings==2.6.1",
  "python-multipart==0.0.20",
  "dishka>=1.10.1",
```

```yaml
# templates/framework/fastapi/fragment.compose-services.yml.tmpl
```
(intentionally empty — FastAPI needs no compose service of its own; left
as a zero-byte file so the fragment mechanism has a documented "this axis
contributes nothing here" convention.)

- [ ] **Step 5: Verify the axis renders without error using a throwaway script**

```bash
cat > /tmp/render_check.go <<'EOF'
package main

import (
	"fmt"
	"os"

	"projectgen/internal/engine"
)

func main() {
	out, err := engine.RenderAxis(os.DirFS("templates"), "framework", "fastapi", engine.BuildContext{ProjectName: "acme", Tenancy: true})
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

Expected: prints a file/fragment count with no error.

- [ ] **Step 6: Commit**

```bash
git add templates/framework/fastapi
git commit -m "Move FastAPI bootstrap code into the framework/fastapi template axis"
```

---

### Task 15: `db/sqlalchemy-postgres` axis — port `src/shared/db`

**Files:**
- Modify (move): `src/shared/db/*` → `templates/db/sqlalchemy-postgres/src/shared/db/*.tmpl`
- Create: `templates/db/sqlalchemy-postgres/fragment.deps.toml.tmpl`
- Create: `templates/db/sqlalchemy-postgres/fragment.compose-services.yml.tmpl`
- Create: `templates/db/sqlalchemy-postgres/fragment.env.tmpl`

**Interfaces:**
- Consumes: same axis convention as Task 14.
- Produces: `src/shared/db/{base,db_settings,init_db,provider,exceptions}.py` in every project choosing this DB axis; `POSTGRES_*` env vars; a `postgres` docker-compose service.

- [ ] **Step 1: Move and suffix the files**

```bash
mkdir -p templates/db/sqlalchemy-postgres/src/shared
git mv src/shared/db templates/db/sqlalchemy-postgres/src/shared/db
find templates/db/sqlalchemy-postgres/src/shared/db -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 2: Add dependency, compose, and env fragments**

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

- [ ] **Step 3: Verify the axis renders**

Reuse the render-check pattern from Task 14 Step 5, substituting
`"db", "sqlalchemy-postgres"`.

- [ ] **Step 4: Commit**

```bash
git add templates/db/sqlalchemy-postgres
git commit -m "Move SQLAlchemy/PostgreSQL code into the db/sqlalchemy-postgres template axis"
```

---

### Task 16: `db/none` axis and `internal/compat` DB display metadata

**Files:**
- Create: `templates/db/none/src/shared/db/.gitkeep` (no DB code — deliberately near-empty axis)
- Modify: `internal/compat/compat.go` — no change needed (`"none"` is already listed as valid for fastapi/flask/litestar/robyn from Task 3); this task only adds the template directory so `RenderAxis` doesn't error when `db=none` is selected.
- Test: extend `internal/engine/pipeline_test.go`

**Interfaces:**
- Consumes: axis convention (Task 5).
- Produces: a valid, empty `templates/db/none/` tree so `db=none` generates successfully.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/pipeline_test.go (append)
func TestGenerate_DBNone_DoesNotError(t *testing.T) {
	fsys := os.DirFS("../../templates") // real templates, not testdata fixtures
	target := filepath.Join(t.TempDir(), "out")
	bc := BuildContext{
		ProjectName:    "acme",
		Framework:      "fastapi",
		DB:             "none",
		AuthAdapter:    "self-hosted",
		SecretsAdapter: "none",
		Layout:         "feature-first",
	}
	if err := Generate(fsys, bc, target); err != nil {
		t.Fatalf("Generate error: %v", err)
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestGenerate_DBNone`
Expected: FAIL — `templates/db/none` does not exist.

- [ ] **Step 3: Create the axis directory**

```bash
mkdir -p templates/db/none
touch templates/db/none/.gitkeep
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/... -run TestGenerate_DBNone`
Expected: PASS (this also exercises every other real axis directory
created so far — `auth/self-hosted`, `secrets/none`, `tenancy/off`,
`temporal/off` — so it will only fully pass once Tasks 17–19 exist;
if run before those, note the specific missing-axis error and proceed
to those tasks. Re-run this test at the end of Task 19 to confirm.)

- [ ] **Step 5: Commit**

```bash
git add templates/db/none internal/engine/pipeline_test.go
git commit -m "Add the db/none no-op axis"
```

---

### Task 17: `tenancy/on` and `tenancy/off` axes — port `src/tenancy`, `src/shared_kernel`

**Files:**
- Modify (move): `src/tenancy/*` → `templates/tenancy/on/src/tenancy/*.tmpl`
- Modify (move): `src/shared_kernel/*` → `templates/tenancy/on/src/shared_kernel/*.tmpl` (value objects/policies used for RBAC — genuinely tenancy-specific, per the explored codebase's `TenantContext`, `make_require_tenant_role`)
- Create: `templates/tenancy/on/fragment.deps.toml.tmpl`
- Create: `templates/tenancy/off/.gitkeep`
- Test: extend `internal/engine/pipeline_test.go`

**Interfaces:**
- Consumes: axis convention (Task 5).
- Produces: `src/tenancy/**` and `src/shared_kernel/**` present only when `tenancy=true`; nothing added when `tenancy=false`.

- [ ] **Step 1: Move and suffix**

```bash
mkdir -p templates/tenancy/on/src
git mv src/tenancy templates/tenancy/on/src/tenancy
git mv src/shared_kernel templates/tenancy/on/src/shared_kernel
find templates/tenancy/on/src -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
mkdir -p templates/tenancy/off
touch templates/tenancy/off/.gitkeep
```

- [ ] **Step 2: Parameterize `ProjectName` into the moved tenancy code**

Read `templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound/postgres/models.py.tmpl`
and any other file whose docstrings/log-namespace strings hardcode
"multitenant-core-template" or "platform" as a literal project name (not
`platform` the Tenant Zero *slug*, which is a business rule from
`docs/architecture.md` and must stay literal). Replace only genuine
project-name literals with `{{.ProjectName}}`; leave `platform` as
Tenant Zero's slug untouched — that's domain behavior, not project
identity.

- [ ] **Step 3: Add dependency fragment**

```toml
# templates/tenancy/on/fragment.deps.toml.tmpl
  "PyJWT[crypto]==2.10.1",
```

- [ ] **Step 4: Extend the pipeline test and run it**

```go
// internal/engine/pipeline_test.go (append)
func TestGenerate_TenancyOff_OmitsTenancyCode(t *testing.T) {
	fsys := os.DirFS("../../templates")
	target := filepath.Join(t.TempDir(), "out")
	bc := BuildContext{
		ProjectName:    "acme",
		Framework:      "fastapi",
		DB:             "none",
		AuthAdapter:    "self-hosted",
		SecretsAdapter: "none",
		Layout:         "feature-first",
		Tenancy:        false,
	}
	if err := Generate(fsys, bc, target); err != nil {
		t.Fatalf("Generate error: %v", err)
	}
	if _, err := os.Stat(filepath.Join(target, "src", "tenancy")); !os.IsNotExist(err) {
		t.Fatalf("expected src/tenancy to be absent when tenancy=false")
	}
}
```

Run: `go test ./internal/engine/...`
Expected: PASS once `auth/self-hosted` and `secrets/none` axes exist
(Task 18) — track as pending until then, same note as Task 16 Step 4.

- [ ] **Step 5: Commit**

```bash
git add templates/tenancy internal/engine/pipeline_test.go
git commit -m "Move tenancy kernel into the tenancy/on template axis; add tenancy/off no-op"
```

---

### Task 18: `auth/authentik`, `auth/self-hosted`, `secrets/openbao`, `secrets/none` axes

**Files:**
- Modify (move): `src/shared/authentik/*`, `src/shared/auth/*` → `templates/auth/authentik/src/shared/{authentik,auth}/*.tmpl`
- Modify (move): `src/secrets/*` → `templates/secrets/openbao/src/secrets/*.tmpl`
- Create: `templates/auth/self-hosted/src/shared/auth/*.tmpl` (new, minimal local-JWT adapter behind the same port)
- Create: `templates/secrets/none/.gitkeep`
- Create matching `fragment.deps.toml.tmpl`, `fragment.compose-services.yml.tmpl`, `fragment.env.tmpl` per axis value.

**Interfaces:**
- Consumes: axis convention (Task 5). The auth **port** this task must keep stable across both adapters is `authenticate_request` (a FastAPI dependency returning `TenantContext`, per `src/shared/auth/http/dependencies.py` seen in the existing codebase) — both `authentik` and `self-hosted` values must export a callable of that name and shape, since entity route templates (Task 19+) depend on it by import path `src.shared.auth.http.dependencies.authenticate_request`.
- Produces: `src/shared/auth/**` (+ `src/shared/authentik/**` for the Authentik adapter only) per chosen `auth_adapter`; `src/secrets/**` only when `secrets_adapter=openbao`.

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

- [ ] **Step 3: Write the new `auth/self-hosted` adapter, matching the `authenticate_request` port shape**

```python
# templates/auth/self-hosted/src/shared/auth/http/dependencies.py.tmpl
"""Self-hosted auth adapter: local JWT, no external identity provider.

Exports the same `authenticate_request` dependency shape as the
`authentik` adapter (Depends() -> TenantContext), so route templates
that import it work unmodified under either auth_adapter choice.
"""

from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status

from src.shared.auth.self_hosted_settings import get_self_hosted_auth_settings
from src.shared_kernel.value_object import TenantContext


def authenticate_request(
    authorization: Annotated[str, Header()],
) -> TenantContext:
    settings = get_self_hosted_auth_settings()
    if not authorization.startswith('Bearer '):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Missing bearer token')
    token = authorization.removeprefix('Bearer ')
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=['HS256'])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid token') from exc
    return TenantContext(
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

- [ ] **Step 4: Add fragments for all four new axis values**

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

```toml
# templates/auth/self-hosted/fragment.deps.toml.tmpl
  "PyJWT[crypto]==2.10.1",
```

```bash
# templates/auth/self-hosted/fragment.env.tmpl
# --- Self-hosted auth (src/shared/auth/self_hosted_settings.py, AUTH_ prefix) ---
AUTH_SECRET_KEY=change-me-long-random
```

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

- [ ] **Step 5: Run the pipeline tests deferred from Tasks 16–17**

Run: `go test ./internal/engine/...`
Expected: PASS — `TestGenerate_DBNone_DoesNotError` and
`TestGenerate_TenancyOff_OmitsTenancyCode` now have every axis directory
they need.

- [ ] **Step 6: Commit**

```bash
git add templates/auth templates/secrets
git commit -m "Add auth/self-hosted, secrets/none axes; move authentik/openbao adapters into their axes"
```

---

### Task 19: `temporal/on`/`temporal/off` axes, `team` demo entity, and the generic entity scaffold

**Files:**
- Modify (move): `src/team/domain/*`, `src/team/application/*` → `templates/entities/team/{domain,application}/*.tmpl`
- Modify (move): `src/team/infrastructure/adapters/inbound/http/*` → `templates/framework/fastapi/entity-inbound/team/infrastructure/adapters/inbound/http/*.tmpl`
- Modify (move): `src/team/infrastructure/adapters/outbound/*`, `src/team/infrastructure/provider.py` → `templates/framework/fastapi/entity-inbound/team/infrastructure/{adapters/outbound,provider.py}.tmpl` (outbound adapters call Authentik directly, which is framework-agnostic in principle, but since today's only implementation is FastAPI+Authentik-coupled via Dishka providers, it stays under the framework axis until Phase 5 proves the split further)
- Create: `templates/entities/_scaffold/domain/exceptions.py.tmpl`, `templates/entities/_scaffold/domain/policies.py.tmpl` (parameterized generic versions of what `generator/new_context.py`'s `scaffold_context` produces today)
- Create: `templates/framework/fastapi/entity-inbound/_scaffold/infrastructure/provider.py.tmpl` (parameterized generic version of `new_context.py`'s provider template)
- Modify (move): Temporal-related tenancy adapter files already under `templates/tenancy/on/src/tenancy/infrastructure/adapters/outbound/temporal/` — add the `{{if .Temporal}}` guard where `TemporalTenancyAdapter` vs `NullTemporalTenancyAdapter` is chosen in `templates/tenancy/on/src/tenancy/infrastructure/provider.py.tmpl`.
- Create: `templates/temporal/on/fragment.deps.toml.tmpl`, `templates/temporal/off/.gitkeep`

**Interfaces:**
- Consumes: entity-template convention from Task 8 (`templates/entities/<name>/<layer>/...`, `templates/framework/<fw>/entity-inbound/<name>/<layer>/...`).
- Produces: `team` as a selectable demo entity (`Entities: []string{"team"}` in `BuildContext`); `_scaffold` as the template `add-entity` (Phase 4) renders for a brand-new, user-named entity.

- [ ] **Step 1: Move `team`'s framework-agnostic layers**

```bash
mkdir -p templates/entities/team
git mv src/team/domain templates/entities/team/domain
git mv src/team/application templates/entities/team/application
find templates/entities/team -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 2: Move `team`'s FastAPI-specific inbound/outbound layers**

```bash
mkdir -p templates/framework/fastapi/entity-inbound/team/infrastructure
git mv src/team/infrastructure/adapters templates/framework/fastapi/entity-inbound/team/infrastructure/adapters
git mv src/team/infrastructure/provider.py templates/framework/fastapi/entity-inbound/team/infrastructure/provider.py
find templates/framework/fastapi/entity-inbound/team -type f -name '*.py' -exec bash -c 'git mv "$1" "$1.tmpl"' _ {} \;
```

- [ ] **Step 3: Write the generic domain scaffold (parameterized from `generator/new_context.py`'s `scaffold_context`)**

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

Not form/type validation (that lives at the HTTP boundary, in
web_models.py). These are "can this actor do this" and "does this
operation violate an invariant" checks. Methods return None on success
or raise from exceptions.py — the calling use case makes no decisions,
it only calls the right method.
"""
```

(`EntityClassName` is a new derived field on `BuildContext` —
add it now: `internal/engine/context.go`'s `BuildContext` gains
`EntityClassName func(string) string`? No — templates only see data, not
Go closures cleanly. Instead, compute it per-entity in `RenderEntity`
before executing each entity's templates, injecting a small
per-entity struct.)

- [ ] **Step 4: Extend the entity renderer to pass a per-entity template context**

```go
// internal/engine/entity.go — add near the top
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
```

Modify `renderEntityTree` to build `entityTemplateData{BuildContext: bc, EntityName: entityName, EntityClassName: toPascalCase(entityName)}` and pass that (instead of `bc`) to `tmpl.Execute`.

- [ ] **Step 5: Write a test for the new PascalCase derivation and the scaffold rendering**

```go
// internal/engine/entity_test.go (append)
func TestToPascalCase(t *testing.T) {
	cases := map[string]string{
		"team":          "Team",
		"billing_plan":  "BillingPlan",
		"audit-log":     "AuditLog",
	}
	for in, want := range cases {
		if got := toPascalCase(in); got != want {
			t.Errorf("toPascalCase(%q) = %q, want %q", in, got, want)
		}
	}
}
```

Run: `go test ./internal/engine/...` — expect FAIL first (function
doesn't exist until Step 4 lands), then implement Step 4, then re-run
for PASS.

- [ ] **Step 6: Add the Temporal on/off guard to the tenancy provider**

Read `templates/tenancy/on/src/tenancy/infrastructure/provider.py.tmpl`
(moved in Task 17) and locate where it binds the Temporal port
implementation. Wrap the binding:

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

and the corresponding `provide(...)` call further down in the same file,
selecting `TemporalTenancyAdapter` vs `NullTemporalTenancyAdapter`
per `{{if .Temporal}}`.

- [ ] **Step 7: Add the Temporal dependency fragment**

```toml
# templates/temporal/on/fragment.deps.toml.tmpl
  "temporalio==1.7.1",
```

```bash
mkdir -p templates/temporal/off
touch templates/temporal/off/.gitkeep
```

- [ ] **Step 8: Run the full engine test suite**

Run: `go test ./...`
Expected: PASS

- [ ] **Step 9: Commit**

```bash
git add templates/entities templates/framework/fastapi/entity-inbound templates/temporal internal/engine/entity.go internal/engine/entity_test.go templates/tenancy/on/src/tenancy/infrastructure/provider.py.tmpl
git commit -m "Add team demo entity, generic entity scaffold, and temporal on/off wiring"
```

---

### Task 20: Golden-file tests for the reference profile (both layouts, all adapter combinations)

**Files:**
- Create: `internal/engine/testdata/golden/fastapi-multitenant-feature-first/` (generated once, committed as fixture)
- Create: `internal/engine/testdata/golden/fastapi-nontenant-layer-first/`
- Create: `internal/engine/golden_test.go`
- Create: `scripts/update_golden.sh`

**Interfaces:**
- Consumes: `engine.Generate` (Task 9), real `templates/` tree (Tasks 13–19).
- Produces: a repeatable golden-diff test proving the reference profile is stable across both layouts and pairwise-covering the auth/secrets/temporal/tenancy axes (per spec §11 — not all 80 combos).

- [ ] **Step 1: Write the golden-file update script**

```bash
#!/usr/bin/env bash
# scripts/update_golden.sh
set -euo pipefail
cd "$(dirname "$0")/.."
go run ./cmd/generator new \
  --target internal/engine/testdata/golden/fastapi-multitenant-feature-first \
  --project-name acme --framework fastapi --db sqlalchemy-postgres \
  --tenancy=true --layout feature-first --auth authentik --secrets openbao --temporal=false
go run ./cmd/generator new \
  --target internal/engine/testdata/golden/fastapi-nontenant-layer-first \
  --project-name acme --framework fastapi --db sqlalchemy-postgres \
  --tenancy=false --layout layer-first --auth self-hosted --secrets none --temporal=false
```

```bash
chmod +x scripts/update_golden.sh
```

- [ ] **Step 2: Write the failing test**

```go
// internal/engine/golden_test.go
package engine

import (
	"os"
	"path/filepath"
	"testing"
)

func TestGolden_ReferenceProfile_MatchesFixtures(t *testing.T) {
	cases := []struct {
		name string
		bc   BuildContext
	}{
		{
			name: "fastapi-multitenant-feature-first",
			bc: BuildContext{
				ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
				Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik",
				SecretsAdapter: "openbao", Temporal: false, Entities: []string{"team"},
			},
		},
		{
			name: "fastapi-nontenant-layer-first",
			bc: BuildContext{
				ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
				Tenancy: false, Layout: "layer-first", AuthAdapter: "self-hosted",
				SecretsAdapter: "none", Temporal: false, Entities: []string{"team"},
			},
		},
	}

	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			out := filepath.Join(t.TempDir(), "out")
			if err := Generate(os.DirFS("../../templates"), c.bc, out); err != nil {
				t.Fatalf("Generate error: %v", err)
			}
			goldenDir := filepath.Join("testdata", "golden", c.name)
			assertDirsEqual(t, goldenDir, out)
		})
	}
}

func assertDirsEqual(t *testing.T, golden, actual string) {
	t.Helper()
	err := filepath.WalkDir(golden, func(p string, d os.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		rel, _ := filepath.Rel(golden, p)
		want, err := os.ReadFile(p)
		if err != nil {
			return err
		}
		got, err := os.ReadFile(filepath.Join(actual, rel))
		if err != nil {
			t.Errorf("%s: %v", rel, err)
			return nil
		}
		if string(want) != string(got) {
			t.Errorf("%s: content mismatch", rel)
		}
		return nil
	})
	if err != nil {
		t.Fatalf("walking golden dir: %v", err)
	}
}
```

- [ ] **Step 3: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestGolden`
Expected: FAIL — `testdata/golden/*` fixtures don't exist yet.

- [ ] **Step 4: Generate the fixtures and commit them as the golden baseline**

```bash
./scripts/update_golden.sh
git add internal/engine/testdata/golden
```

- [ ] **Step 5: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Add the Python lint/import smoke check on top of the golden fixtures**

```bash
# ad-hoc verification, not part of `go test` — run manually here and wire into CI in Task 32
cd internal/engine/testdata/golden/fastapi-multitenant-feature-first
python -m venv /tmp/smoke-venv && /tmp/smoke-venv/bin/pip install -e . ruff >/dev/null
/tmp/smoke-venv/bin/ruff check .
rm -rf /tmp/smoke-venv
```

Expected: `ruff check` passes with zero errors on the generated fixture.
If it doesn't, fix the offending moved/parameterized template file from
Tasks 13–19 (not the test) and regenerate with `update_golden.sh`.

- [ ] **Step 7: Commit**

```bash
git add internal/engine/golden_test.go scripts/update_golden.sh
git commit -m "Add golden-file tests for the FastAPI reference profile"
```

---

## Phase 4: Add-Entity Command

### Task 21: `add-entity` command

**Files:**
- Create: `internal/wizard/addentity.go`
- Modify: `cmd/generator/main.go`
- Test: `internal/wizard/addentity_test.go`

**Interfaces:**
- Consumes: `manifest.Load` (Task 2), `engine.RenderEntity`/`RenderFrameworkEntity` (Task 8), `layout.For` (Task 7).
- Produces: `wizard.AddEntity(templatesFS fs.FS, projectDir, entityName string) error`.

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
	err := AddEntity(os.DirFS("../../templates"), dir, "billing")
	if err == nil {
		t.Fatalf("expected error when .generator/manifest.yaml is missing")
	}
}

func TestAddEntity_AppendsToManifestAndWritesFiles(t *testing.T) {
	dir := t.TempDir()
	m := &manifest.Manifest{
		GeneratorVersion: "0.1.0",
		Framework:        "fastapi",
		DB:               "sqlalchemy-postgres",
		Layout:           "feature-first",
		Entities:         []string{"team"},
	}
	if err := m.Save(filepath.Join(dir, ".generator", "manifest.yaml")); err != nil {
		t.Fatalf("setup: %v", err)
	}

	if err := AddEntity(os.DirFS("../../templates"), dir, "billing"); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}

	if _, err := os.Stat(filepath.Join(dir, "src", "billing", "domain", "exceptions.py")); err != nil {
		t.Errorf("expected scaffolded domain file: %v", err)
	}

	updated, err := manifest.Load(filepath.Join(dir, ".generator", "manifest.yaml"))
	if err != nil {
		t.Fatalf("reloading manifest: %v", err)
	}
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/wizard/... -run TestAddEntity`
Expected: FAIL — `AddEntity` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/wizard/addentity.go
package wizard

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"

	"projectgen/internal/engine"
	"projectgen/internal/engine/layout"
	"projectgen/internal/manifest"
)

func AddEntity(templatesFS fs.FS, projectDir, entityName string) error {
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
		Framework:      m.Framework,
		DB:             m.DB,
		Tenancy:        m.Tenancy,
		Layout:         m.Layout,
		AuthAdapter:    m.AuthAdapter,
		SecretsAdapter: m.SecretsAdapter,
		Temporal:       m.Temporal,
	}

	domainFiles, err := engine.RenderEntityNamed(templatesFS, "_scaffold", entityName, bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering entity scaffold: %w", err)
	}
	inboundFiles, err := engine.RenderFrameworkEntityNamed(templatesFS, m.Framework, "_scaffold", entityName, bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering framework entity scaffold: %w", err)
	}

	for _, f := range append(domainFiles, inboundFiles...) {
		full := filepath.Join(projectDir, f.RelPath)
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			return err
		}
		if err := os.WriteFile(full, f.Content, 0o644); err != nil {
			return err
		}
	}

	m.Entities = append(m.Entities, entityName)
	return m.Save(manifestPath)
}
```

- [ ] **Step 4: Add the `RenderEntityNamed`/`RenderFrameworkEntityNamed` variants the scaffold needs**

The existing `RenderEntity`/`RenderFrameworkEntity` (Task 8) render a
template directory named after the entity itself (`templates/entities/team/`).
The `_scaffold` templates are generic and must be rendered under the
**new** entity's name, not `_scaffold`'s own name. Add thin wrappers in
`internal/engine/entity.go`:

```go
// internal/engine/entity.go (append)
func RenderEntityNamed(templatesFS fs.FS, templateDirName, targetEntityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error) {
	root := path.Join("templates", "entities", templateDirName)
	return renderEntityTree(templatesFS, root, targetEntityName, bc, resolver)
}

func RenderFrameworkEntityNamed(templatesFS fs.FS, framework, templateDirName, targetEntityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error) {
	root := path.Join("templates", "framework", framework, "entity-inbound", templateDirName)
	return renderEntityTree(templatesFS, root, targetEntityName, bc, resolver)
}
```

Refactor `RenderEntity`/`RenderFrameworkEntity` to call these with
`templateDirName == entityName` to avoid duplicating `renderEntityTree`
call sites:

```go
func RenderEntity(templatesFS fs.FS, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error) {
	return RenderEntityNamed(templatesFS, entityName, entityName, bc, resolver)
}

func RenderFrameworkEntity(templatesFS fs.FS, framework, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, error) {
	return RenderFrameworkEntityNamed(templatesFS, framework, entityName, entityName, bc, resolver)
}
```

- [ ] **Step 5: Run existing entity tests to confirm the refactor is behavior-preserving**

Run: `go test ./internal/engine/...`
Expected: PASS (Task 8's tests must still pass unmodified)

- [ ] **Step 6: Run the add-entity test**

Run: `go test ./internal/wizard/...`
Expected: PASS

- [ ] **Step 7: Wire `add-entity` into `main.go`**

```go
// cmd/generator/main.go — replace the add-entity case
case "add-entity":
	return runAddEntity(args[1:], stdout, stderr)
```

```go
func runAddEntity(args []string, stdout, stderr io.Writer) int {
	if len(args) < 1 {
		fmt.Fprintln(stderr, "usage: generator add-entity <name> [--dir .]")
		return 1
	}
	fs := flag.NewFlagSet("add-entity", flag.ContinueOnError)
	dir := fs.String("dir", ".", "project directory (must contain .generator/manifest.yaml)")
	if err := fs.Parse(args[1:]); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	entityName := args[0]
	if err := wizard.AddEntity(templatesFS, *dir, entityName); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Added entity %q. Next steps: register its Provider in DI and wire its router.\n", entityName)
	return 0
}
```

- [ ] **Step 8: Run full test suite**

Run: `go build ./... && go test ./...`
Expected: PASS

- [ ] **Step 9: Commit**

```bash
git add internal/wizard/addentity.go internal/wizard/addentity_test.go internal/engine/entity.go cmd/generator/main.go
git commit -m "Add the add-entity command backed by the _scaffold templates"
```

---

### Task 22: Golden test for `add-entity` against a generated project

**Files:**
- Create: `internal/wizard/testdata/golden-add-entity/` (fixture: a generated project's `src/billing/` tree after `add-entity billing`)
- Create: `internal/wizard/addentity_golden_test.go`

**Interfaces:**
- Consumes: `AddEntity` (Task 21), `engine.Generate` (Task 9).

- [ ] **Step 1: Write the failing test**

```go
// internal/wizard/addentity_golden_test.go
package wizard

import (
	"os"
	"path/filepath"
	"testing"

	"projectgen/internal/engine"
)

func TestAddEntity_OnFreshlyGeneratedProject_ProducesExpectedFiles(t *testing.T) {
	templatesFS := os.DirFS("../../templates")
	projectDir := filepath.Join(t.TempDir(), "acme")

	bc := engine.BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
		Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik",
		SecretsAdapter: "openbao", Temporal: false, Entities: []string{"team"},
	}
	if err := engine.Generate(templatesFS, bc, projectDir); err != nil {
		t.Fatalf("Generate error: %v", err)
	}

	if err := AddEntity(templatesFS, projectDir, "billing"); err != nil {
		t.Fatalf("AddEntity error: %v", err)
	}

	expected := []string{
		"src/billing/domain/exceptions.py",
		"src/billing/domain/policies.py",
	}
	for _, rel := range expected {
		if _, err := os.Stat(filepath.Join(projectDir, rel)); err != nil {
			t.Errorf("expected %s to exist: %v", rel, err)
		}
	}
}
```

- [ ] **Step 2: Run test to verify it fails or passes**

Run: `go test ./internal/wizard/...`
Expected: PASS if Task 21's `_scaffold` templates already cover
`domain/exceptions.py` and `domain/policies.py` (they do, per Task 19
Step 3) — this task mainly locks the end-to-end path (generate → add-entity)
with a regression test rather than introducing new behavior. If it
fails, the gap is in Task 19's `_scaffold` templates — fix there.

- [ ] **Step 3: Commit**

```bash
git add internal/wizard/addentity_golden_test.go
git commit -m "Add end-to-end regression test for generate-then-add-entity"
```

---

## Phase 5: Additional Dishka-Compatible Frameworks (Flask, Litestar)

### Task 23: `framework/flask` axis — minimal bootable app, DI, one demo entity route

**Files:**
- Create: `templates/framework/flask/src/shared/web/application.py.tmpl`
- Create: `templates/framework/flask/src/shared/web/main.py.tmpl`
- Create: `templates/framework/flask/src/shared/di/providers.py.tmpl` (Dishka Flask integration)
- Create: `templates/framework/flask/fragment.deps.toml.tmpl`
- Create: `templates/framework/flask/entity-inbound/team/infrastructure/adapters/inbound/http/route.py.tmpl`
- Create: `templates/framework/flask/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/route.py.tmpl`
- Test: golden test analogous to Task 20, scoped to this framework.

**Interfaces:**
- Consumes: same axis/entity-inbound conventions as `framework/fastapi`. Must expose the same `authenticate_request`-shaped dependency from whichever `auth` axis is chosen — Flask uses `flask.g`/decorators instead of FastAPI's `Depends`, so the **shape** (input: request headers; output: `TenantContext` or raises an HTTP error) stays the port contract, not the exact call signature.
- Produces: a bootable Flask app satisfying spec §3's baseline (bootable, DDD layering via imports from `src/<entity>/{domain,application}`, DI wiring, one demo entity).

- [ ] **Step 1: Write the Flask app factory**

```python
# templates/framework/flask/src/shared/web/application.py.tmpl
from dishka import make_container
from dishka.integrations.flask import setup_dishka
from flask import Flask

from src.shared.di.providers import get_providers_list


def create_app() -> Flask:
    app = Flask({{.ProjectName}}_name := "{{.ProjectName}}")
    container = make_container(*get_providers_list())
    setup_dishka(container=container, app=app)
    return app
```

```python
# templates/framework/flask/src/shared/web/main.py.tmpl
from src.shared.web.application import create_app

app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
```

```python
# templates/framework/flask/src/shared/di/providers.py.tmpl
def get_providers_list():
    # Entity Providers are appended here by add-entity's "next steps" note,
    # same limitation as the FastAPI profile.
    return []
```

```toml
# templates/framework/flask/fragment.deps.toml.tmpl
  "flask==3.1.0",
  "dishka>=1.10.1",
```

- [ ] **Step 2: Write the demo entity route using Flask blueprints**

```python
# templates/framework/flask/entity-inbound/team/infrastructure/adapters/inbound/http/route.py.tmpl
from dishka.integrations.flask import FromDishka, inject
from flask import Blueprint, jsonify

from src.team.application.list_team_members.use_case import ListTeamMembersUseCase

blueprint = Blueprint('team', __name__, url_prefix='/api/v1/<slug>/team')


@blueprint.route('/', methods=['GET'])
@inject
def list_team_members(slug: str, use_case: FromDishka[ListTeamMembersUseCase]):
    return jsonify([])
```

- [ ] **Step 3: Write the generic Flask entity-inbound scaffold**

```python
# templates/framework/flask/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/route.py.tmpl
from flask import Blueprint

blueprint = Blueprint('{{.EntityName}}', __name__, url_prefix='/api/v1/<slug>/{{.EntityName}}')

# TODO (left for the developer, same as generator/new_context.py today):
# add routes here and register `blueprint` from
# src/shared/web/routes/router.py-equivalent for this project.
```

- [ ] **Step 4: Verify the axis renders and produces a bootable app**

```bash
go run ./cmd/generator new --target /tmp/flask-check --project-name acme \
  --framework flask --db none --auth self-hosted --secrets none --layout feature-first
cd /tmp/flask-check && python -m venv .venv && .venv/bin/pip install -e . >/dev/null
.venv/bin/python -c "from src.shared.web.application import create_app; create_app()"
cd - && rm -rf /tmp/flask-check
```

Expected: no import errors.

- [ ] **Step 5: Add the golden fixture and test (mirrors Task 20's pattern)**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/flask-nontenant-feature-first \
  --project-name acme --framework flask --db sqlalchemy-postgres \
  --tenancy=false --layout feature-first --auth self-hosted --secrets none --temporal=false
```

```go
// internal/engine/golden_test.go — add to the `cases` slice
{
	name: "flask-nontenant-feature-first",
	bc: BuildContext{
		ProjectName: "acme", Framework: "flask", DB: "sqlalchemy-postgres",
		Tenancy: false, Layout: "feature-first", AuthAdapter: "self-hosted",
		SecretsAdapter: "none", Temporal: false, Entities: []string{"team"},
	},
},
```

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add templates/framework/flask internal/engine/testdata/golden/flask-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Flask framework profile"
```

---

### Task 24: `framework/litestar` axis — minimal bootable app, DI, one demo entity route

**Files:**
- Create: `templates/framework/litestar/src/shared/web/application.py.tmpl`
- Create: `templates/framework/litestar/src/shared/web/main.py.tmpl`
- Create: `templates/framework/litestar/fragment.deps.toml.tmpl`
- Create: `templates/framework/litestar/entity-inbound/team/infrastructure/adapters/inbound/http/route.py.tmpl`
- Create: `templates/framework/litestar/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/route.py.tmpl`

**Interfaces:** same contract as Task 23, for Litestar's native Dishka integration and `Controller`/route-handler style.

- [ ] **Step 1: Write the Litestar app factory**

```python
# templates/framework/litestar/src/shared/web/application.py.tmpl
from dishka import make_container
from dishka.integrations.litestar import setup_dishka
from litestar import Litestar

from src.shared.di.providers import get_providers_list


def create_app() -> Litestar:
    app = Litestar(route_handlers=[])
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

- [ ] **Step 2: Write the demo entity route**

```python
# templates/framework/litestar/entity-inbound/team/infrastructure/adapters/inbound/http/route.py.tmpl
from dishka.integrations.litestar import FromDishka, inject
from litestar import get

from src.team.application.list_team_members.use_case import ListTeamMembersUseCase


@get('/api/v1/{slug:str}/team', sync_to_thread=False)
@inject
async def list_team_members(slug: str, use_case: FromDishka[ListTeamMembersUseCase]) -> list:
    return []
```

- [ ] **Step 3: Write the generic scaffold**

```python
# templates/framework/litestar/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/route.py.tmpl
# TODO: add Litestar route handlers for {{.EntityName}} here and register
# them in the Litestar() route_handlers list, same limitation as
# generator/new_context.py today.
```

- [ ] **Step 4: Verify the axis boots, add golden fixture/test (same pattern as Task 23 Steps 4–5)**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/litestar-nontenant-feature-first \
  --project-name acme --framework litestar --db sqlalchemy-postgres \
  --tenancy=false --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `internal/engine/golden_test.go`'s `cases` slice
(same shape as Task 23 Step 5, `Framework: "litestar"`), then:

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add templates/framework/litestar internal/engine/testdata/golden/litestar-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Litestar framework profile"
```

---

## Phase 6: Django Profile (own ORM, manual DI)

### Task 25: `db/django-orm-postgres` and `framework/django` axes

**Files:**
- Create: `templates/framework/django/src/{{.ProjectName}}/settings.py.tmpl`, `manage.py.tmpl`, `wsgi.py.tmpl`
- Create: `templates/db/django-orm-postgres/fragment.deps.toml.tmpl`, `fragment.env.tmpl`
- Create: `templates/framework/django/entity-inbound/team/infrastructure/adapters/inbound/http/views.py.tmpl`
- Create: `templates/framework/django/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/views.py.tmpl`
- Modify: `internal/compat/compat.go` — no change needed (Django's DB list was already fixed in Task 3); this task only fills in the corresponding templates so those compat entries actually render.

**Interfaces:**
- Consumes: same axis conventions. Django's DI is manual per `compat.DIManual` (Task 3) — no Dishka; a plain factory function replaces the container.
- Produces: a bootable `manage.py runserver`-capable Django project with Django ORM models for the `team` demo entity's persistence, wired manually to the same `domain`/`application` layer used by every other framework.

- [ ] **Step 1: Write minimal Django settings**

```python
# templates/framework/django/src/{{.ProjectName}}/settings.py.tmpl
import os

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'change-me')
DEBUG = True
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
{{if .Entities}}{{range .Entities}}    '{{.}}',
{{end}}{{end}}]

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('POSTGRES_DB', '{{.ProjectName}}'),
        'USER': os.environ.get('POSTGRES_USER', '{{.ProjectName}}'),
        'PASSWORD': os.environ.get('POSTGRES_PASSWORD', 'dev'),
        'HOST': os.environ.get('POSTGRES_HOST', 'postgres'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
    }
}

ROOT_URLCONF = '{{.ProjectName}}.urls'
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

```toml
# templates/framework/django/fragment.deps.toml.tmpl
  "django==5.1.4",
```

```bash
# templates/db/django-orm-postgres/fragment.deps.toml.tmpl
  "psycopg[binary]==3.2.3",
```

```bash
# templates/db/django-orm-postgres/fragment.env.tmpl
# --- PostgreSQL (Django ORM, DJANGO_SETTINGS_MODULE reads POSTGRES_ vars) ---
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER={{.ProjectName}}
POSTGRES_PASSWORD=dev
POSTGRES_DB={{.ProjectName}}
```

- [ ] **Step 2: Write the demo entity Django view, manually wired to the domain/application layer**

```python
# templates/framework/django/entity-inbound/team/infrastructure/adapters/inbound/http/views.py.tmpl
import json

from django.http import JsonResponse
from django.views import View

from src.team.application.list_team_members.use_case import ListTeamMembersUseCase
from src.team.infrastructure.provider import build_list_team_members_use_case


class ListTeamMembersView(View):
    def get(self, request, slug: str):
        use_case: ListTeamMembersUseCase = build_list_team_members_use_case()
        return JsonResponse({'members': []})
```

- [ ] **Step 3: Write the generic scaffold and a `build_<use_case>` manual-DI convention note**

```python
# templates/framework/django/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/views.py.tmpl
# TODO: add Django views for {{.EntityName}} here, and a
# `build_<use_case>()` factory function in this entity's
# infrastructure/provider.py that manually constructs the use case with
# its dependencies — Django has no Dishka integration (see
# internal/compat.Frameworks["django"].DI == DIManual), so wiring here is
# explicit factory functions rather than a DI container.
```

- [ ] **Step 4: Verify the axis produces a project `manage.py check` accepts**

```bash
go run ./cmd/generator new --target /tmp/django-check --project-name acme \
  --framework django --db django-orm-postgres --auth self-hosted --secrets none --layout feature-first
cd /tmp/django-check && python -m venv .venv && .venv/bin/pip install -e . >/dev/null
DJANGO_SETTINGS_MODULE=acme.settings .venv/bin/python src/manage.py check
cd - && rm -rf /tmp/django-check
```

Expected: `System check identified no issues`.

- [ ] **Step 5: Add golden fixture/test**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/django-nontenant-feature-first \
  --project-name acme --framework django --db django-orm-postgres \
  --tenancy=false --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `golden_test.go` (`Framework: "django"`, `DB: "django-orm-postgres"`).

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add templates/framework/django templates/db/django-orm-postgres internal/engine/testdata/golden/django-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Django framework profile with Django ORM/PostgreSQL"
```

---

## Phase 7: Robyn Profile (manual DI)

### Task 26: `framework/robyn` axis

**Files:**
- Create: `templates/framework/robyn/src/shared/web/application.py.tmpl`, `main.py.tmpl`
- Create: `templates/framework/robyn/fragment.deps.toml.tmpl`
- Create: `templates/framework/robyn/entity-inbound/team/infrastructure/adapters/inbound/http/route.py.tmpl`
- Create: `templates/framework/robyn/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/route.py.tmpl`

**Interfaces:** same contract as Task 25 — `compat.Frameworks["robyn"].DI == DIManual`, manual factory-function wiring, no Dishka.

- [ ] **Step 1: Write the Robyn app**

```python
# templates/framework/robyn/src/shared/web/application.py.tmpl
from robyn import Robyn


def create_app() -> Robyn:
    return Robyn(__file__)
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

- [ ] **Step 2: Write the demo entity route with manual construction**

```python
# templates/framework/robyn/entity-inbound/team/infrastructure/adapters/inbound/http/route.py.tmpl
from src.shared.web.application import create_app
from src.team.infrastructure.provider import build_list_team_members_use_case

app = create_app()


@app.get('/api/v1/:slug/team')
async def list_team_members(request):
    use_case = build_list_team_members_use_case()
    return {'members': []}
```

- [ ] **Step 3: Write the generic scaffold**

```python
# templates/framework/robyn/entity-inbound/_scaffold/infrastructure/adapters/inbound/http/route.py.tmpl
# TODO: add a Robyn route for {{.EntityName}} here, manually constructing
# its use case (Robyn has no Dishka integration — see
# internal/compat.Frameworks["robyn"].DI == DIManual).
```

- [ ] **Step 4: Verify the axis boots**

```bash
go run ./cmd/generator new --target /tmp/robyn-check --project-name acme \
  --framework robyn --db none --auth self-hosted --secrets none --layout feature-first
cd /tmp/robyn-check && python -m venv .venv && .venv/bin/pip install -e . >/dev/null
.venv/bin/python -c "from src.shared.web.application import create_app; create_app()"
cd - && rm -rf /tmp/robyn-check
```

Expected: no import errors.

- [ ] **Step 5: Add golden fixture/test**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/robyn-nontenant-feature-first \
  --project-name acme --framework robyn --db sqlalchemy-postgres \
  --tenancy=false --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `golden_test.go` (`Framework: "robyn"`).

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add templates/framework/robyn internal/engine/testdata/golden/robyn-nontenant-feature-first internal/engine/golden_test.go
git commit -m "Add the Robyn framework profile"
```

---

## Phase 8: Additional DB Axes

### Task 27: `db/sqlalchemy-mysql` axis

**Files:**
- Create: `templates/db/sqlalchemy-mysql/src/shared/db/db_settings.py.tmpl` (copy of the sqlalchemy-postgres one from Task 15 with `aiomysql`/`asyncmy` driver settings instead of `asyncpg`)
- Create: `templates/db/sqlalchemy-mysql/fragment.deps.toml.tmpl`, `fragment.compose-services.yml.tmpl`, `fragment.compose-volumes.yml.tmpl`, `fragment.env.tmpl`

**Interfaces:** identical shape to `db/sqlalchemy-postgres` (Task 15) — same `src/shared/db/{base,init_db,provider,exceptions}.py` files (reused verbatim via a second `.tmpl` copy, since SQLAlchemy's engine/session code is driver-agnostic; only `db_settings.py`'s connection URL and the compose/env fragments differ).

- [ ] **Step 1: Copy the driver-agnostic files from `sqlalchemy-postgres`**

```bash
mkdir -p templates/db/sqlalchemy-mysql/src/shared/db
for f in base.py.tmpl init_db.py.tmpl provider.py.tmpl exceptions.py.tmpl; do
  cp "templates/db/sqlalchemy-postgres/src/shared/db/$f" "templates/db/sqlalchemy-mysql/src/shared/db/$f" 2>/dev/null || true
done
```

(If Task 15's directory layout nests these under subpackages, adjust the
`cp` source paths accordingly — verify with `find
templates/db/sqlalchemy-postgres/src/shared/db -type f` before copying.)

- [ ] **Step 2: Write the MySQL-specific settings file**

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

- [ ] **Step 3: Write fragments**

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
# --- MySQL (src/shared/db/db_settings.py, MYSQL_ prefix) ---
MYSQL_HOST=mysql
MYSQL_PORT=3306
MYSQL_USER={{.ProjectName}}
MYSQL_PASSWORD=dev
MYSQL_DB={{.ProjectName}}
```

- [ ] **Step 4: Verify and add golden fixture/test (same pattern as Task 15/20)**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-mysql-feature-first \
  --project-name acme --framework fastapi --db sqlalchemy-mysql \
  --tenancy=false --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `golden_test.go`.

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add templates/db/sqlalchemy-mysql internal/engine/testdata/golden/fastapi-mysql-feature-first internal/engine/golden_test.go
git commit -m "Add the db/sqlalchemy-mysql axis"
```

---

### Task 28: `db/mongodb` axis (Beanie/Motor)

**Files:**
- Create: `templates/db/mongodb/src/shared/db/db_settings.py.tmpl`, `provider.py.tmpl`, `init_db.py.tmpl`
- Create: `templates/db/mongodb/fragment.deps.toml.tmpl`, `fragment.compose-services.yml.tmpl`, `fragment.compose-volumes.yml.tmpl`, `fragment.env.tmpl`

**Interfaces:** intentionally different shape from the SQLAlchemy axes
(document DB, no `AsyncEngine`) — repository base classes under
`templates/entities/<name>/` that depend on a relational base repository
must not hard-import SQLAlchemy; verify no `entities/team` file imports
`sqlalchemy` directly at this task (Task 15/17/19 review) — if any do,
that is a pre-existing coupling bug to fix now, since the whole point of
the port/adapter split is that swapping `db` doesn't touch `domain`.

- [ ] **Step 1: Audit `templates/entities/team` for accidental SQLAlchemy coupling**

```bash
grep -rl sqlalchemy templates/entities/ || echo "clean: no direct SQLAlchemy imports in entity templates"
```

If this finds matches, fix them before proceeding: any repository
interface referenced from `domain/ports/` must be an abstract port, with
the SQLAlchemy implementation living under
`templates/db/sqlalchemy-postgres/` (or `-mysql`), not under
`templates/entities/`.

- [ ] **Step 2: Write the Mongo settings and provider**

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
    settings = get_db_settings()
    return AsyncIOMotorClient(settings.uri)
```

- [ ] **Step 3: Write fragments**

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
# --- MongoDB (src/shared/db/db_settings.py, MONGO_ prefix) ---
MONGO_URI=mongodb://mongo:27017
MONGO_DB={{.ProjectName}}
```

- [ ] **Step 4: Verify and add golden fixture/test**

```bash
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-mongodb-feature-first \
  --project-name acme --framework fastapi --db mongodb \
  --tenancy=false --layout feature-first --auth self-hosted --secrets none --temporal=false
```

Add the matching case to `golden_test.go`.

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add templates/db/mongodb internal/engine/testdata/golden/fastapi-mongodb-feature-first internal/engine/golden_test.go
git commit -m "Add the db/mongodb axis"
```

---

### Task 29: `db/django-orm-mysql`, `db/django-orm-sqlite` axes

**Files:**
- Create: `templates/db/django-orm-mysql/fragment.deps.toml.tmpl`, `fragment.env.tmpl` (Django settings reads `DATABASES['default']['ENGINE']` from env, no Python code changes needed beyond the settings template already written in Task 25 — only the fragments and one settings conditional change)
- Modify: `templates/framework/django/src/{{.ProjectName}}/settings.py.tmpl` — parameterize the `ENGINE`/`NAME` block by `{{.DB}}` instead of hardcoding `django.db.backends.postgresql`
- Create: `templates/db/django-orm-sqlite/fragment.deps.toml.tmpl` (empty — sqlite3 is stdlib), `fragment.env.tmpl` (empty)

**Interfaces:** consumes the `{{.DB}}` field already present on `BuildContext`.

- [ ] **Step 1: Parameterize the Django settings DB engine block**

```python
# templates/framework/django/src/{{.ProjectName}}/settings.py.tmpl — replace the DATABASES block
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
```

- [ ] **Step 2: Add the MySQL/SQLite fragment directories**

```bash
mkdir -p templates/db/django-orm-mysql templates/db/django-orm-sqlite
```

```toml
# templates/db/django-orm-mysql/fragment.deps.toml.tmpl
  "mysqlclient==2.2.6",
```

```bash
# templates/db/django-orm-mysql/fragment.env.tmpl
# --- MySQL (Django ORM) ---
MYSQL_HOST=mysql
MYSQL_PORT=3306
MYSQL_USER={{.ProjectName}}
MYSQL_PASSWORD=dev
MYSQL_DB={{.ProjectName}}
```

```bash
touch templates/db/django-orm-sqlite/fragment.deps.toml.tmpl templates/db/django-orm-sqlite/fragment.env.tmpl
```

- [ ] **Step 3: Verify both new combinations render and `manage.py check` passes**

```bash
for db in django-orm-mysql django-orm-sqlite; do
  go run ./cmd/generator new --target "/tmp/django-$db-check" --project-name acme \
    --framework django --db "$db" --auth self-hosted --secrets none --layout feature-first
  (cd "/tmp/django-$db-check" && python -m venv .venv && .venv/bin/pip install -e . >/dev/null \
    && DJANGO_SETTINGS_MODULE=acme.settings .venv/bin/python src/manage.py check)
  rm -rf "/tmp/django-$db-check"
done
```

Expected: `System check identified no issues` for both.

- [ ] **Step 4: Add golden fixtures/tests for both**

Mirror Task 25 Step 5 for `django-orm-mysql` and `django-orm-sqlite`.

Run: `go test ./internal/engine/...`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add templates/db/django-orm-mysql templates/db/django-orm-sqlite templates/framework/django/src internal/engine/testdata/golden internal/engine/golden_test.go
git commit -m "Add django-orm-mysql and django-orm-sqlite db axes"
```

---

## Phase 9: CI and Template Validation

### Task 30: Fragment/file collision validator as a build-time check

**Files:**
- Create: `internal/engine/validate.go`
- Create: `cmd/validate-templates/main.go`
- Test: `internal/engine/validate_test.go`

**Interfaces:**
- Consumes: `compat.Frameworks` (Task 3), `engine.Generate`/axis rendering internals (Tasks 5–9).
- Produces: `engine.ValidateAllCombinations(templatesFS fs.FS) []error` — runs `Generate` for every framework×db combination in the compat table (pairwise on the remaining axes: cycle auth/secrets/temporal/tenancy/layout across combinations rather than full cross product) into a discarded temp dir, collecting every file-collision or missing-template error instead of stopping at the first one.

- [ ] **Step 1: Write the failing test**

```go
// internal/engine/validate_test.go
package engine

import (
	"os"
	"testing"
)

func TestValidateAllCombinations_RealTemplates_NoErrors(t *testing.T) {
	errs := ValidateAllCombinations(os.DirFS("../../templates"))
	for _, err := range errs {
		t.Errorf("combination failed: %v", err)
	}
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `go test ./internal/engine/... -run TestValidateAllCombinations`
Expected: FAIL — `ValidateAllCombinations` undefined.

- [ ] **Step 3: Write minimal implementation**

```go
// internal/engine/validate.go
package engine

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"

	"projectgen/internal/compat"
)

func ValidateAllCombinations(templatesFS fs.FS) []error {
	var errs []error

	// One representative combination per framework, cycling the
	// independent axes (auth/secrets/temporal/tenancy/layout) so every
	// axis value is exercised at least once — pairwise, not full cross
	// product, per spec §11.
	auths := []string{"self-hosted", "authentik"}
	secretsOpts := []string{"none", "openbao"}
	layouts := []string{"feature-first", "layer-first"}

	i := 0
	for fw, info := range compat.Frameworks {
		for _, db := range info.ValidDBs {
			bc := BuildContext{
				ProjectName:    "validate",
				Framework:      fw,
				DB:             db,
				AuthAdapter:    auths[i%len(auths)],
				SecretsAdapter: secretsOpts[i%len(secretsOpts)],
				Layout:         layouts[i%len(layouts)],
				Tenancy:        i%2 == 0,
				Temporal:       i%3 == 0,
			}
			i++

			dir, err := os.MkdirTemp("", "projectgen-validate-*")
			if err != nil {
				errs = append(errs, err)
				continue
			}
			target := filepath.Join(dir, "out")
			if err := Generate(templatesFS, bc, target); err != nil {
				errs = append(errs, fmt.Errorf("%s+%s (auth=%s secrets=%s layout=%s tenancy=%v temporal=%v): %w",
					fw, db, bc.AuthAdapter, bc.SecretsAdapter, bc.Layout, bc.Tenancy, bc.Temporal, err))
			}
			os.RemoveAll(dir)
		}
	}
	return errs
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `go test ./internal/engine/...`
Expected: PASS once every axis directory from Tasks 13–29 exists; any
failure here pinpoints exactly which framework×db combination is
missing a template — fix the corresponding earlier task rather than
this validator.

- [ ] **Step 5: Wrap it as a standalone `go generate`-friendly command**

```go
// cmd/validate-templates/main.go
package main

import (
	"embed"
	"fmt"
	"os"

	"projectgen/internal/engine"
)

//go:embed all:../../templates
var templatesFS embed.FS

func main() {
	errs := engine.ValidateAllCombinations(templatesFS)
	if len(errs) == 0 {
		fmt.Println("all framework/db combinations rendered successfully")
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
git commit -m "Add build-time validator for every framework/db combination"
```

---

### Task 31: CI workflow

**Files:**
- Create: `.github/workflows/generator-ci.yml`

**Interfaces:** none (CI config only).

- [ ] **Step 1: Write the workflow**

```yaml
# .github/workflows/generator-ci.yml
name: generator-ci

on:
  push:
  pull_request:

jobs:
  go-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with:
          go-version: "1.22"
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
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install ruff
      - run: |
          cd internal/engine/testdata/golden/${{ matrix.fixture }}
          pip install -e . || true
          ruff check .
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/generator-ci.yml
git commit -m "Add CI: Go build/test/validate plus per-fixture Python lint smoke tests"
```

---

## Final Self-Review Notes (for the executing agent)

- Every task above lists exact file paths and, for non-trivial logic,
  runnable code — no task should be implemented by inventing content not
  shown here. If a step's code references a type/function not yet
  defined, check the **Interfaces: Consumes** line of that task; it names
  the exact earlier task that defines it.
- Tasks 13–20 move real, already-reviewed code out of `src/`; if the
  content at a `git mv` source path has drifted from what this plan
  quotes (this repo is under active development), diff before moving and
  adapt the quoted parameterization edits to the actual current content —
  the *target* structure and marker names are the contract to preserve,
  not byte-for-byte reproduction of a stale quote.
- Per the user's requested review process: after this plan is written,
  it is to be sent through the `oh-my-claudecode:critic` and
  `oh-my-claudecode:architect` agents iteratively until both converge,
  before execution begins.
