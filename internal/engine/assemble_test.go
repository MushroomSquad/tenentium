package engine

import (
	"strings"
	"testing"
)

func TestAssemble_MergesFragmentsAndRendersTemplate(t *testing.T) {
	base := map[string]string{
		"pyproject.toml": "[project]\nname = \"{{.ProjectName}}\"\ndependencies = [\n{{INSERT:deps}}\n]\n",
	}
	fragments := map[string][]RenderedFragment{
		"deps": {
			{Name: "deps", Content: []byte(`  "fastapi==0.115.5",`)},
			{Name: "deps", Content: []byte(`  "sqlalchemy==2.0.36",`)},
		},
	}
	out, err := Assemble(fragments, base, BuildContext{ProjectName: "acme"})
	if err != nil {
		t.Fatalf("Assemble error: %v", err)
	}
	content := string(out["pyproject.toml"])
	if !strings.Contains(content, `name = "acme"`) {
		t.Errorf("ProjectName not rendered:\n%s", content)
	}
	if !strings.Contains(content, `"fastapi==0.115.5",`) || !strings.Contains(content, `"sqlalchemy==2.0.36",`) {
		t.Fatalf("fragments not merged:\n%s", content)
	}
}

func TestAssemble_TemplatesTheOutputPathKey(t *testing.T) {
	base := map[string]string{
		"src/{{.ProjectName}}/settings.py": "INSTALLED_APPS = [\n{{INSERT:installed-app}}\n]\n",
	}
	out, err := Assemble(map[string][]RenderedFragment{}, base, BuildContext{ProjectName: "acme"})
	if err != nil {
		t.Fatalf("Assemble error: %v", err)
	}
	if _, ok := out["src/acme/settings.py"]; !ok {
		t.Fatalf("expected templated key 'src/acme/settings.py', got keys %v", keysOf(out))
	}
}

func keysOf(m map[string][]byte) []string {
	ks := make([]string, 0, len(m))
	for k := range m {
		ks = append(ks, k)
	}
	return ks
}

func TestAssemble_UnknownFragmentName_Errors(t *testing.T) {
	base := map[string]string{"README.md": "# {{.ProjectName}}\n{{INSERT:readme-sections}}\n"}
	fragments := map[string][]RenderedFragment{"typo-marker": {{Name: "typo-marker", Content: []byte("oops")}}}
	if _, err := Assemble(fragments, base, BuildContext{}); err == nil {
		t.Fatalf("expected error for fragment name with no matching marker")
	}
}

func TestAssemble_NoFragmentsForMarker_LeavesEmpty(t *testing.T) {
	base := map[string]string{"README.md": "# Project\n{{INSERT:readme-sections}}\n"}
	out, err := Assemble(map[string][]RenderedFragment{}, base, BuildContext{})
	if err != nil {
		t.Fatalf("Assemble error: %v", err)
	}
	if strings.Contains(string(out["README.md"]), "INSERT") {
		t.Fatalf("marker not cleared: %s", out["README.md"])
	}
}
