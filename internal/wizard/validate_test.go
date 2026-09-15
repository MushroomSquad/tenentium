package wizard

import "testing"

func TestValidateIdentifier_Valid(t *testing.T) {
	for _, name := range []string{"team", "billing_plan", "audit_log_v2", "_leading_underscore"} {
		if err := ValidateIdentifier(name); err != nil {
			t.Errorf("ValidateIdentifier(%q) = %v, want nil", name, err)
		}
	}
}

func TestValidateIdentifier_Invalid(t *testing.T) {
	for _, name := range []string{"Team", "billing-plan", "2fast", "", "has space"} {
		if err := ValidateIdentifier(name); err == nil {
			t.Errorf("ValidateIdentifier(%q) = nil, want error", name)
		}
	}
}
