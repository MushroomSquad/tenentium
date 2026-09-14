package layout

import "testing"

func TestFeatureFirstResolver_Resolve(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	if got, want := r.Resolve("team", "domain", "team_member.py"), "src/team/domain/team_member.py"; got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestLayerFirstResolver_Resolve(t *testing.T) {
	r := LayerFirstResolver{SrcRoot: "src"}
	if got, want := r.Resolve("team", "domain", "team_member.py"), "src/domain/team/team_member.py"; got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestResolve_PreservesNestedFilenamePaths(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	got := r.Resolve("team", "infrastructure", "adapters/inbound/http/invite_team_member/route.py")
	want := "src/team/infrastructure/adapters/inbound/http/invite_team_member/route.py"
	if got != want {
		t.Errorf("Resolve() = %q, want %q", got, want)
	}
}

func TestFeatureFirstResolver_ModulePath(t *testing.T) {
	r := FeatureFirstResolver{SrcRoot: "src"}
	if got, want := r.ModulePath("team", "application", "list_team_members.use_case"), "src.team.application.list_team_members.use_case"; got != want {
		t.Errorf("ModulePath() = %q, want %q", got, want)
	}
}

func TestLayerFirstResolver_ModulePath(t *testing.T) {
	r := LayerFirstResolver{SrcRoot: "src"}
	if got, want := r.ModulePath("team", "application", "list_team_members.use_case"), "src.application.team.list_team_members.use_case"; got != want {
		t.Errorf("ModulePath() = %q, want %q", got, want)
	}
}

func TestFor_KnownAndUnknownLayouts(t *testing.T) {
	if _, err := For("feature-first", "src"); err != nil {
		t.Errorf("For(feature-first) error: %v", err)
	}
	if _, err := For("layer-first", "src"); err != nil {
		t.Errorf("For(layer-first) error: %v", err)
	}
	if _, err := For("bogus", "src"); err == nil {
		t.Errorf("expected error for unknown layout")
	}
}
