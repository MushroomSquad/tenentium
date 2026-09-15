package wizard

import "testing"

func TestValidateIdentifier_Valid(t *testing.T) {
	// "match" is a Python *soft* keyword — legal as a module name — and must
	// not be rejected by the reserved-word blocklist.
	for _, name := range []string{"team", "billing_plan", "audit_log_v2", "_leading_underscore", "match", "case", "type"} {
		if err := ValidateIdentifier(name); err != nil {
			t.Errorf("ValidateIdentifier(%q) = %v, want nil", name, err)
		}
	}
}

func TestValidateIdentifier_Invalid(t *testing.T) {
	// "class"/"import"/"from"/"None" are Python reserved words: they satisfy
	// the snake_case pattern but would render an unimportable module path.
	for _, name := range []string{"Team", "billing-plan", "2fast", "", "has space", "class", "import", "from", "lambda"} {
		if err := ValidateIdentifier(name); err == nil {
			t.Errorf("ValidateIdentifier(%q) = nil, want error", name)
		}
	}
}
