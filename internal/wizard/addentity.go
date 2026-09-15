// internal/wizard/addentity.go
package wizard

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"

	"projectgen/internal/compat"
	"projectgen/internal/engine"
	"projectgen/internal/engine/layout"
	"projectgen/internal/manifest"
)

type AddEntityOptions struct {
	Force   bool
	UseCase string
}

func AddEntity(templatesFS fs.FS, projectDir, entityName string, opts AddEntityOptions) error {
	if err := ValidateIdentifier(entityName); err != nil {
		return err
	}
	if opts.UseCase != "" {
		if err := ValidateIdentifier(opts.UseCase); err != nil {
			return err
		}
	}

	manifestPath := filepath.Join(projectDir, ".generator", "manifest.yaml")
	m, err := manifest.Load(manifestPath)
	if err != nil {
		return fmt.Errorf("%s does not look like a project created by this generator: %w", projectDir, err)
	}
	// Fail loudly on a manifest naming a framework this generator doesn't
	// know (hand-edited, or written by an incompatible version): without
	// this, compat.ProtocolsFor below returns no protocols, every axis
	// contributes zero composition fragments, and add-entity silently
	// rewrites providers.py/router.py with every axis provider stripped out
	// — while reporting success.
	if _, ok := compat.Frameworks[m.Framework]; !ok {
		return fmt.Errorf("manifest at %s names unknown framework %q", manifestPath, m.Framework)
	}

	newEntities := append([]string{}, m.Entities...)
	if !containsStr(newEntities, entityName) {
		newEntities = append(newEntities, entityName)
	}
	if err := compat.ValidateEntities(newEntities, m.Tenancy, m.AuthAdapter, m.Framework); err != nil {
		return err
	}

	resolver, err := layout.For(m.Layout, "src")
	if err != nil {
		return err
	}
	bc := engine.BuildContext{
		ProjectName: m.ProjectName, Framework: m.Framework, DB: m.DB, Tenancy: m.Tenancy,
		Layout: m.Layout, AuthAdapter: m.AuthAdapter, SecretsAdapter: m.SecretsAdapter,
		Temporal: m.Temporal, Entities: newEntities,
	}

	// 1. Scaffold the entity's own (non-composition) files, skip-if-exists.
	domainFiles, _, err := engine.RenderEntityNamed(templatesFS, "_scaffold", entityName, "", bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering entity scaffold: %w", err)
	}
	inboundFiles, _, err := engine.RenderFrameworkEntityNamed(templatesFS, m.Framework, "_scaffold", entityName, "", bc, resolver)
	if err != nil {
		return fmt.Errorf("rendering framework entity scaffold: %w", err)
	}
	scaffoldFiles := append(domainFiles, inboundFiles...)
	existingInit, err := existingInitFiles(projectDir)
	if err != nil {
		return fmt.Errorf("scanning existing __init__.py files: %w", err)
	}
	scaffoldFiles = append(scaffoldFiles, engine.DeriveInitFiles(existingInit, scaffoldFiles)...)
	if err := writeScaffoldFiles(projectDir, scaffoldFiles, opts.Force); err != nil {
		return err
	}

	if opts.UseCase != "" {
		ucDomainFiles, _, err := engine.RenderEntityNamed(templatesFS, "_use_case_scaffold", entityName, opts.UseCase, bc, resolver)
		if err != nil {
			return fmt.Errorf("rendering use-case scaffold: %w", err)
		}
		ucInboundFiles, _, err := engine.RenderFrameworkEntityNamed(templatesFS, m.Framework, "_use_case_scaffold", entityName, opts.UseCase, bc, resolver)
		if err != nil {
			return fmt.Errorf("rendering framework use-case scaffold: %w", err)
		}
		ucFiles := append(ucDomainFiles, ucInboundFiles...)
		// Re-scan rather than reuse existingInit from above: Step 1 just
		// wrote src/<entity>/__init__.py (and its layer subdirectories'),
		// so the use-case's own new leaf directories
		// (application/<use_case>/, infrastructure/<use_case>/) need
		// their own __init__.py too, and re-scanning is the simplest way
		// to see what Step 1 actually wrote on disk (writeScaffoldFiles
		// may have skipped some files under --force=false).
		existingInit, err = existingInitFiles(projectDir)
		if err != nil {
			return fmt.Errorf("scanning existing __init__.py files: %w", err)
		}
		ucFiles = append(ucFiles, engine.DeriveInitFiles(existingInit, ucFiles)...)
		if err := writeScaffoldFiles(projectDir, ucFiles, opts.Force); err != nil {
			return err
		}
		// Record the use case BEFORE regenerating, so this same pass renders
		// its route-import/route-include fragments, and so every later
		// add-entity call (which rebuilds the composition root from scratch)
		// replays it instead of dropping its route registration.
		if m.UseCases == nil {
			m.UseCases = map[string][]string{}
		}
		if !containsStr(m.UseCases[entityName], opts.UseCase) {
			m.UseCases[entityName] = append(m.UseCases[entityName], opts.UseCase)
			sort.Strings(m.UseCases[entityName])
		}
	}

	// 2. Regenerate composition-root files, hash-guarded against hand edits.
	if err := regenerateCompositionRoots(templatesFS, projectDir, bc, m); err != nil {
		return err
	}

	if !containsStr(m.Entities, entityName) {
		m.Entities = append(m.Entities, entityName)
		sort.Strings(m.Entities)
	}
	return m.Save(manifestPath)
}

