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
		GeneratorVersion: "0.1.0", ProjectName: "acme", Framework: "fastapi",
		DB: "sqlalchemy-postgres", Tenancy: true, Layout: "feature-first",
		AuthAdapter: "authentik", SecretsAdapter: "openbao", Temporal: false,
		Entities: []string{"team"},
		CompositionHashes: map[string]string{
			"src/shared/di/providers.py": "deadbeef",
		},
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
