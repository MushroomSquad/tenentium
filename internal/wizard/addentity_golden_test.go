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