func regenerateCompositionRoots(templatesFS fs.FS, projectDir string, bc engine.BuildContext, m *manifest.Manifest) error {
	// Re-collect every axis's and entity's composition fragments, exactly
	// as engine.Generate does internally, then Assemble against
	// CompositionTemplateFiles[bc.Framework]. This function intentionally
	// duplicates Generate's fragment-collection loop rather than exposing
	// it as a new exported engine function, to keep Generate's contract
	// (produce a brand-new, non-existent directory) separate from
	// add-entity's (patch an existing one file-by-file) — factor the
	// shared loop into an unexported engine helper if the two need to
	// converge further later.
	protocols, err := compat.ProtocolsFor(bc.Framework)
	if err != nil {
		return err
	}
	compositionFragments := map[string][]engine.RenderedFragment{}
	for _, sel := range bc.ActiveAxes() {
		_, compFrags, err := engine.CollectAxisContribution(templatesFS, sel.Axis, sel.Value, bc, protocols)
		if err != nil {
			return err
		}
		for _, f := range compFrags {
			compositionFragments[f.Name] = append(compositionFragments[f.Name], f)
		}
	}
	resolver, _ := layout.For(bc.Layout, "src")
	for _, entityName := range bc.Entities {
		// A freshly-added entity has no templates/entities/<name>/ directory
		// — only templates/entities/_scaffold/ does (spec §15.4). Fall back
		// to rendering _scaffold AS entityName whenever the entity-named
		// template dir doesn't exist, exactly like AddEntity's own scaffold
		// step (below) already does; a shipped entity like "team" keeps
		// using its own template dir.
		templateDir := entityName
		if _, err := fs.Stat(templatesFS, "entities/"+entityName); err != nil {
			templateDir = "_scaffold"
		}
		_, entFrags, err := engine.RenderEntityNamed(templatesFS, templateDir, entityName, "", bc, resolver)
		if err != nil {
			return err
		}
		fwTemplateDir := entityName
		if _, err := fs.Stat(templatesFS, "framework/"+bc.Framework+"/entity-inbound/"+entityName); err != nil {
			fwTemplateDir = "_scaffold"
		}
		_, fwEntFrags, err := engine.RenderFrameworkEntityNamed(templatesFS, bc.Framework, fwTemplateDir, entityName, "", bc, resolver)
		if err != nil {
			return err
		}
		for _, f := range append(entFrags, fwEntFrags...) {
			compositionFragments[f.Name] = append(compositionFragments[f.Name], f)
		}

		// Replay every use case previously added to this entity via
		// `add-entity --use-case`. The composition root is rebuilt from
		// scratch here, so a use case's route-import/route-include fragments
		// have to be re-rendered on every pass or the registration written by
		// an earlier call disappears the next time any entity is added.
		// Ranging a missing key on a nil map is a safe no-op, which is
		// exactly right for a pre-existing manifest, and for frameworks where
		// --use-case is rejected before anything is ever recorded.
		for _, useCase := range m.UseCases[entityName] {
			_, ucEntFrags, err := engine.RenderEntityNamed(templatesFS, "_use_case_scaffold", entityName, useCase, bc, resolver)
			if err != nil {
				return err
			}
			_, ucFwFrags, err := engine.RenderFrameworkEntityNamed(templatesFS, bc.Framework, "_use_case_scaffold", entityName, useCase, bc, resolver)
			if err != nil {
				return err
			}
			for _, f := range append(ucEntFrags, ucFwFrags...) {
				compositionFragments[f.Name] = append(compositionFragments[f.Name], f)
			}
		}
	}

	compRoot, ok := engine.CompositionTemplateFiles[bc.Framework]
	if !ok {
		return nil // no composition-root templates registered for this framework (e.g. Register<Framework>Composition was never called) — nothing to regenerate
	}
	assembled, err := engine.Assemble(compositionFragments, compRoot, bc)
	if err != nil {
		return err
	}

	newHashes := map[string]string{}
	for relPath, content := range assembled {
		full := filepath.Join(projectDir, relPath)
		sum := sha256.Sum256(content)
		newHash := hex.EncodeToString(sum[:])

		existing, readErr := os.ReadFile(full)
		if readErr == nil {
			existingHash := hex.EncodeToString(func() []byte { s := sha256.Sum256(existing); return s[:] }())
			recordedHash := m.CompositionHashes[relPath]
			if recordedHash != "" && existingHash != recordedHash {
				fmt.Printf("  skip (hand-edited): %s — would have added:\n%s\n", relPath, content)
				newHashes[relPath] = recordedHash // preserve the recorded hash for the untouched file
				continue
			}
		}
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			return err
		}
		if err := os.WriteFile(full, content, 0o644); err != nil {
			return err
		}
		newHashes[relPath] = newHash
		fmt.Printf("  updated: %s\n", relPath)
	}
	m.CompositionHashes = newHashes
	return nil
}

