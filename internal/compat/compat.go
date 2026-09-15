package compat

import "fmt"

type DIMechanism string

const (
	DIDishka DIMechanism = "dishka"
	DIManual DIMechanism = "manual"
)

var bothLayouts = []string{"feature-first", "layer-first"}
var featureFirstOnly = []string{"feature-first"}
var sqlOrNoDB = []string{"sqlalchemy-postgres", "sqlalchemy-mysql", "mongodb", "none"}

type FrameworkInfo struct {
	Name                 string
	ValidDBs             []string
	ValidLayouts         []string
	CompositionProtocols []string
	DI                   DIMechanism
	// Implemented is true only for frameworks that actually ship template
	// subtrees in this revision. The compatibility matrix intentionally
	// describes more frameworks than are implemented (Tasks 31-32), but the
	// interactive wizard must not offer a choice that cannot be generated.
	Implemented bool
}

var Frameworks = map[string]FrameworkInfo{
	"fastapi": {
		Name: "fastapi", DI: DIDishka, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"dishka", "fastapi-router", "fastapi-exceptions"},
		Implemented:          true,
	},
	"flask": {
		Name: "flask", DI: DIDishka, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"dishka"},
		Implemented:          true,
	},
	"litestar": {
		Name: "litestar", DI: DIDishka, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"dishka"},
		Implemented:          true,
	},
	"robyn": {
		Name: "robyn", DI: DIManual, ValidLayouts: bothLayouts, ValidDBs: sqlOrNoDB,
		CompositionProtocols: []string{"robyn-register"},
	},
	"django": {
		Name: "django", DI: DIManual, ValidLayouts: featureFirstOnly,
		ValidDBs:             []string{"django-orm-postgres", "django-orm-mysql", "django-orm-sqlite", "mongodb"},
		CompositionProtocols: []string{"django-apps", "django-urls"},
	},
}

func ValidDBsFor(framework string) ([]string, error) {
	info, ok := Frameworks[framework]
	if !ok {
		return nil, fmt.Errorf("unknown framework %q", framework)
	}
	return info.ValidDBs, nil
}

func ValidLayoutsFor(framework string) ([]string, error) {
	info, ok := Frameworks[framework]
	if !ok {
		return nil, fmt.Errorf("unknown framework %q", framework)
	}
	return info.ValidLayouts, nil
}

func ProtocolsFor(framework string) ([]string, error) {
	info, ok := Frameworks[framework]
	if !ok {
		return nil, fmt.Errorf("unknown framework %q", framework)
	}
	return info.CompositionProtocols, nil
}

func Validate(framework, db, layout string) error {
	dbs, err := ValidDBsFor(framework)
	if err != nil {
		return err
	}
	if !contains(dbs, db) {
		return fmt.Errorf("db %q is not valid for framework %q (valid: %v)", db, framework, dbs)
	}
	layouts, _ := ValidLayoutsFor(framework)
	if !contains(layouts, layout) {
		return fmt.Errorf("layout %q is not valid for framework %q (valid: %v)", layout, framework, layouts)
	}
	return nil
}

// ValidateTenancyConsistency enforces spec §15.1/§16: tenancy=true is not
// an independently swappable axis in this codebase — TenantProvisioner's
// outbound adapters ARE Authentik (identity groups), a sqlalchemy-backed
// tenant registry, and OpenBao (tenant secret namespace). The relationship
// is a true biconditional, not one-directional: auth=authentik and
// secrets=openbao are THEMSELVES tenant-scoped in their own ordinary
// content (verified by reading the live src/secrets/**, src/shared/auth/**
// — both import TenantContext/TenantRolePolicy directly), so selecting
// either without tenancy=true is equally broken as the reverse. temporal
// stays genuinely independent (NullTemporalTenancyAdapter is real
// optionality) and is not part of this constraint.
func ValidateTenancyConsistency(tenancy bool, db, authAdapter, secretsAdapter string) error {
	if !tenancy {
		if authAdapter == "authentik" {
			return fmt.Errorf("auth=authentik requires tenancy=true in this revision")
		}
		if secretsAdapter == "openbao" {
			return fmt.Errorf("secrets=openbao requires tenancy=true in this revision")
		}
		return nil
	}
	if authAdapter != "authentik" {
		return fmt.Errorf("tenancy=true requires auth=authentik, got %q", authAdapter)
	}
	if db != "sqlalchemy-postgres" && db != "sqlalchemy-mysql" {
		return fmt.Errorf("tenancy=true requires a sqlalchemy-* db, got %q", db)
	}
	if secretsAdapter != "openbao" {
		return fmt.Errorf("tenancy=true requires secrets=openbao, got %q", secretsAdapter)
	}
	return nil
}

