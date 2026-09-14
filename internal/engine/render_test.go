package engine

import (
	"os"
	"testing"
)

func TestRenderAxis_RendersFilesAndFragments(t *testing.T) {
	fsys := os.DirFS("testdata")
	bc := BuildContext{ProjectName: "acme", Framework: "demo"}

	out, err := RenderAxis(fsys, "framework", "demo", bc)
	if err != nil {
		t.Fatalf("RenderAxis error: %v", err)
	}
	if len(out.Files) != 1 || out.Files[0].RelPath != "main.py" {
		t.Fatalf("Files = %+v, want exactly main.py", out.Files)
	}
	if len(out.Fragments) != 1 || out.Fragments[0].Name != "deps" {
		t.Fatalf("Fragments = %+v, want exactly one 'deps' fragment", out.Fragments)
	}
}

func TestRenderAxis_SkipsCompositionAndEntityInboundSubtrees(t *testing.T) {
	fsys := os.DirFS("testdata")
	out, err := RenderAxis(fsys, "framework", "demo", BuildContext{Framework: "demo"})
	if err != nil {
		t.Fatalf("RenderAxis error: %v", err)
	}
	for _, f := range out.Files {
		if f.RelPath == "composition/providers.py" {
			t.Fatalf("composition/ subtree leaked into ordinary axis output: %+v", out.Files)
		}
	}
	for _, f := range out.Files {
		if f.RelPath == "entity-inbound/x/infrastructure/route.py" {
			t.Fatalf("entity-inbound/ subtree leaked into ordinary axis output: %+v", out.Files)
		}
	}
	// The composition template's {{INSERT:di-provide}} must not have been
	// parsed at all (it would error, since INSERT is not a template func) —
	// reaching this line without an error from RenderAxis already proves
	// the skip happened before parsing, not just after.
}

func TestRenderAxis_SkipsContribSubtree(t *testing.T) {
	fsys := os.DirFS("testdata")
	out, err := RenderAxis(fsys, "db", "demo-db", BuildContext{})
	if err != nil {
		t.Fatalf("RenderAxis error: %v", err)
	}
	for _, f := range out.Fragments {
		if f.Name == "di-import" {
			t.Fatalf("contrib/ fragment leaked into RenderAxis's ordinary fragment output: %+v", out.Fragments)
		}
	}
}

func TestRenderAxis_MissingAxisValue_Errors(t *testing.T) {
	fsys := os.DirFS("testdata")
	if _, err := RenderAxis(fsys, "framework", "does-not-exist", BuildContext{}); err == nil {
		t.Fatalf("expected error for missing axis directory")
	}
}
