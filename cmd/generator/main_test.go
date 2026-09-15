package main

import (
	"bytes"
	"os"
	"path/filepath"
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

// generateFastAPIProject runs `generator new` into a temp dir and returns the
// project directory, so the add-entity CLI tests exercise the real command
// path (flag parsing included) rather than wizard.AddEntity directly.
func generateFastAPIProject(t *testing.T) string {
	t.Helper()
	dir := filepath.Join(t.TempDir(), "acme")
	var out, errOut bytes.Buffer
	code := run([]string{
		"generator", "new", "--framework", "fastapi", "--db", "sqlalchemy-postgres",
		"--project-name", "acme", "--layout", "feature-first", "--auth", "self-hosted",
		"--secrets", "none", "--target", dir,
	}, &out, &errOut)
	if code != 0 {
		t.Fatalf("generator new failed (%d): %s", code, errOut.String())
	}
	return dir
}

func TestRun_AddEntity_FlagsAfterEntityName_Fails(t *testing.T) {
	// Go's flag package stops parsing at the first non-flag argument, so
	// --use-case here would previously have been silently ignored.
	dir := generateFastAPIProject(t)
	var out, errOut bytes.Buffer
	code := run([]string{"generator", "add-entity", "widget", "--use-case", "list_widgets", "--dir", dir}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit when flags trail the entity name, stdout: %s", out.String())
	}
	if !bytes.Contains(errOut.Bytes(), []byte("--use-case")) {
		t.Errorf("expected stderr to name the dropped argument, got: %s", errOut.String())
	}
	if !bytes.Contains(errOut.Bytes(), []byte("flags must precede the entity name")) {
		t.Errorf("expected stderr to explain the required argument order, got: %s", errOut.String())
	}
}

func TestRun_AddEntity_FlagsBeforeEntityName_Succeeds(t *testing.T) {
	dir := generateFastAPIProject(t)
	var out, errOut bytes.Buffer
	code := run([]string{"generator", "add-entity", "--use-case", "list_widgets", "--dir", dir, "widget"}, &out, &errOut)
	if code != 0 {
		t.Fatalf("expected success for correctly-ordered flags, got %d: %s", code, errOut.String())
	}
	routePath := filepath.Join(dir, "src", "widget", "infrastructure", "list_widgets", "route.py")
	if _, err := os.Stat(routePath); err != nil {
		t.Fatalf("expected the use-case route to be scaffolded at %s: %v", routePath, err)
	}
	router, err := os.ReadFile(filepath.Join(dir, "src", "shared", "web", "routes", "router.py"))
	if err != nil {
		t.Fatalf("router.py: %v", err)
	}
	if !bytes.Contains(router, []byte("widget_list_widgets_router")) {
		t.Errorf("expected router.py to register widget_list_widgets_router, got:\n%s", router)
	}
}