// tenancySupportedFrameworks lists frameworks whose FastAPI-router-shaped
// protocol subtree tenancy/on actually renders into (TenancyProvider,
// tenancy's inbound HTTP routes, bootstrap.py — Task 21) in this
// revision. tenancy/on's ordinary content (domain/application/outbound
// adapters) renders for any framework regardless, but without this check
// a Flask/Litestar/Robyn project with tenancy=true would render all of
// that with no way to reach it — the same "syntactically valid but
// silently unregistered" failure spec §15.4 exists to prevent for
// entities, one level up: an axis, not just an entity, can have a
// framework requirement. Round-6 architect review, finding B5.
var tenancySupportedFrameworks = []string{"fastapi"}

func ValidateTenancyFrameworkSupport(tenancy bool, framework string) error {
	if !tenancy {
		return nil
	}
	if !contains(tenancySupportedFrameworks, framework) {
		return fmt.Errorf("tenancy=true is only supported for framework=fastapi in this revision (tenancy's HTTP routes/provider/bootstrap have no protocol subtree for %q yet), got framework=%q", framework, framework)
	}
	return nil
}

// EntityRequirement expresses a demo entity's real domain-fit constraints
// on the axes it was implemented against — the same idea as
// ValidateTenancyConsistency, one level down (per-entity instead of
// per-axis). A missing entry means the entity has no constraint (the
// default for anything scaffolded fresh via add-entity).
type EntityRequirement struct {
	RequiresTenancy     bool
	RequiresAuthAdapter string   // empty = no constraint
	SupportedFrameworks []string // empty = all frameworks
}

// EntityRequirements maps a demo entity name to its requirements. "team"
// models org-scoped membership backed directly by Authentik's users/groups
// API (its outbound adapters call Authentik's Admin API, not a generic
// auth port), which does not exist without tenancy=true; its infrastructure
// layer only exists under templates/framework/fastapi/entity-inbound/team
// in this revision, hence SupportedFrameworks.
var EntityRequirements = map[string]EntityRequirement{
	"team": {RequiresTenancy: true, RequiresAuthAdapter: "authentik", SupportedFrameworks: []string{"fastapi"}},
}

// ValidateEntities enforces EntityRequirements against the entities a
// BuildContext (or manifest) selects, alongside its tenancy/auth/framework
// axes. Called from every place an entity list is finalized before
// rendering: wizard.ParseFlags, wizard.LoadConfig, wizard.RunInteractive,
// engine.Generate, and wizard.AddEntity.
func ValidateEntities(entities []string, tenancy bool, authAdapter, framework string) error {
	for _, e := range entities {
		req, ok := EntityRequirements[e]
		if !ok {
			continue
		}
		if req.RequiresTenancy && !tenancy {
			return fmt.Errorf("entity %q requires tenancy=true", e)
		}
		if req.RequiresAuthAdapter != "" && authAdapter != req.RequiresAuthAdapter {
			return fmt.Errorf("entity %q requires auth adapter %q, got %q", e, req.RequiresAuthAdapter, authAdapter)
		}
		if len(req.SupportedFrameworks) > 0 && !contains(req.SupportedFrameworks, framework) {
			return fmt.Errorf("entity %q is only available for frameworks %v, got %q", e, req.SupportedFrameworks, framework)
		}
	}
	return nil
}

func contains(xs []string, x string) bool {
	for _, v := range xs {
		if v == x {
			return true
		}
	}
	return false
}
