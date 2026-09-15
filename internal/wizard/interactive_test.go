package wizard

import "testing"

type scriptedPrompter struct {
	texts, strings []string
	bools          []bool
	ti, si, bi     int
}

func (p *scriptedPrompter) AskText(prompt string) (string, error) {
	v := p.texts[p.ti]
	p.ti++
	return v, nil
}
func (p *scriptedPrompter) AskString(prompt string, options []string) (string, error) {
	v := p.strings[p.si]
	p.si++
	return v, nil
}
func (p *scriptedPrompter) AskBool(prompt string) (bool, error) {
	v := p.bools[p.bi]
	p.bi++
	return v, nil
}

func TestRunInteractive_MultitenantFastAPI(t *testing.T) {
	p := &scriptedPrompter{
		texts: []string{"acme", "./acme"},
		// tenancy=true, temporal=false, include-team=true — note auth/db/secrets
		// are NOT asked once tenancy=true locks them (spec §10/§15.1: an invalid
		// combination must be unselectable, not rejected after the fact).
		bools:   []bool{true, false, true},
		strings: []string{"fastapi", "feature-first"},
	}
	bc, target, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if bc.ProjectName != "acme" || target != "./acme" || !bc.Tenancy || bc.Framework != "fastapi" {
		t.Errorf("unexpected: bc=%+v target=%q", bc, target)
	}
	if bc.AuthAdapter != "authentik" || bc.DB != "sqlalchemy-postgres" || bc.SecretsAdapter != "openbao" {
		t.Errorf("tenancy=true should have locked auth/db/secrets, got %+v", bc)
	}
	if len(bc.Entities) != 1 || bc.Entities[0] != "team" {
		t.Errorf("Entities = %v, want [team]", bc.Entities)
	}
}

func TestRunInteractive_DjangoNeverAsksTenancy(t *testing.T) {
	// django's ValidDBs contain no sqlalchemy-* option, so it can never be
	// multitenant in this revision — the tenancy question must not even be
	// asked (spec §10), and auth/secrets are locked to self-hosted/none.
	p := &scriptedPrompter{
		texts:   []string{"acme", "./acme"},
		bools:   []bool{false}, // temporal only — no tenancy bool consumed
		strings: []string{"django", "django-orm-postgres", "feature-first"},
	}
	bc, _, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if bc.Tenancy {
		t.Errorf("django should never be tenant, got Tenancy=true")
	}
	if bc.DB != "django-orm-postgres" || bc.Layout != "feature-first" {
		t.Errorf("unexpected BuildContext: %+v", bc)
	}
	if bc.AuthAdapter != "self-hosted" || bc.SecretsAdapter != "none" {
		t.Errorf("expected locked self-hosted/none, got %+v", bc)
	}
}

func TestRunInteractive_TeamQuestionSuppressedWhenIneligible(t *testing.T) {
	// fastapi supports tenancy, but the user answers "no" — team must not
	// even be asked about (spec §10), not asked-then-rejected.
	p := &scriptedPrompter{
		texts:   []string{"acme", "./acme"},
		bools:   []bool{false, false}, // tenancy=false, temporal=false — no third bool for "include team"
		strings: []string{"fastapi", "sqlalchemy-postgres", "feature-first"},
	}
	bc, _, err := RunInteractive(p)
	if err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if len(bc.Entities) != 0 {
		t.Errorf("Entities = %v, want none (team is tenancy-only)", bc.Entities)
	}
	if bc.AuthAdapter != "self-hosted" || bc.SecretsAdapter != "none" {
		t.Errorf("expected locked self-hosted/none, got %+v", bc)
	}
}

func TestImplementedFrameworkOptions_ExcludesUnimplementedFrameworks(t *testing.T) {
	// django and robyn are described by the compatibility matrix but have no
	// template subtree in this revision — offering them in the wizard is a
	// prompt whose every answer ends in a render failure.
	options := implementedFrameworkOptions()
	for _, want := range []string{"fastapi", "flask", "litestar"} {
		if !containsStr(options, want) {
			t.Errorf("framework options %v should offer %q", options, want)
		}
	}
	for _, unwanted := range []string{"django", "robyn"} {
		if containsStr(options, unwanted) {
			t.Errorf("framework options %v must not offer unimplemented framework %q", options, unwanted)
		}
	}
}

// recordingPrompter captures the options each AskString question offered, so
// the wizard's real question flow (not just the helper) can be asserted on.
type recordingPrompter struct {
	scriptedPrompter
	stringOptions [][]string
}

func (p *recordingPrompter) AskString(prompt string, options []string) (string, error) {
	p.stringOptions = append(p.stringOptions, options)
	return p.scriptedPrompter.AskString(prompt, options)
}

func TestRunInteractive_NeverOffersUnimplementedFrameworks(t *testing.T) {
	p := &recordingPrompter{scriptedPrompter: scriptedPrompter{
		texts:   []string{"acme", "./acme"},
		bools:   []bool{false, false}, // tenancy=false, temporal=false
		strings: []string{"fastapi", "sqlalchemy-postgres", "feature-first"},
	}}
	if _, _, err := RunInteractive(p); err != nil {
		t.Fatalf("RunInteractive error: %v", err)
	}
	if len(p.stringOptions) == 0 {
		t.Fatalf("expected the framework question to have been asked")
	}
	offered := p.stringOptions[0] // the framework question is asked first
	for _, unwanted := range []string{"django", "robyn"} {
		if containsStr(offered, unwanted) {
			t.Errorf("wizard offered unimplemented framework %q (options: %v)", unwanted, offered)
		}
	}
}

func TestRunInteractive_InvalidProjectName_Errors(t *testing.T) {
	p := &scriptedPrompter{texts: []string{"Not Valid", "./x"}}
	if _, _, err := RunInteractive(p); err == nil {
		t.Fatalf("expected error for invalid project name")
	}
}
