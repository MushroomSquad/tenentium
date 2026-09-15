package engine

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"projectgen/internal/manifest"
	"projectgen/templates"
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

func TestGenerate_TeamEntityWithoutTenancy_ErrorsBeforeWritingAnyFile(t *testing.T) {
	target := filepath.Join(t.TempDir(), "out")
	bc := BuildContext{
		ProjectName: "acme", Framework: "fastapi", DB: "none", Tenancy: false,
		AuthAdapter: "self-hosted", SecretsAdapter: "none", Layout: "feature-first",
		Entities: []string{"team"},
	}
	if err := Generate(templates.FS, bc, target); err == nil {
		t.Fatalf("expected error: entity %q requires tenancy=true, rejected before any file is written", "team")
	}
	if _, err := os.Stat(target); err == nil {
		t.Errorf("target directory must not be created when ValidateEntities rejects the build context")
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

// TestFastAPIApplicationPy_ImportAndCallSiteGuardsMatchDBAndTenancy is a
// cheap render-time text assertion (not a full Python boot) that catches
// an import/call-site guard mismatch in application.py.tmpl immediately —
// far cheaper than waiting for a full smoke boot. It renders just the
// framework/fastapi axis (RenderAxis), not the full Generate pipeline,
// since the db/auth/secrets/tenancy axes this Generate would also need
// don't exist on disk yet in this revision.
func TestFastAPIApplicationPy_ImportAndCallSiteGuardsMatchDBAndTenancy(t *testing.T) {
	cases := []struct {
		name              string
		db                string
		tenancy           bool
		wantAsyncEngine   bool
		wantProvisionZero bool
	}{
		{name: "no db, no tenancy", db: "none", tenancy: false, wantAsyncEngine: false, wantProvisionZero: false},
		{name: "sqlalchemy-postgres, no tenancy", db: "sqlalchemy-postgres", tenancy: false, wantAsyncEngine: true, wantProvisionZero: false},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			out, err := RenderAxis(templates.FS, "framework", "fastapi", BuildContext{DB: tc.db, Tenancy: tc.tenancy})
			if err != nil {
				t.Fatalf("RenderAxis: %v", err)
			}
			var content string
			found := false
			for _, f := range out.Files {
				if f.RelPath == "src/shared/web/application.py" {
					content = string(f.Content)
					found = true
					break
				}
			}
			if !found {
				t.Fatalf("src/shared/web/application.py not found in rendered files: %+v", out.Files)
			}
			if strings.Contains(content, "AsyncEngine") != tc.wantAsyncEngine {
				t.Errorf("AsyncEngine presence = %v, want %v; content:\n%s", strings.Contains(content, "AsyncEngine"), tc.wantAsyncEngine, content)
			}
			if strings.Contains(content, "provision_tenant_zero") != tc.wantProvisionZero {
				t.Errorf("provision_tenant_zero presence = %v, want %v; content:\n%s", strings.Contains(content, "provision_tenant_zero"), tc.wantProvisionZero, content)
			}
		})
	}
}

// TestSQLAlchemyPostgresInitDb_TenantModelImportGuardedByTenancy is the
// render-time regression test for the bug where init_db.py's
// init_models(engine) imports TenantModel from src.tenancy... inside its
// own function body purely to register it with SQLAlchemy metadata. That
// import is invisible to any whole-module import walk (it only runs when
// init_models is actually called, never at import time), so the only
// cheap way to catch a --tenancy=false render still containing it is a
// direct substring assertion on the rendered file.
func TestSQLAlchemyPostgresInitDb_TenantModelImportGuardedByTenancy(t *testing.T) {
	cases := []struct {
		name        string
		tenancy     bool
		wantPresent bool
	}{
		{name: "tenancy=false", tenancy: false, wantPresent: false},
		{name: "tenancy=true", tenancy: true, wantPresent: true},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			out, err := RenderAxis(templates.FS, "db", "sqlalchemy-postgres", BuildContext{ProjectName: "acme", DB: "sqlalchemy-postgres", Tenancy: tc.tenancy})
			if err != nil {
				t.Fatalf("RenderAxis: %v", err)
			}
			var content string
			found := false
			for _, f := range out.Files {
				if f.RelPath == "src/shared/db/init_db.py" {
					content = string(f.Content)
					found = true
					break
				}
			}
			if !found {
				t.Fatalf("src/shared/db/init_db.py not found in rendered files: %+v", out.Files)
			}
			if strings.Contains(content, "TenantModel") != tc.wantPresent {
				t.Errorf("TenantModel presence = %v, want %v; content:\n%s", strings.Contains(content, "TenantModel"), tc.wantPresent, content)
			}
		})
	}
}

// TestTenancyOn_TemporalOff_RenderedTreeNeverMentionsTemporalio is the
// render-time regression test for spec §15.3 (Task 21 Step 3): the real
// TemporalTenancyAdapter's whole body (including its module-level
// `from temporalio.client import Client`) must be wrapped in
// `{{if .Temporal}}`, and tenancy/on's provider.py.tmpl must decide between
// the real and null adapter entirely at render time via `.Temporal` — never
// via a runtime read of `_temporal_settings.enabled`. tenancy/on's ordinary
// content and its protocol/fastapi-router subtree both render whenever
// `Tenancy: true`, independent of `.Temporal` (see TestActiveAxes in
// context_test.go), so a `Tenancy: true, Temporal: false` render is the one
// place a leftover unconditional `temporalio` import, or an unconditional
// `_temporal_settings = get_temporal_settings()` module-level statement,
// would surface. Checking only "temporalio" would miss a
// `_temporal_settings`/`get_temporal_settings`-shaped bug, since neither
// contains "temporalio" as a substring — so all three are checked.
func TestTenancyOn_TemporalOff_RenderedTreeNeverMentionsTemporalio(t *testing.T) {
	bc := BuildContext{ProjectName: "acme", Tenancy: true, Temporal: false}
	out, frags, err := CollectAxisContribution(templates.FS, "tenancy", "on", bc, []string{"fastapi-router", "fastapi-exceptions"})
	if err != nil {
		t.Fatalf("CollectAxisContribution: %v", err)
	}

	banned := []string{"temporalio", "temporal_settings", "get_temporal_settings"}

	checkContent := func(label string, content string) {
		for _, substr := range banned {
			if strings.Contains(content, substr) {
				t.Errorf("%s contains banned substring %q; content:\n%s", label, substr, content)
			}
		}
	}

	if len(out.Files) == 0 {
		t.Fatalf("expected tenancy/on to render files with Tenancy: true, got none")
	}
	for _, f := range out.Files {
		checkContent(f.RelPath, string(f.Content))
	}
	for _, f := range frags {
		checkContent("fragment "+f.Name, string(f.Content))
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
