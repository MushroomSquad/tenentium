package engine

import (
	"fmt"
	"io/fs"
	"path"
)

// SharedTemplateFiles holds universal shared-file templates (pyproject.toml,
// docker-compose.yml, .env.example, README.md) with {{INSERT:name}}
// markers. Populated by Task 17.
var SharedTemplateFiles = map[string]string{}

// CompositionTemplateFiles holds, per framework, that framework's
// composition-root file templates with {{INSERT:name}} markers.
// Populated lazily via RegisterCompositionTemplate — never a package-level
// panic on a missing embedded path.
var CompositionTemplateFiles = map[string]map[string]string{}

// RegisterCompositionTemplate reads embeddedPath from templatesFS and
// stores it under CompositionTemplateFiles[framework][filename]. Returns
// an error (never panics) if embeddedPath does not exist — call this from
// an explicit, testable init function per framework (Task 18+), not from
// a bare package-level var initializer.
func RegisterCompositionTemplate(templatesFS fs.FS, framework, filename, embeddedPath string) error {
	data, err := fs.ReadFile(templatesFS, embeddedPath)
	if err != nil {
		return fmt.Errorf("composition template %s for framework %q not found at %s: %w", filename, framework, embeddedPath, err)
	}
	if CompositionTemplateFiles[framework] == nil {
		CompositionTemplateFiles[framework] = map[string]string{}
	}
	CompositionTemplateFiles[framework][filename] = string(data)
	return nil
}

// CollectAxisContribution renders axis/value's ordinary content via
// RenderAxis, then additionally collects, for each declared protocol:
// contrib/<protocol>/ as fragments, and protocol/<protocol>/ as ordinary
// output files (with that prefix stripped). Both are optional per
// protocol — a missing directory is not an error.
func CollectAxisContribution(templatesFS fs.FS, axis, value string, bc BuildContext, protocols []string) (AxisOutput, []RenderedFragment, error) {
	out, err := RenderAxis(templatesFS, axis, value, bc)
	if err != nil {
		return AxisOutput{}, nil, err
	}

	var compositionFragments []RenderedFragment
	for _, protocol := range protocols {
		contribRoot := path.Join(axis, value, "contrib", protocol)
		if _, statErr := fs.Stat(templatesFS, contribRoot); statErr == nil {
			contribOut, err := renderTree(templatesFS, contribRoot, bc, nil, nil)
			if err != nil {
				return AxisOutput{}, nil, fmt.Errorf("rendering %s: %w", contribRoot, err)
			}
			// Everything under contrib/<protocol>/ is a fragment by
			// convention (filenames still use the fragment.<marker>
			// prefix for readability, but this loop does not require it).
			compositionFragments = append(compositionFragments, contribOut.Fragments...)
			for _, f := range contribOut.Files {
				compositionFragments = append(compositionFragments, RenderedFragment{Name: fragmentNameFromFile(f.RelPath), Content: f.Content})
			}
		}

		protocolRoot := path.Join(axis, value, "protocol", protocol)
		if _, statErr := fs.Stat(templatesFS, protocolRoot); statErr == nil {
			protocolOut, err := renderTree(templatesFS, protocolRoot, bc, nil, nil)
			if err != nil {
				return AxisOutput{}, nil, fmt.Errorf("rendering %s: %w", protocolRoot, err)
			}
			out.Files = append(out.Files, protocolOut.Files...)
			// A protocol-scoped tree may itself contain fragment.*.tmpl files
			// (e.g. tenancy's TenancyProvider's own di-import/di-provide,
			// which live alongside the router under protocol/fastapi-router/
			// rather than under contrib/dishka/, since Provider is only
			// meaningful where that protocol's routing exists — see Task 21).
			// renderTree already classifies these the same way it classifies
			// everything else (fragment. prefix), so this is not a special
			// case, just routing its output to the same place contrib/'s is.
			compositionFragments = append(compositionFragments, protocolOut.Fragments...)
		}
	}
	return out, compositionFragments, nil
}

func fragmentNameFromFile(relPath string) string {
	base := path.Base(relPath)
	return base // contrib/ files are expected to be named fragment.<marker>.<ext>; renderTree already stripped the "fragment." prefix and extension for files matching that convention, so this is only reached for a misnamed contrib file — surfaced as a marker name equal to the raw filename, which will fail Assemble's unknown-marker check loudly rather than silently.
}
