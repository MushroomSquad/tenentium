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
