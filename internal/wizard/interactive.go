package wizard

import (
	"sort"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

type Prompter interface {
	AskText(prompt string) (string, error)
	AskString(prompt string, options []string) (string, error)
	AskBool(prompt string) (bool, error)
}

// implementedFrameworkOptions is the sorted set of frameworks the wizard
// may offer: those with FrameworkInfo.Implemented set, i.e. the ones that
// actually have template subtrees. compat.Frameworks also describes
// frameworks the compatibility matrix knows about but that cannot be
// generated yet (django, robyn) — offering those produced a confident-looking
// prompt whose every answer ends in a render failure, the same
// "asked-then-rejected" defect spec §10 exists to prevent.
func implementedFrameworkOptions() []string {
	options := make([]string, 0, len(compat.Frameworks))
	for name, info := range compat.Frameworks {
		if !info.Implemented {
			continue
		}
		options = append(options, name)
	}
	sort.Strings(options)
	return options
}

func RunInteractive(p Prompter) (engine.BuildContext, string, error) {
	projectName, err := p.AskText("Project name (lowercase snake_case)")
	if err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := ValidateIdentifier(projectName); err != nil {
		return engine.BuildContext{}, "", err
	}

	target, err := p.AskText("Target directory")
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	// Ask framework BEFORE tenancy: whether multitenancy can even be
	// offered depends on the framework's valid DBs containing a
	// sqlalchemy-* option (spec §10 — an ineligible question must never
	// be asked, not asked then rejected; asking tenancy first and
	// discovering django/robyn/mongodb-only choices can't honor it was
	// the exact bug the fourth review round found).
	framework, err := p.AskString("Framework", implementedFrameworkOptions())
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	validDBs, _ := compat.ValidDBsFor(framework)
	// Round-6 architect review, finding B5: tenancy is only wired for
	// fastapi in this revision (compat.ValidateTenancyFrameworkSupport,
	// Task 3) — a ValidDBs-only gate let flask/litestar/robyn (all of
	// which also list a sqlalchemy-* db) through, generating a project
	// where tenancy's domain/application/outbound content renders with no
	// route, provider, or bootstrap to reach it. Suppressing the question
	// here keeps spec §10's "ineligible question is unselectable, not
	// asked then rejected" property; ValidateTenancyFrameworkSupport below
	// is the defense-in-depth backstop, same relationship as the db/layout
	// checks already have with compat.Validate.
	frameworkSupportsTenancy := framework == "fastapi"

	var tenancy bool
	if frameworkSupportsTenancy {
		tenancy, err = p.AskBool("Is this project multitenant?")
		if err != nil {
			return engine.BuildContext{}, "", err
		}
	}

	var db, auth, secrets string
	if tenancy {
		// spec §15.1/§16: tenancy=true is a fixed combination, not three
		// independent choices — do not even ask, so an invalid combination
		// is unselectable rather than rejected after the fact.
		db, auth, secrets = "sqlalchemy-postgres", "authentik", "openbao"
	} else {
		db, err = p.AskString("Database/ORM", validDBs)
		if err != nil {
			return engine.BuildContext{}, "", err
		}
		// auth=authentik and secrets=openbao both require tenancy=true
		// (the biconditional half of ValidateTenancyConsistency) — with
		// tenancy=false neither is offered, so there is nothing left to
		// ask; a future auth/secrets adapter with no tenancy dependency
		// would reopen these as real choices.
		auth, secrets = "self-hosted", "none"
	}

	temporal, err := p.AskBool("Enable Temporal?")
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	validLayouts, _ := compat.ValidLayoutsFor(framework)
	layoutChoice, err := p.AskString("Layout style", validLayouts)
	if err != nil {
		return engine.BuildContext{}, "", err
	}

	var entities []string
	// team requires tenancy=true, auth=authentik, framework=fastapi
	// (compat.EntityRequirements, Task 24) — suppress the question
	// entirely rather than asking then rejecting (spec §10).
	if tenancy && auth == "authentik" && framework == "fastapi" {
		includeTeam, err := p.AskBool("Include the 'team' demo bounded context?")
		if err != nil {
			return engine.BuildContext{}, "", err
		}
		if includeTeam {
			entities = append(entities, "team")
		}
	}

	bc := engine.BuildContext{
		ProjectName: projectName, Framework: framework, DB: db, Tenancy: tenancy,
		Layout: layoutChoice, AuthAdapter: auth, SecretsAdapter: secrets, Temporal: temporal,
		Entities: entities,
	}
	// Defense-in-depth: the question flow above is constructed so none of
	// these should ever fail, but assert it rather than assume it — a
	// future edit to the suppression logic above should fail a test, not
	// silently regress to asking-then-rejecting.
	if err := compat.Validate(bc.Framework, bc.DB, bc.Layout); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateEntities(bc.Entities, bc.Tenancy, bc.AuthAdapter, bc.Framework); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyConsistency(bc.Tenancy, bc.DB, bc.AuthAdapter, bc.SecretsAdapter); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyFrameworkSupport(bc.Tenancy, bc.Framework); err != nil {
		return engine.BuildContext{}, "", err
	}
	return bc, target, nil
}
