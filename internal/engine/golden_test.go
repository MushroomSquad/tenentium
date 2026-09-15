package engine

import (
	"os"
	"path/filepath"
	"testing"

	"projectgen/templates"
)

func TestGolden_ReferenceProfile_MatchesFixtures(t *testing.T) {
	if err := RegisterFastAPIComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFastAPIComposition: %v", err)
	}
	if err := RegisterFlaskComposition(templates.FS); err != nil {
		t.Fatalf("RegisterFlaskComposition: %v", err)
	}
	if err := RegisterLitestarComposition(templates.FS); err != nil {
		t.Fatalf("RegisterLitestarComposition: %v", err)
	}
	cases := []struct {
		name string
		bc   BuildContext
	}{
		{"fastapi-multitenant-feature-first", BuildContext{
			ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
			Tenancy: true, Layout: "feature-first", AuthAdapter: "authentik",
			SecretsAdapter: "openbao", Temporal: false, Entities: []string{"team"},
		}},
		{"fastapi-nontenant-layer-first", BuildContext{
			ProjectName: "acme", Framework: "fastapi", DB: "sqlalchemy-postgres",
			Tenancy: false, Layout: "layer-first", AuthAdapter: "self-hosted",
			SecretsAdapter: "none", Temporal: false,
		}},
		{"flask-nontenant-feature-first", BuildContext{
			ProjectName: "acme", Framework: "flask", DB: "sqlalchemy-postgres",
			Tenancy: false, Layout: "feature-first", AuthAdapter: "self-hosted",
			SecretsAdapter: "none", Temporal: false,
		}},
		{"litestar-nontenant-feature-first", BuildContext{
			ProjectName: "acme", Framework: "litestar", DB: "sqlalchemy-postgres",
			Tenancy: false, Layout: "feature-first", AuthAdapter: "self-hosted",
			SecretsAdapter: "none", Temporal: false,
		}},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			out := filepath.Join(t.TempDir(), "out")
			if err := Generate(templates.FS, c.bc, out); err != nil {
				t.Fatalf("Generate error: %v", err)
			}
			assertDirsEqualSymmetric(t, filepath.Join("testdata", "golden", c.name), out)
		})
	}
}

func listFiles(t *testing.T, root string) map[string][]byte {
	t.Helper()
	files := map[string][]byte{}
	filepath.WalkDir(root, func(p string, d os.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		rel, _ := filepath.Rel(root, p)
		content, err := os.ReadFile(p)
		if err != nil {
			t.Fatal(err)
		}
		files[rel] = content
		return nil
	})
	return files
}

func assertDirsEqualSymmetric(t *testing.T, golden, actual string) {
	t.Helper()
	wantFiles, gotFiles := listFiles(t, golden), listFiles(t, actual)
	for rel, want := range wantFiles {
		got, ok := gotFiles[rel]
		if !ok {
			t.Errorf("missing file (present in golden, absent in generated): %s", rel)
			continue
		}
		if string(want) != string(got) {
			t.Errorf("%s: content mismatch", rel)
		}
	}
	for rel := range gotFiles {
		if _, ok := wantFiles[rel]; !ok {
			t.Errorf("unexpected extra file (absent from golden, present in generated): %s", rel)
		}
	}
}
