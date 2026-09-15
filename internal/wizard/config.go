package wizard

import (
	"fmt"
	"os"

	"gopkg.in/yaml.v3"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
)

type fileConfig struct {
	ProjectName    string   `yaml:"project_name"`
	Framework      string   `yaml:"framework"`
	DB             string   `yaml:"db"`
	Tenancy        bool     `yaml:"tenancy"`
	Layout         string   `yaml:"layout"`
	AuthAdapter    string   `yaml:"auth_adapter"`
	SecretsAdapter string   `yaml:"secrets_adapter"`
	Temporal       bool     `yaml:"temporal"`
	Entities       []string `yaml:"entities"`
}

// validateAdapters rejects an empty or unrecognized auth/secrets adapter
// before it reaches axis rendering, where it would otherwise fail as a
// confusing "axis template root templates/auth not found" deep inside
// the engine instead of a clear message at the input-mode boundary.
// Shared by LoadConfig (here) and ParseFlags (Task 15) — round-6 critic
// Major #4 found an earlier draft validated `--auth` in ParseFlags only,
// leaving `--secrets bogus` and every field of `LoadConfig` unchecked.
func validateAdapters(auth, secrets string) error {
	if auth != "authentik" && auth != "self-hosted" {
		return fmt.Errorf("auth adapter must be one of: authentik, self-hosted (got %q)", auth)
	}
	if secrets != "openbao" && secrets != "none" {
		return fmt.Errorf("secrets adapter must be one of: openbao, none (got %q)", secrets)
	}
	return nil
}

func LoadConfig(path string) (engine.BuildContext, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return engine.BuildContext{}, fmt.Errorf("reading config %s: %w", path, err)
	}
	var cfg fileConfig
	if err := yaml.Unmarshal(data, &cfg); err != nil {
		return engine.BuildContext{}, fmt.Errorf("parsing config %s: %w", path, err)
	}
	if err := ValidateIdentifier(cfg.ProjectName); err != nil {
		return engine.BuildContext{}, err
	}
	if err := compat.Validate(cfg.Framework, cfg.DB, cfg.Layout); err != nil {
		return engine.BuildContext{}, err
	}
	if err := validateAdapters(cfg.AuthAdapter, cfg.SecretsAdapter); err != nil {
		return engine.BuildContext{}, err
	}
	if err := compat.ValidateTenancyConsistency(cfg.Tenancy, cfg.DB, cfg.AuthAdapter, cfg.SecretsAdapter); err != nil {
		return engine.BuildContext{}, err
	}
	if err := compat.ValidateTenancyFrameworkSupport(cfg.Tenancy, cfg.Framework); err != nil {
		return engine.BuildContext{}, err
	}
	if err := compat.ValidateEntities(cfg.Entities, cfg.Tenancy, cfg.AuthAdapter, cfg.Framework); err != nil {
		return engine.BuildContext{}, err
	}
	return engine.BuildContext{
		ProjectName: cfg.ProjectName, Framework: cfg.Framework, DB: cfg.DB,
		Tenancy: cfg.Tenancy, Layout: cfg.Layout, AuthAdapter: cfg.AuthAdapter,
		SecretsAdapter: cfg.SecretsAdapter, Temporal: cfg.Temporal, Entities: cfg.Entities,
	}, nil
}
