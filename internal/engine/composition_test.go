package engine

import (
	"os"
	"path/filepath"
	"testing"

	"projectgen/templates"
)

func TestRegisterFastAPIComposition_AllPathsExist(t *testing.T) {
	if err := RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
}

func TestCollectAxisContribution_GathersContribFragmentsForDeclaredProtocols(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "db", "demo-db", "marker.py.tmpl"), "# db file")
	mustWriteFile(t, filepath.Join(dir, "db", "demo-db", "contrib", "dishka", "fragment.di-import.py.tmpl"), "from src.shared.db.provider import DbProvider")
	mustWriteFile(t, filepath.Join(dir, "db", "demo-db", "contrib", "other-protocol", "fragment.di-import.py.tmpl"), "should not be collected")

	out, frags, err := CollectAxisContribution(os.DirFS(dir), "db", "demo-db", BuildContext{}, []string{"dishka"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	if len(out.Files) != 1 {
		t.Fatalf("Files = %+v", out.Files)
	}
	if len(frags) != 1 || string(frags[0].Content) != "from src.shared.db.provider import DbProvider" {
		t.Fatalf("Fragments = %+v", frags)
	}
}

func TestCollectAxisContribution_GathersProtocolSpecificFiles(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "tenancy", "on", "marker.py.tmpl"), "# ordinary")
	mustWriteFile(t, filepath.Join(dir, "tenancy", "on", "protocol", "fastapi-router", "src", "tenancy", "router.py.tmpl"), "# fastapi-only router")

	out, _, err := CollectAxisContribution(os.DirFS(dir), "tenancy", "on", BuildContext{}, []string{"fastapi-router"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	found := false
	for _, f := range out.Files {
		if f.RelPath == "src/tenancy/router.py" {
			found = true
		}
	}
	if !found {
		t.Fatalf("expected protocol-specific file at src/tenancy/router.py, got %+v", out.Files)
	}
}

func TestCollectAxisContribution_ProtocolTreeFragmentsAreCollected(t *testing.T) {
	// A protocol/<protocol>/ tree may itself contain fragment.*.tmpl files
	// (e.g. tenancy's own Provider di-import/di-provide, which live beside
	// its FastAPI router rather than under contrib/dishka/) — these must
	// reach compositionFragments the same way contrib/'s do, not be
	// silently dropped.
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "tenancy", "on", "protocol", "fastapi-router", "fragment.di-provide.py.tmpl"), "        TenancyProvider(),")

	_, frags, err := CollectAxisContribution(os.DirFS(dir), "tenancy", "on", BuildContext{}, []string{"fastapi-router"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	if len(frags) != 1 || frags[0].Name != "di-provide" {
		t.Fatalf("Fragments = %+v", frags)
	}
}

func TestCollectAxisContribution_NoMatchingProtocolDirs_NoErrorNoFragments(t *testing.T) {
	dir := t.TempDir()
	mustWriteFile(t, filepath.Join(dir, "secrets", "none", ".gitkeep"), "")

	_, frags, err := CollectAxisContribution(os.DirFS(dir), "secrets", "none", BuildContext{}, []string{"dishka"})
	if err != nil {
		t.Fatalf("CollectAxisContribution error: %v", err)
	}
	if len(frags) != 0 {
		t.Fatalf("expected no fragments, got %+v", frags)
	}
}

func mustWriteFile(t *testing.T, path, content string) {
	t.Helper()
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
}
