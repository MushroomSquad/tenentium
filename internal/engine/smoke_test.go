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
