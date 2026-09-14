package engine

import (
	"bytes"
	"fmt"
	"io/fs"
	"path"
	"strings"
	"text/template"
)

type RenderedFile struct {
	RelPath string
	Content []byte
}

type RenderedFragment struct {
	Name    string
	Content []byte
}

type AxisOutput struct {
	Files     []RenderedFile
	Fragments []RenderedFragment
}

// renderPath executes `rel` itself as a text/template, then strips ".tmpl".
func renderPath(rel string, data any) (string, error) {
	tmpl, err := template.New("path").Parse(rel)
	if err != nil {
		return "", fmt.Errorf("parsing path template %q: %w", rel, err)
	}
	var buf bytes.Buffer
	if err := tmpl.Execute(&buf, data); err != nil {
		return "", fmt.Errorf("executing path template %q: %w", rel, err)
	}
	return strings.TrimSuffix(buf.String(), ".tmpl"), nil
}

// renderTree walks `root` inside templatesFS, skipping any top-level
// child of `root` whose name is in skipTopLevel, and classifies every
// remaining file as a fragment (basename starts with "fragment.") or an
// ordinary output file. `.gitkeep` files are skipped entirely (they exist
// only so an otherwise-empty axis directory survives in git).
func renderTree(templatesFS fs.FS, root string, bc BuildContext, funcs template.FuncMap, skipTopLevel []string) (AxisOutput, error) {
	var out AxisOutput
	entries, err := fs.ReadDir(templatesFS, root)
	if err != nil {
		return AxisOutput{}, fmt.Errorf("reading %s: %w", root, err)
	}

	skip := map[string]bool{}
	for _, s := range skipTopLevel {
		skip[s] = true
	}

	for _, entry := range entries {
		if entry.IsDir() && skip[entry.Name()] {
			continue
		}
		childRoot := path.Join(root, entry.Name())
		err := fs.WalkDir(templatesFS, childRoot, func(p string, d fs.DirEntry, err error) error {
			if err != nil || d.IsDir() {
				return err
			}
			if d.Name() == ".gitkeep" {
				return nil
			}
			rel := strings.TrimPrefix(strings.TrimPrefix(p, root), "/")

			raw, err := fs.ReadFile(templatesFS, p)
			if err != nil {
				return fmt.Errorf("reading %s: %w", p, err)
			}
			tmpl, err := template.New(p).Funcs(funcs).Parse(string(raw))
			if err != nil {
				return fmt.Errorf("parsing template %s: %w", p, err)
			}
			var buf bytes.Buffer
			if err := tmpl.Execute(&buf, bc); err != nil {
				return fmt.Errorf("executing template %s: %w", p, err)
			}

			outPath, err := renderPath(rel, bc)
			if err != nil {
				return err
			}
			base := path.Base(outPath)
			if strings.HasPrefix(base, "fragment.") {
				name := strings.SplitN(strings.TrimPrefix(base, "fragment."), ".", 2)[0]
				out.Fragments = append(out.Fragments, RenderedFragment{Name: name, Content: buf.Bytes()})
			} else {
				out.Files = append(out.Files, RenderedFile{RelPath: outPath, Content: buf.Bytes()})
			}
			return nil
		})
		if err != nil {
			return AxisOutput{}, err
		}
	}
	return out, nil
}

func RenderAxis(templatesFS fs.FS, axis, value string, bc BuildContext) (AxisOutput, error) {
	root := path.Join(axis, value)
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return AxisOutput{}, fmt.Errorf("axis %s/%s not found: %w", axis, value, err)
	}
	return renderTree(templatesFS, root, bc, nil, []string{"contrib", "protocol", "composition", "entity-inbound"})
}
