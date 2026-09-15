package wizard

import "testing"

func TestHasFlagInput(t *testing.T) {
	if HasFlagInput(nil) {
		t.Errorf("no args should not count as flag input")
	}
	if !HasFlagInput([]string{"--framework", "fastapi"}) {
		t.Errorf("--framework should count as flag input")
	}
	if !HasFlagInput([]string{"--config", "x.yaml"}) {
		t.Errorf("--config should count as flag input")
	}
	if HasFlagInput([]string{"--target", "./out"}) {
		t.Errorf("--target alone should not count as flag input")
	}
	if !HasFlagInput([]string{"--project-name", "acme", "--db", "sqlalchemy-postgres"}) {
		t.Errorf("--project-name/--db should count as flag input, not just --config/--framework")
	}
}

func TestParseFlags_BuildsContextFromFlags(t *testing.T) {
	bc, target, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--tenancy=true", "--layout", "feature-first",
		"--auth", "authentik", "--secrets", "openbao", "--temporal=false", "--entities", "team",
	})
	if err != nil {
		t.Fatalf("ParseFlags error: %v", err)
	}
	if target != "./out" || bc.Framework != "fastapi" || !bc.Tenancy || len(bc.Entities) != 1 {
		t.Errorf("unexpected: bc=%+v target=%q", bc, target)
	}
}

func TestParseFlags_InvalidCombination_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "django",
		"--db", "sqlalchemy-postgres", "--layout", "feature-first", "--auth", "authentik", "--secrets", "none",
	})
	if err == nil {
		t.Fatalf("expected error for django+sqlalchemy-postgres")
	}
}

func TestParseFlags_ConfigTakesPrecedence(t *testing.T) {
	_, _, err := ParseFlags([]string{"--config", "/does/not/exist.yaml"})
	if err == nil {
		t.Fatalf("expected error surfaced from LoadConfig for missing file")
	}
}

func TestParseFlags_MissingAuth_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--layout", "feature-first", "--secrets", "none",
	})
	if err == nil {
		t.Fatalf("expected error when --auth is omitted (empty string is not a valid adapter)")
	}
}

func TestParseFlags_UnrecognizedSecrets_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--layout", "feature-first", "--auth", "self-hosted", "--secrets", "bogus",
	})
	if err == nil {
		t.Fatalf("expected error for an unrecognized --secrets value")
	}
}

func TestParseFlags_TeamEntityWithoutTenancy_Errors(t *testing.T) {
	_, _, err := ParseFlags([]string{
		"--target", "./out", "--project-name", "acme", "--framework", "fastapi",
		"--db", "sqlalchemy-postgres", "--tenancy=false", "--layout", "feature-first",
		"--auth", "self-hosted", "--secrets", "none", "--entities", "team",
	})
	if err == nil {
		t.Fatalf("expected error: entity %q requires tenancy=true, rejected before any file is written", "team")
	}
}
