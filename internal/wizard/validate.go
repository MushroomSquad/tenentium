package wizard

import (
	"fmt"
	"regexp"
)

var identifierPattern = regexp.MustCompile(`^_*[a-z][a-z0-9_]*$`)

func ValidateIdentifier(name string) error {
	if !identifierPattern.MatchString(name) {
		return fmt.Errorf("%q must be a lowercase snake_case identifier (letters, digits, underscores; must start with a letter, optionally preceded by underscores)", name)
	}
	return nil
}
