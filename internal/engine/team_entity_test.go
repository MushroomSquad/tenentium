package engine

import (
	"strings"
	"testing"

	"projectgen/internal/engine/layout"
	"projectgen/templates"
)

// TestRenderEntity_Team_ModpathRewritesAllCrossLayerImports renders the real
// "team" demo entity's domain+application layer under a DIFFERENT target
// entity name ("squad") to prove every "from src.team.<layer>.<dotted>"
// import was actually rewritten via {{modpath}} rather than left as a
// literal string — a literal import would still read "src.team.*" in the
// rendered output regardless of the target entity name, since Go's
// text/template only substitutes {{...}} actions, never plain text.
func TestRenderEntity_Team_ModpathRewritesAllCrossLayerImports(t *testing.T) {
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	bc := BuildContext{Framework: "fastapi", Tenancy: true, AuthAdapter: "authentik"}
	files, _, err := RenderEntityNamed(templates.FS, "team", "squad", "", bc, resolver)
	if err != nil {
		t.Fatalf("RenderEntityNamed(team) error: %v", err)
	}
	if len(files) == 0 {
		t.Fatalf("expected team's domain+application files to render, got none")
	}
	for _, f := range files {
		content := string(f.Content)
		if strings.Contains(content, "src.team.") {
			t.Errorf("%s: literal src.team import survived modpath rewrite: %q", f.RelPath, content)
		}
		if strings.HasPrefix(f.RelPath, "src.squad") || strings.Contains(content, "src.squad") {
			continue
		}
	}
	// TenantContext/TenantRole/TenantRolePolicy import from shared_kernel stay
	// literal per Step 4 of the brief (shared_kernel is not layout-relocated).
	found := false
	for _, f := range files {
		if strings.Contains(string(f.Content), "from src.shared_kernel.value_object import") {
			found = true
		}
	}
	if !found {
		t.Errorf("expected at least one file to literally import from src.shared_kernel.value_object")
	}
}

// TestRenderFrameworkEntity_Team_ModpathRewritesInfrastructureImports is the
// infrastructure-layer (FastAPI/Authentik) counterpart of the test above,
// plus a check that DomainError's replacement TeamMember/etc never depend
// on the entity being literally named "team".
func TestRenderFrameworkEntity_Team_ModpathRewritesInfrastructureImports(t *testing.T) {
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	bc := BuildContext{Framework: "fastapi", Tenancy: true, AuthAdapter: "authentik"}
	files, frags, err := RenderFrameworkEntityNamed(templates.FS, "fastapi", "team", "squad", "", bc, resolver)
	if err != nil {
		t.Fatalf("RenderFrameworkEntityNamed(team) error: %v", err)
	}
	if len(files) == 0 {
		t.Fatalf("expected team's infrastructure files to render, got none")
	}
	for _, f := range files {
		if strings.Contains(string(f.Content), "src.team.") {
			t.Errorf("%s: literal src.team import survived modpath rewrite", f.RelPath)
		}
	}
	wantFragments := map[string]string{
		"di-import":     "SquadProvider",
		"di-provide":    "SquadProvider",
		"route-import":  "squad_router",
		"route-include": "squad_router",
	}
	gotFragments := map[string]string{}
	for _, frag := range frags {
		gotFragments[frag.Name] = string(frag.Content)
	}
	for name, want := range wantFragments {
		got, ok := gotFragments[name]
		if !ok {
			t.Errorf("missing fragment %q", name)
			continue
		}
		if !strings.Contains(got, want) {
			t.Errorf("fragment %q = %q, want to contain %q", name, got, want)
		}
	}
}

// TestRenderEntity_Scaffold_UsesCorrectDomainErrorImport guards against the
// prior revision's regression: the generic _scaffold's domain exceptions
// template must import DomainError from src.shared_kernel.exceptions, never
// src.shared.exceptions (which only ever held InfrastructureError).
func TestRenderEntity_Scaffold_UsesCorrectDomainErrorImport(t *testing.T) {
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, _, err := RenderEntityNamed(templates.FS, "_scaffold", "widget", "", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderEntityNamed(_scaffold) error: %v", err)
	}
	paths := map[string]string{}
	for _, f := range files {
		paths[f.RelPath] = string(f.Content)
	}
	exceptions, ok := paths["src/widget/domain/exceptions.py"]
	if !ok {
		t.Fatalf("missing src/widget/domain/exceptions.py, got %+v", paths)
	}
	if !strings.Contains(exceptions, "from src.shared_kernel.exceptions import DomainError") {
		t.Errorf("exceptions.py = %q, want DomainError imported from src.shared_kernel.exceptions", exceptions)
	}
	if strings.Contains(exceptions, "from src.shared.exceptions import") {
		t.Errorf("exceptions.py incorrectly imports from src.shared.exceptions: %q", exceptions)
	}
	if !strings.Contains(exceptions, "class WidgetError(DomainError):") {
		t.Errorf("exceptions.py missing WidgetError class: %q", exceptions)
	}
	if _, ok := paths["src/widget/domain/policies.py"]; !ok {
		t.Errorf("missing src/widget/domain/policies.py, got %+v", paths)
	}
}

