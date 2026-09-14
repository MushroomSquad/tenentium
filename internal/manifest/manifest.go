package manifest

import (
	"fmt"
	"os"
	"path/filepath"

	"gopkg.in/yaml.v3"
)

type Manifest struct {
	GeneratorVersion  string            `yaml:"generator_version"`
	ProjectName       string            `yaml:"project_name"`
	Framework         string            `yaml:"framework"`
	DB                string            `yaml:"db"`
	Tenancy           bool              `yaml:"tenancy"`
	Layout            string            `yaml:"layout"`
	AuthAdapter       string            `yaml:"auth_adapter"`
	SecretsAdapter    string            `yaml:"secrets_adapter"`
	Temporal          bool              `yaml:"temporal"`
	Entities          []string          `yaml:"entities"`
	CompositionHashes map[string]string `yaml:"composition_hashes"`
}

func Load(path string) (*Manifest, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("reading manifest at %s: %w", path, err)
	}
	var m Manifest
	if err := yaml.Unmarshal(data, &m); err != nil {
		return nil, fmt.Errorf("parsing manifest at %s: %w", path, err)
	}
	return &m, nil
}

func (m *Manifest) Save(path string) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return fmt.Errorf("creating manifest dir: %w", err)
	}
	data, err := yaml.Marshal(m)
	if err != nil {
		return fmt.Errorf("encoding manifest: %w", err)
	}
	if err := os.WriteFile(path, data, 0o644); err != nil {
		return fmt.Errorf("writing manifest at %s: %w", path, err)
	}
	return nil
}
