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
