package engine

import "testing"

func TestActiveAxes_IncludesCoreAndAllAxes(t *testing.T) {
	bc := BuildContext{
		Framework: "fastapi", DB: "sqlalchemy-postgres",
		AuthAdapter: "authentik", SecretsAdapter: "openbao",
		Tenancy: true, Temporal: false,
	}
	want := map[string]string{
		"core": "default", "framework": "fastapi", "db": "sqlalchemy-postgres",
		"auth": "authentik", "secrets": "openbao", "tenancy": "on", "temporal": "off",
	}
	axes := bc.ActiveAxes()
	if len(axes) != len(want) {
		t.Fatalf("got %d axes, want %d: %+v", len(axes), len(want), axes)
	}
	for _, a := range axes {
		if want[a.Axis] != a.Value {
			t.Errorf("axis %q = %q, want %q", a.Axis, a.Value, want[a.Axis])
		}
	}
}

func TestActiveAxes_TenancyOffTemporalOn(t *testing.T) {
	bc := BuildContext{Tenancy: false, Temporal: true}
	found := map[string]string{}
	for _, a := range bc.ActiveAxes() {
		found[a.Axis] = a.Value
	}
	if found["tenancy"] != "off" || found["temporal"] != "on" {
		t.Errorf("got tenancy=%q temporal=%q", found["tenancy"], found["temporal"])
	}
}