// existingInitFiles scans projectDir/src for __init__.py files already on
// disk, keyed by path relative to projectDir (e.g. "src/billing/__init__.py"),
// so engine.DeriveInitFiles can tell an already-generated project's
// existing packages from the ones a freshly-scaffolded entity introduces.
// Only presence is recorded — nil values, since DeriveInitFiles checks
// key existence only.
func existingInitFiles(projectDir string) (map[string][]byte, error) {
	existing := map[string][]byte{}
	srcDir := filepath.Join(projectDir, "src")
	err := filepath.WalkDir(srcDir, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if !d.IsDir() && d.Name() == "__init__.py" {
			rel, relErr := filepath.Rel(projectDir, path)
			if relErr != nil {
				return relErr
			}
			existing[filepath.ToSlash(rel)] = nil
		}
		return nil
	})
	if err != nil {
		if os.IsNotExist(err) {
			return existing, nil
		}
		return nil, err
	}
	return existing, nil
}

func writeScaffoldFiles(projectDir string, files []engine.RenderedFile, force bool) error {
	for _, f := range files {
		full := filepath.Join(projectDir, f.RelPath)
		if _, err := os.Stat(full); err == nil && !force {
			fmt.Printf("  skip (exists): %s\n", f.RelPath)
			continue
		}
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			return err
		}
		if err := os.WriteFile(full, f.Content, 0o644); err != nil {
			return err
		}
		fmt.Printf("  wrote: %s\n", f.RelPath)
	}
	return nil
}

func containsStr(xs []string, x string) bool {
	for _, v := range xs {
		if v == x {
			return true
		}
	}
	return false
}