// TestRenderFrameworkEntity_Scaffold_ProviderAndFragments verifies the
// FastAPI _scaffold provider template and its di-import/di-provide
// fragments, without which add-entity's regeneration step would never
// register a freshly-scaffolded entity's Provider (spec §15.4).
func TestRenderFrameworkEntity_Scaffold_ProviderAndFragments(t *testing.T) {
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, frags, err := RenderFrameworkEntityNamed(templates.FS, "fastapi", "_scaffold", "widget", "", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderFrameworkEntityNamed(_scaffold) error: %v", err)
	}
	if len(files) != 1 || files[0].RelPath != "src/widget/infrastructure/provider.py" {
		t.Fatalf("Files = %+v", files)
	}
	if !strings.Contains(string(files[0].Content), "class WidgetProvider(Provider):") {
		t.Errorf("provider.py = %q, want WidgetProvider", files[0].Content)
	}
	gotFragments := map[string]string{}
	for _, frag := range frags {
		gotFragments[frag.Name] = string(frag.Content)
	}
	if !strings.Contains(gotFragments["di-import"], "WidgetProvider") {
		t.Errorf("di-import fragment = %q, want WidgetProvider", gotFragments["di-import"])
	}
	if !strings.Contains(gotFragments["di-provide"], "WidgetProvider") {
		t.Errorf("di-provide fragment = %q, want WidgetProvider", gotFragments["di-provide"])
	}
}

// TestRenderEntity_UseCaseScaffold_UsesAuthContextNotTenantContext is the
// application-layer half of Step 8's regression coverage: the vertical-slice
// use-case scaffold reachable via `add-entity --use-case` on ANY project
// (tenant or not) must stay adapter-agnostic via core's AuthContext
// Protocol, never tenancy/on's concrete TenantContext.
func TestRenderEntity_UseCaseScaffold_UsesAuthContextNotTenantContext(t *testing.T) {
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, _, err := RenderEntityNamed(templates.FS, "_use_case_scaffold", "billing", "create_invoice", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderEntityNamed(_use_case_scaffold) error: %v", err)
	}
	paths := map[string]string{}
	for _, f := range files {
		paths[f.RelPath] = string(f.Content)
	}
	dto, ok := paths["src/billing/application/create_invoice/dto.py"]
	if !ok {
		t.Fatalf("missing dto.py, got %+v", paths)
	}
	if !strings.Contains(dto, "from src.shared.auth_context import AuthContext") {
		t.Errorf("dto.py = %q, want AuthContext import", dto)
	}
	if strings.Contains(dto, "TenantContext") {
		t.Errorf("dto.py must never mention TenantContext: %q", dto)
	}
	if !strings.Contains(dto, "class CreateInvoiceInputDTO") || !strings.Contains(dto, "class CreateInvoiceOutputDTO") {
		t.Errorf("dto.py missing expected classes: %q", dto)
	}

	useCase, ok := paths["src/billing/application/create_invoice/use_case.py"]
	if !ok {
		t.Fatalf("missing use_case.py, got %+v", paths)
	}
	// Exercises Task 8's path-templating fix with real content: the leaf
	// directory ({{.UseCaseName}}) must resolve to "create_invoice", and the
	// self-referencing modpath dotted-path concatenation
	// (printf "%s.dto" .UseCaseName) must render as "create_invoice.dto"
	// with no stray space.
	if !strings.Contains(useCase, "from src.billing.application.create_invoice.dto import (") {
		t.Errorf("use_case.py = %q, want an import from src.billing.application.create_invoice.dto", useCase)
	}
	if strings.Contains(useCase, "TenantContext") {
		t.Errorf("use_case.py must never mention TenantContext: %q", useCase)
	}
}

// TestRenderFrameworkEntity_UseCaseScaffold_RouteUsesAuthContext is the
// infrastructure-layer half: the FastAPI route scaffold must depend on
// authenticate_request/AuthContext only, matching both auth/authentik and
// auth/self-hosted's identical module path (Task 22 Steps 2-3).
func TestRenderFrameworkEntity_UseCaseScaffold_RouteUsesAuthContext(t *testing.T) {
	resolver := layout.FeatureFirstResolver{SrcRoot: "src"}
	files, _, err := RenderFrameworkEntityNamed(templates.FS, "fastapi", "_use_case_scaffold", "billing", "create_invoice", BuildContext{}, resolver)
	if err != nil {
		t.Fatalf("RenderFrameworkEntityNamed(_use_case_scaffold) error: %v", err)
	}
	paths := map[string]string{}
	for _, f := range files {
		paths[f.RelPath] = string(f.Content)
	}
	route, ok := paths["src/billing/infrastructure/create_invoice/route.py"]
	if !ok {
		t.Fatalf("missing route.py, got %+v", paths)
	}
	if !strings.Contains(route, "from src.shared.auth_context import AuthContext") {
		t.Errorf("route.py = %q, want AuthContext import", route)
	}
	if !strings.Contains(route, "from src.shared.auth.http.dependencies import authenticate_request") {
		t.Errorf("route.py = %q, want authenticate_request import", route)
	}
	if strings.Contains(route, "TenantContext") {
		t.Errorf("route.py must never mention TenantContext: %q", route)
	}
	if !strings.Contains(route, "from src.billing.application.create_invoice.use_case import CreateInvoiceUseCase") {
		t.Errorf("route.py = %q, want a modpath-rendered use_case import", route)
	}
}
