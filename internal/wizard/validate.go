package wizard

import (
	"fmt"
	"regexp"
)

var identifierPattern = regexp.MustCompile(`^_*[a-z][a-z0-9_]*$`)

// pythonKeywords are the hard reserved words of the Python grammar. An
// identifier here becomes a package/module name in the generated tree
// (src/<entity>/..., src/<entity>/application/<use_case>/...), so a
// reserved word produces `from src.class.infrastructure.provider import
// ...` — a SyntaxError in an otherwise "successfully" generated project.
// Soft keywords (match, case, type, _) are deliberately absent: they are
// legal identifiers in real Python and must stay usable here.
var pythonKeywords = map[string]bool{
	"and": true, "as": true, "assert": true, "async": true, "await": true,
	"break": true, "class": true, "continue": true, "def": true, "del": true,
	"elif": true, "else": true, "except": true, "finally": true, "for": true,
	"from": true, "global": true, "if": true, "import": true, "in": true,
	"is": true, "lambda": true, "nonlocal": true, "not": true, "or": true,
	"pass": true, "raise": true, "return": true, "try": true, "while": true,
	"with": true, "yield": true, "False": true, "None": true, "True": true,
}

func ValidateIdentifier(name string) error {
	if !identifierPattern.MatchString(name) {
		return fmt.Errorf("%q must be a lowercase snake_case identifier (letters, digits, underscores; must start with a letter, optionally preceded by underscores)", name)
	}
	if pythonKeywords[name] {
		return fmt.Errorf("%q is a Python reserved word and cannot be used as a module name", name)
	}
	return nil
}
