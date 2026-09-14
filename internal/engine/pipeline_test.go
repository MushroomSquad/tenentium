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
