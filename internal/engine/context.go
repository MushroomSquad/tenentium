package engine

type BuildContext struct {
	ProjectName    string
	Framework      string
	DB             string
	Layout         string
	AuthAdapter    string
	SecretsAdapter string
	Tenancy        bool
	Temporal       bool
	Entities       []string
}

type AxisSelection struct {
	Axis  string
	Value string
}

func (bc BuildContext) ActiveAxes() []AxisSelection {
	tenancy, temporal := "off", "off"
	if bc.Tenancy {
		tenancy = "on"
	}
	if bc.Temporal {
		temporal = "on"
	}
	return []AxisSelection{
		{Axis: "core", Value: "default"},
		{Axis: "framework", Value: bc.Framework},
		{Axis: "db", Value: bc.DB},
		{Axis: "auth", Value: bc.AuthAdapter},
		{Axis: "secrets", Value: bc.SecretsAdapter},
		{Axis: "tenancy", Value: tenancy},
		{Axis: "temporal", Value: temporal},
	}
}
