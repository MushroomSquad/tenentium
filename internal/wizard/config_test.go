package wizard

import (
	"os"
	"path/filepath"
	"testing"
)

func TestLoadConfig_ValidFile(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
project_name: acme
framework: fastapi
db: sqlalchemy-postgres
tenancy: true
layout: feature-first
auth_adapter: authentik
secrets_adapter: openbao
temporal: false
entities: [team]
`), 0o644)

	bc, err := LoadConfig(path)
	if err != nil {
		t.Fatalf("LoadConfig error: %v", err)
	}
	if bc.ProjectName != "acme" || bc.Framework != "fastapi" || !bc.Tenancy || len(bc.Entities) != 1 {
		t.Errorf("unexpected BuildContext: %+v", bc)
	}
}

func TestLoadConfig_InvalidCombination_Errors(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
project_name: acme
framework: django
db: sqlalchemy-postgres
layout: feature-first
auth_adapter: authentik
secrets_adapter: none
`), 0o644)
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}

func TestValidateAdapters_RejectsUnrecognizedOrEmpty(t *testing.T) {
	cases := []struct {
		name    string
		auth    string
		secrets string
	}{
		{"empty auth", "", "openbao"},
		{"unrecognized auth", "bogus", "openbao"},
		{"empty secrets", "authentik", ""},
		{"unrecognized secrets", "authentik", "bogus"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if err := validateAdapters(tc.auth, tc.secrets); err == nil {
				t.Fatalf("expected error for auth=%q secrets=%q", tc.auth, tc.secrets)
			}
		})
	}
}

func TestValidateAdapters_AcceptsValidCombinations(t *testing.T) {
	cases := [][2]string{
		{"authentik", "openbao"},
		{"authentik", "none"},
		{"self-hosted", "openbao"},
		{"self-hosted", "none"},
	}
	for _, tc := range cases {
		if err := validateAdapters(tc[0], tc[1]); err != nil {
			t.Errorf("unexpected error for auth=%q secrets=%q: %v", tc[0], tc[1], err)
		}
	}
}

func TestLoadConfig_UnrecognizedSecretsAdapter_Errors(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
project_name: acme
framework: fastapi
db: sqlalchemy-postgres
tenancy: false
layout: feature-first
auth_adapter: self-hosted
secrets_adapter: bogus
`), 0o644)
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error for unrecognized secrets_adapter")
	}
}

func TestLoadConfig_TeamEntityWithoutTenancy_Errors(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
project_name: acme
framework: fastapi
db: sqlalchemy-postgres
tenancy: false
layout: feature-first
auth_adapter: self-hosted
secrets_adapter: none
entities: [team]
`), 0o644)
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error: entity %q requires tenancy=true, rejected before any file is written", "team")
	}
}

func TestLoadConfig_MissingFile_Errors(t *testing.T) {
	if _, err := LoadConfig(filepath.Join(t.TempDir(), "does-not-exist.yaml")); err == nil {
		t.Fatalf("expected error for missing config file")
	}
}

func TestLoadConfig_BlankProjectName_Errors(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "project.yaml")
	os.WriteFile(path, []byte(`
framework: fastapi
db: sqlalchemy-postgres
layout: feature-first
auth_adapter: self-hosted
secrets_adapter: none
`), 0o644)
	if _, err := LoadConfig(path); err == nil {
		t.Fatalf("expected error for a config with no project_name")
	}
}
