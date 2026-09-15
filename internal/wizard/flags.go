package wizard

import (
	"flag"
	"strings"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

// flagInputMarkers are every flag other than --target whose presence means
// "the user is driving this run non-interactively" — --target alone (the
// output directory) is not enough, since the interactive wizard also needs
// somewhere to write. An earlier draft only recognized --config/--framework,
// so `generator new --project-name acme --db sqlalchemy-postgres --target
// ./out` silently fell through to the interactive wizard and discarded
// every flag the user passed (round-6 critic Minor #15).
var flagInputMarkers = []string{
	"--config", "--framework", "--project-name", "--db", "--tenancy",
	"--layout", "--auth", "--secrets", "--temporal", "--entities",
}

func HasFlagInput(args []string) bool {
	for _, a := range args {
		for _, marker := range flagInputMarkers {
			if a == marker || strings.HasPrefix(a, marker+"=") {
				return true
			}
		}
	}
	return false
}

func ParseFlags(args []string) (engine.BuildContext, string, error) {
	fs := flag.NewFlagSet("new", flag.ContinueOnError)
	target := fs.String("target", "", "target directory")
	configPath := fs.String("config", "", "path to a YAML config file (bypasses other flags)")
	projectName := fs.String("project-name", "", "project name")
	framework := fs.String("framework", "", "framework")
	db := fs.String("db", "", "database/ORM")
	tenancy := fs.Bool("tenancy", false, "enable multitenancy")
	layoutFlag := fs.String("layout", "feature-first", "code layout style")
	auth := fs.String("auth", "", "auth adapter")
	secrets := fs.String("secrets", "none", "secrets adapter")
	temporal := fs.Bool("temporal", false, "enable Temporal")
	entitiesCSV := fs.String("entities", "", "comma-separated demo entities to include")

	if err := fs.Parse(args); err != nil {
		return engine.BuildContext{}, "", err
	}
	if *configPath != "" {
		bc, err := LoadConfig(*configPath)
		return bc, *target, err
	}

	if err := ValidateIdentifier(*projectName); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.Validate(*framework, *db, *layoutFlag); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := validateAdapters(*auth, *secrets); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyConsistency(*tenancy, *db, *auth, *secrets); err != nil {
		return engine.BuildContext{}, "", err
	}
	if err := compat.ValidateTenancyFrameworkSupport(*tenancy, *framework); err != nil {
		return engine.BuildContext{}, "", err
	}

	var entities []string
	if *entitiesCSV != "" {
		entities = strings.Split(*entitiesCSV, ",")
	}
	if err := compat.ValidateEntities(entities, *tenancy, *auth, *framework); err != nil {
		return engine.BuildContext{}, "", err
	}
	return engine.BuildContext{
		ProjectName: *projectName, Framework: *framework, DB: *db, Tenancy: *tenancy,
		Layout: *layoutFlag, AuthAdapter: *auth, SecretsAdapter: *secrets, Temporal: *temporal,
		Entities: entities,
	}, *target, nil
}
