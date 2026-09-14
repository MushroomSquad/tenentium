package engine

import (
	"os"
	"strings"
	"testing"

	"projectgen/internal/engine/layout"
)

func TestRenderEntity_FeatureFirst_FileLayout(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, _, err := RenderEntity(fsys, "demo_entity", BuildContext{ProjectName: "acme"}, resolver)
	if err != nil {
		t.Fatalf("RenderEntity error: %v", err)
	}
	paths := map[string]string{}
	for _, f := range files {
		paths[f.RelPath] = string(f.Content)
	}
	if _, ok := paths["src/demo_entity/domain/thing.py"]; !ok {
		t.Errorf("missing domain file: %+v", paths)
	}
	appContent, ok := paths["src/demo_entity/application/uses_domain.py"]
	if !ok || !strings.Contains(appContent, "from src.demo_entity.domain.thing import Thing") {
		t.Errorf("modpath not rendered correctly: %q (ok=%v)", appContent, ok)
	}
}

func TestRenderFrameworkEntity_ResolvesNestedPathAndCollectsFragment(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, frags, err := RenderFrameworkEntity(fsys, "demo", "demo_entity", BuildContext{Framework: "demo"}, resolver)
	if err != nil {
		t.Fatalf("RenderFrameworkEntity error: %v", err)
	}
	if len(files) != 1 || files[0].RelPath != "src/demo_entity/infrastructure/route.py" {
		t.Fatalf("Files = %+v", files)
	}
	if len(frags) != 1 || frags[0].Name != "di-provide" || !strings.Contains(string(frags[0].Content), "DemoEntityProvider") {
		t.Fatalf("Fragments = %+v", frags)
	}
}

func TestRenderEntity_UseCaseName_TemplatesLeafDirectory(t *testing.T) {
	fsys := os.DirFS("testdata")
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, _, err := RenderEntityNamed(fsys, "_use_case_demo", "billing", "create_invoice", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderEntityNamed error: %v", err)
	}
	if len(files) != 1 {
		t.Fatalf("Files = %+v", files)
	}
	want := "src/billing/application/create_invoice/dto.py"
	if files[0].RelPath != want {
		t.Errorf("RelPath = %q, want %q", files[0].RelPath, want)
	}
	if !strings.Contains(string(files[0].Content), "class CreateInvoiceInputDTO") {
		t.Errorf("UseCaseClassName not rendered: %q", files[0].Content)
	}
}

func TestToPascalCase(t *testing.T) {
	cases := map[string]string{"team": "Team", "billing_plan": "BillingPlan", "create_invoice": "CreateInvoice"}
	for in, want := range cases {
		if got := toPascalCase(in); got != want {
			t.Errorf("toPascalCase(%q) = %q, want %q", in, got, want)
		}
	}
}
