package compat

import "testing"

func TestProtocolsFor_SharedDishkaAcrossThreeFrameworks(t *testing.T) {
	for _, fw := range []string{"fastapi", "flask", "litestar"} {
		protocols, err := ProtocolsFor(fw)
		if err != nil {
			t.Fatalf("ProtocolsFor(%q) error: %v", fw, err)
		}
		found := false
		for _, p := range protocols {
			if p == "dishka" {
				found = true
			}
		}
		if !found {
			t.Errorf("%q should declare the dishka protocol, got %v", fw, protocols)
		}
	}
}

func TestProtocolsFor_ManualFrameworksDeclareNoDishka(t *testing.T) {
	for _, fw := range []string{"django", "robyn"} {
		protocols, _ := ProtocolsFor(fw)
		for _, p := range protocols {
			if p == "dishka" {
				t.Errorf("%q should not declare dishka (DI is manual)", fw)
			}
		}
	}
}

func TestProtocolsFor_OnlyFastAPIHasRoutingProtocols(t *testing.T) {
	fastapiProtocols, _ := ProtocolsFor("fastapi")
	if !contains(fastapiProtocols, "fastapi-router") || !contains(fastapiProtocols, "fastapi-exceptions") {
		t.Errorf("fastapi protocols = %v, want fastapi-router and fastapi-exceptions", fastapiProtocols)
	}
	for _, fw := range []string{"flask", "litestar", "django", "robyn"} {
		protocols, _ := ProtocolsFor(fw)
		if contains(protocols, "fastapi-router") {
			t.Errorf("%q should not declare fastapi-router", fw)
		}
	}
}

func TestValidLayoutsFor_Django_FeatureFirstOnly(t *testing.T) {
	layouts, _ := ValidLayoutsFor("django")
	if len(layouts) != 1 || layouts[0] != "feature-first" {
		t.Errorf("django layouts = %v, want [feature-first]", layouts)
	}
}

func TestValidate_DjangoWithSQLAlchemy_Rejected(t *testing.T) {
	if err := Validate("django", "sqlalchemy-postgres", "feature-first"); err == nil {
		t.Fatalf("expected django+sqlalchemy-postgres to be rejected")
	}
}

func TestValidate_FastAPIWithSQLAlchemyFeatureFirst_Accepted(t *testing.T) {
	if err := Validate("fastapi", "sqlalchemy-postgres", "feature-first"); err != nil {
		t.Fatalf("expected valid combination, got %v", err)
	}
}

func TestValidateTenancyConsistency_TenancyOffAllowsSelfHostedAndNone(t *testing.T) {
	if err := ValidateTenancyConsistency(false, "none", "self-hosted", "none"); err != nil {
		t.Fatalf("expected no error when tenancy=false, got %v", err)
	}
}

func TestValidateTenancyConsistency_TenancyOffRejectsAuthentikOrOpenbao(t *testing.T) {
	if err := ValidateTenancyConsistency(false, "sqlalchemy-postgres", "authentik", "none"); err == nil {
		t.Fatalf("expected error: auth=authentik requires tenancy=true")
	}
	if err := ValidateTenancyConsistency(false, "sqlalchemy-postgres", "self-hosted", "openbao"); err == nil {
		t.Fatalf("expected error: secrets=openbao requires tenancy=true")
	}
}

func TestValidateTenancyConsistency_TenancyOnRequiresAuthentikSQLAlchemyOpenbao(t *testing.T) {
	if err := ValidateTenancyConsistency(true, "sqlalchemy-postgres", "authentik", "openbao"); err != nil {
		t.Fatalf("expected valid combination, got %v", err)
	}
	if err := ValidateTenancyConsistency(true, "none", "authentik", "openbao"); err == nil {
		t.Fatalf("expected error: tenancy=true with db=none")
	}
	if err := ValidateTenancyConsistency(true, "sqlalchemy-postgres", "self-hosted", "openbao"); err == nil {
		t.Fatalf("expected error: tenancy=true with auth=self-hosted")
	}
	if err := ValidateTenancyConsistency(true, "sqlalchemy-postgres", "authentik", "none"); err == nil {
		t.Fatalf("expected error: tenancy=true with secrets=none")
	}
}

func TestValidateEntities_TeamRequiresTenancyAndAuthentik(t *testing.T) {
	if err := ValidateEntities([]string{"team"}, false, "authentik", "fastapi"); err == nil {
		t.Fatalf("expected error: team requires tenancy=true")
	}
	if err := ValidateEntities([]string{"team"}, true, "self-hosted", "fastapi"); err == nil {
		t.Fatalf("expected error: team requires auth=authentik")
	}
	if err := ValidateEntities([]string{"team"}, true, "authentik", "flask"); err == nil {
		t.Fatalf("expected error: team is fastapi-only in this revision")
	}
	if err := ValidateEntities([]string{"team"}, true, "authentik", "fastapi"); err != nil {
		t.Fatalf("expected no error, got %v", err)
	}
}

func TestValidateEntities_UnknownEntityHasNoConstraint(t *testing.T) {
	if err := ValidateEntities([]string{"invoice"}, false, "self-hosted", "flask"); err != nil {
		t.Fatalf("expected no error for an entity with no requirements, got %v", err)
	}
}

func TestValidateTenancyFrameworkSupport(t *testing.T) {
	if err := ValidateTenancyFrameworkSupport(true, "fastapi"); err != nil {
		t.Fatalf("expected fastapi to support tenancy, got %v", err)
	}
	if err := ValidateTenancyFrameworkSupport(false, "flask"); err != nil {
		t.Fatalf("expected no error when tenancy=false regardless of framework, got %v", err)
	}
	for _, fw := range []string{"flask", "litestar", "django", "robyn"} {
		if err := ValidateTenancyFrameworkSupport(true, fw); err == nil {
			t.Fatalf("expected tenancy=true with framework=%q to be rejected", fw)
		}
	}
}
