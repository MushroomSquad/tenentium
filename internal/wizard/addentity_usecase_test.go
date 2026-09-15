// internal/wizard/addentity_usecase_test.go
package wizard

import (
	"os"
	"path/filepath"
	"testing"

	"projectgen/internal/engine"
	"projectgen/internal/manifest"
	"projectgen/templates"
)

// TestAddEntity_UseCaseRoute_SurvivesLaterUnrelatedAddEntity pins the
// behaviour that made the route registration worth tracking in the manifest:
// regenerateCompositionRoots rebuilds router.py from scratch on every call,
// so a use case added earlier must be replayed, not forgotten, when an
// unrelated entity is added afterwards.
func TestAddEntity_UseCaseRoute_SurvivesLaterUnrelatedAddEntity(t *testing.T) {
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

	if err := AddEntity(templates.FS, projectDir, "billing", AddEntityOptions{UseCase: "create_invoice"}); err != nil {
		t.Fatalf("AddEntity (billing, use-case) error: %v", err)
	}
	routerPath := filepath.Join(projectDir, "src", "shared", "web", "routes", "router.py")
	router, err := os.ReadFile(routerPath)
	if err != nil {
		t.Fatalf("router.py: %v", err)
	}
	for _, want := range []string{
		"import router as billing_create_invoice_router",
		"v1_router.include_router(billing_create_invoice_router)",
	} {
		if !contains(string(router), want) {
			t.Fatalf("expected router.py to contain %q after first AddEntity, got:\n%s", want, router)
		}
	}

	// The manifest must carry the use case forward; that is what lets the
	// next regeneration replay it.
	m, err := manifest.Load(filepath.Join(projectDir, ".generator", "manifest.yaml"))
	if err != nil {
		t.Fatalf("manifest.Load: %v", err)
	}
	if len(m.UseCases["billing"]) != 1 || m.UseCases["billing"][0] != "create_invoice" {
		t.Fatalf("manifest UseCases = %v, want map[billing:[create_invoice]]", m.UseCases)
	}

	if err := AddEntity(templates.FS, projectDir, "widget", AddEntityOptions{}); err != nil {
		t.Fatalf("AddEntity (widget) error: %v", err)
	}
	router, err = os.ReadFile(routerPath)
	if err != nil {
		t.Fatalf("router.py after 2nd AddEntity: %v", err)
	}
	for _, want := range []string{
		"import router as billing_create_invoice_router",
		"v1_router.include_router(billing_create_invoice_router)",
	} {
		if !contains(string(router), want) {
			t.Fatalf("billing_create_invoice_router registration (%q) was LOST after an unrelated AddEntity call, got:\n%s", want, router)
		}
	}
}

// TestAddEntity_UnknownManifestFramework_Errors covers fix 5: a manifest
// naming a framework this generator doesn't know used to silently strip
// every axis provider out of the composition root while reporting success.
func TestAddEntity_UnknownManifestFramework_Errors(t *testing.T) {
	dir := t.TempDir()
	m := &manifest.Manifest{
		ProjectName: "acme", Framework: "nonexistent-framework",
		DB: "sqlalchemy-postgres", Layout: "feature-first",
	}
	if err := m.Save(filepath.Join(dir, ".generator", "manifest.yaml")); err != nil {
		t.Fatalf("manifest.Save: %v", err)
	}
	err := AddEntity(templates.FS, dir, "billing", AddEntityOptions{})
	if err == nil {
		t.Fatalf("expected an error for an unknown manifest framework, got nil")
	}
	if !contains(err.Error(), "nonexistent-framework") {
		t.Errorf("expected the error to name the bogus framework, got: %v", err)
	}
}
