package engine

import (
	"bytes"
	"fmt"
	"regexp"
	"strings"
	"text/template"
)

var insertMarkerPattern = regexp.MustCompile(`\{\{INSERT:([a-zA-Z0-9_-]+)\}\}`)

// Assemble merges fragmentsByName into the {{INSERT:name}} markers found in
// templates, then renders each resulting string as a text/template against
// data. Composition-root file paths (the templates map's keys) are
// themselves templated via renderPath, exactly as renderTree does for
// ordinary file paths — this is one mechanism, not two. A fragment name
// with no matching marker in any template is a build-time error: a marker
// with zero contributions is fine (it renders as an empty string in place),
// but a contribution nobody asked for indicates a typo or a stale fragment
// name, and was a real historical defect when silently ignored.
func Assemble(fragmentsByName map[string][]RenderedFragment, templates map[string]string, data any) (map[string][]byte, error) {
	knownMarkers := map[string]bool{}
	for _, tmpl := range templates {
		for _, m := range insertMarkerPattern.FindAllStringSubmatch(tmpl, -1) {
			knownMarkers[m[1]] = true
		}
	}
	for name := range fragmentsByName {
		if !knownMarkers[name] {
			return nil, fmt.Errorf("fragment name %q has no matching {{INSERT:%s}} marker in any assembled template", name, name)
		}
	}

	result := make(map[string][]byte, len(templates))
	for filePath, tmpl := range templates {
		content := insertMarkerPattern.ReplaceAllStringFunc(tmpl, func(marker string) string {
			name := insertMarkerPattern.FindStringSubmatch(marker)[1]
			frags := fragmentsByName[name]
			parts := make([]string, len(frags))
			for i, f := range frags {
				parts[i] = string(f.Content)
			}
			return strings.Join(parts, "\n")
		})

		t, err := template.New(filePath).Parse(content)
		if err != nil {
			return nil, fmt.Errorf("parsing assembled template %s: %w", filePath, err)
		}
		var buf bytes.Buffer
		if err := t.Execute(&buf, data); err != nil {
			return nil, fmt.Errorf("executing assembled template %s: %w", filePath, err)
		}

		renderedPath, err := renderPath(filePath+".tmpl", data) // reuse renderPath's ".tmpl" strip convention
		if err != nil {
			return nil, fmt.Errorf("templating assembled file path %q: %w", filePath, err)
		}
		result[renderedPath] = buf.Bytes()
	}
	return result, nil
}
