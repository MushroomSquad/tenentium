package engine

import (
	"bytes"
	"fmt"
	"io/fs"
	"path"
	"strings"
	"text/template"

	"projectgen/internal/engine/layout"
)

type entityTemplateData struct {
	BuildContext
	EntityName       string
	EntityClassName  string
	UseCaseName      string
	UseCaseClassName string
}

func toPascalCase(name string) string {
	parts := strings.FieldsFunc(name, func(r rune) bool { return r == '_' || r == '-' })
	var b strings.Builder
	for _, p := range parts {
		if p == "" {
			continue
		}
		b.WriteString(strings.ToUpper(p[:1]) + p[1:])
	}
	return b.String()
}

func modpathFunc(resolver layout.PathResolver) func(entity, layer, dotted string) string {
	return func(entity, layer, dotted string) string {
		return resolver.ModulePath(entity, layer, dotted)
	}
}

func renderEntityTree(templatesFS fs.FS, root, entityName, useCaseName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	if _, err := fs.Stat(templatesFS, root); err != nil {
		return nil, nil, fmt.Errorf("entity template root %s not found: %w", root, err)
	}

	data := entityTemplateData{
		BuildContext: bc, EntityName: entityName, EntityClassName: toPascalCase(entityName),
		UseCaseName: useCaseName, UseCaseClassName: toPascalCase(useCaseName),
	}
	funcs := template.FuncMap{"modpath": modpathFunc(resolver)}

	var files []RenderedFile
	var fragments []RenderedFragment

	err := fs.WalkDir(templatesFS, root, func(p string, d fs.DirEntry, err error) error {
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
		if err := tmpl.Execute(&buf, data); err != nil {
			return fmt.Errorf("executing template %s: %w", p, err)
		}

		renderedRel, err := renderPath(rel, data)
		if err != nil {
			return err
		}
		base := path.Base(renderedRel)
		if strings.HasPrefix(base, "fragment.") {
			name := strings.SplitN(strings.TrimPrefix(base, "fragment."), ".", 2)[0]
			fragments = append(fragments, RenderedFragment{Name: name, Content: buf.Bytes()})
			return nil
		}

		parts := strings.SplitN(renderedRel, "/", 2)
		if len(parts) != 2 {
			return fmt.Errorf("entity template %s must be nested under a layer directory", p)
		}
		layer, filename := parts[0], parts[1]
		files = append(files, RenderedFile{RelPath: resolver.Resolve(entityName, layer, filename), Content: buf.Bytes()})
		return nil
	})
	if err != nil {
		return nil, nil, err
	}
	return files, fragments, nil
}

func RenderEntityNamed(templatesFS fs.FS, templateDirName, targetEntityName, useCaseName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return renderEntityTree(templatesFS, path.Join("entities", templateDirName), targetEntityName, useCaseName, bc, resolver)
}

func RenderFrameworkEntityNamed(templatesFS fs.FS, framework, templateDirName, targetEntityName, useCaseName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return renderEntityTree(templatesFS, path.Join("framework", framework, "entity-inbound", templateDirName), targetEntityName, useCaseName, bc, resolver)
}

func RenderEntity(templatesFS fs.FS, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return RenderEntityNamed(templatesFS, entityName, entityName, "", bc, resolver)
}

func RenderFrameworkEntity(templatesFS fs.FS, framework, entityName string, bc BuildContext, resolver layout.PathResolver) ([]RenderedFile, []RenderedFragment, error) {
	return RenderFrameworkEntityNamed(templatesFS, framework, entityName, entityName, "", bc, resolver)
}
