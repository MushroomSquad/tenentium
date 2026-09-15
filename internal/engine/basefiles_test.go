package engine

import (
	"strings"
	"testing"
)

func TestSharedTemplateFiles_ContainsExpectedMarkers(t *testing.T) {
	want := map[string]string{
		"pyproject.toml": "{{INSERT:deps}}", "docker-compose.yml": "{{INSERT:compose-services}}",
		".env.example": "{{INSERT:env}}", "README.md": "{{INSERT:readme-sections}}",
	}
	for file, marker := range want {
		tmpl, ok := SharedTemplateFiles[file]
		if !ok || !strings.Contains(tmpl, marker) {
			t.Errorf("%s missing marker %s (present=%v)", file, marker, ok)
		}
	}
}
