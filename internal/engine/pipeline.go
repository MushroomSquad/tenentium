package engine

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"strings"

	"projectgen/internal/compat"
	"projectgen/internal/engine/layout"
	"projectgen/internal/manifest"
)

func Generate(templatesFS fs.FS, bc BuildContext, targetDir string) error {
	if _, err := os.Stat(targetDir); err == nil {
		return fmt.Errorf("target directory %s already exists", targetDir)
	}

	var protocols []string
	if _, isRealFramework := compat.Frameworks[bc.Framework]; isRealFramework {
		if err := compat.Validate(bc.Framework, bc.DB, bc.Layout); err != nil {
			return err
		}
		protocols, _ = compat.ProtocolsFor(bc.Framework)
	}
	if err := compat.ValidateTenancyConsistency(bc.Tenancy, bc.DB, bc.AuthAdapter, bc.SecretsAdapter); err != nil {
		return err
	}
	if err := compat.ValidateTenancyFrameworkSupport(bc.Tenancy, bc.Framework); err != nil {
		return err
	}
	if err := compat.ValidateEntities(bc.Entities, bc.Tenancy, bc.AuthAdapter, bc.Framework); err != nil {
		return err
	}

	resolver, err := layout.For(bc.Layout, "src")
	if err != nil {
		return err
	}

	var allFiles []RenderedFile
	seen := map[string][]byte{}
	sharedFragments := map[string][]RenderedFragment{}
	compositionFragments := map[string][]RenderedFragment{}

	addFile := func(f RenderedFile) error {
		if prev, ok := seen[f.RelPath]; ok && !bytes.Equal(prev, f.Content) {
			return fmt.Errorf("file collision at %s between axes/entities", f.RelPath)
		}
		seen[f.RelPath] = f.Content
		allFiles = append(allFiles, f)
		return nil
	}

	for _, sel := range bc.ActiveAxes() {
		out, compFrags, err := CollectAxisContribution(templatesFS, sel.Axis, sel.Value, bc, protocols)
		if err != nil {
			return fmt.Errorf("render axis %s/%s: %w", sel.Axis, sel.Value, err)
		}
		for _, f := range out.Files {
			if err := addFile(f); err != nil {
				return err
			}
		}
		for _, frag := range out.Fragments {
			sharedFragments[frag.Name] = append(sharedFragments[frag.Name], frag)
		}
		for _, frag := range compFrags {
			compositionFragments[frag.Name] = append(compositionFragments[frag.Name], frag)
		}
	}

	for _, entityName := range bc.Entities {
		entFiles, entFrags, err := RenderEntity(templatesFS, entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("render entity %s: %w", entityName, err)
		}
		for _, f := range entFiles {
			if err := addFile(f); err != nil {
				return err
			}
		}
		for _, frag := range entFrags {
			compositionFragments[frag.Name] = append(compositionFragments[frag.Name], frag)
		}

		fwEntFiles, fwEntFrags, err := RenderFrameworkEntity(templatesFS, bc.Framework, entityName, bc, resolver)
		if err != nil {
			return fmt.Errorf("render framework entity %s/%s: %w", bc.Framework, entityName, err)
		}
		for _, f := range fwEntFiles {
			if err := addFile(f); err != nil {
				return err
			}
		}
		for _, frag := range fwEntFrags {
			compositionFragments[frag.Name] = append(compositionFragments[frag.Name], frag)
		}
	}

	assembledShared, err := Assemble(sharedFragments, SharedTemplateFiles, bc)
	if err != nil {
		return fmt.Errorf("assembling shared files: %w", err)
	}
	for p, content := range assembledShared {
		if err := addFile(RenderedFile{RelPath: p, Content: content}); err != nil {
			return err
		}
	}

	compositionHashes := map[string]string{}
	if compRoot, ok := CompositionTemplateFiles[bc.Framework]; ok {
		assembledComp, err := Assemble(compositionFragments, compRoot, bc)
		if err != nil {
			return fmt.Errorf("assembling composition-root files for %s: %w", bc.Framework, err)
		}
		for p, content := range assembledComp {
			if err := addFile(RenderedFile{RelPath: p, Content: content}); err != nil {
				return err
			}
			sum := sha256.Sum256(content)
			compositionHashes[p] = hex.EncodeToString(sum[:])
		}
	}

	// Derive __init__.py files from the actual rendered .py file set,
	// bounded to the "src" tree (spec §14.4) — never a static list.
	// Factored into DeriveInitFiles (below) so wizard.AddEntity (Task 27)
	// can reuse the exact same derivation against files newly scaffolded
	// into an already-generated project — round-6 critic Major #6 found
	// an earlier draft of AddEntity skipped this step entirely, so a
	// freshly added entity's directories never got an __init__.py while
	// every directory Generate created did.
	for _, f := range DeriveInitFiles(seen, allFiles) {
		if err := addFile(f); err != nil {
			return err
		}
	}

	parent := filepath.Dir(targetDir)
	if err := os.MkdirAll(parent, 0o755); err != nil {
		return fmt.Errorf("creating parent of target dir: %w", err)
	}
	tmpDir, err := os.MkdirTemp(parent, ".projectgen-*")
	if err != nil {
		return fmt.Errorf("creating temp dir: %w", err)
	}
	defer func() {
		// After a successful os.Rename below, tmpDir no longer exists at
		// this path (it was moved to targetDir), so RemoveAll is a no-op
		// and returns nil. This only does real work — and can only fail —
		// on an earlier error return, where it is best-effort: a failure
		// here must not be swallowed silently (it would otherwise orphan
		// a ".projectgen-*" directory next to targetDir's parent with no
		// diagnostic), but it also must not change Generate's own error.
		if rmErr := os.RemoveAll(tmpDir); rmErr != nil {
			fmt.Fprintf(os.Stderr, "projectgen: warning: failed to clean up temp dir %s: %v\n", tmpDir, rmErr)
		}
	}()

	for _, f := range allFiles {
		full := filepath.Join(tmpDir, f.RelPath)
		if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
			return fmt.Errorf("creating dir for %s: %w", f.RelPath, err)
		}
		if err := os.WriteFile(full, f.Content, 0o644); err != nil {
			return fmt.Errorf("writing %s: %w", f.RelPath, err)
		}
	}
	if err := os.Chmod(tmpDir, 0o755); err != nil {
		return fmt.Errorf("fixing temp dir permissions: %w", err)
	}

	m := &manifest.Manifest{
		GeneratorVersion: "0.1.0", ProjectName: bc.ProjectName, Framework: bc.Framework,
		DB: bc.DB, Tenancy: bc.Tenancy, Layout: bc.Layout, AuthAdapter: bc.AuthAdapter,
		SecretsAdapter: bc.SecretsAdapter, Temporal: bc.Temporal, Entities: bc.Entities,
		CompositionHashes: compositionHashes,
	}
	if err := m.Save(filepath.Join(tmpDir, ".generator", "manifest.yaml")); err != nil {
		return fmt.Errorf("writing manifest: %w", err)
	}

	if err := os.Rename(tmpDir, targetDir); err != nil {
		return fmt.Errorf("moving generated project into place: %w", err)
	}
	return nil
}

// DeriveInitFiles computes the __init__.py files needed for the "src"
// tree containing files, skipping any directory whose __init__.py path
// is already a key in existingFiles (only key presence is checked — the
// value is ignored, so callers with no need for content, like AddEntity,
// can populate it with nil). Exported so wizard.AddEntity (Task 27) can
// derive __init__.py the same way Generate does, against files newly
// scaffolded into an already-generated project rather than a fresh one.
func DeriveInitFiles(existingFiles map[string][]byte, files []RenderedFile) []RenderedFile {
	needsInit := map[string]bool{}
	for _, f := range files {
		if !strings.HasSuffix(f.RelPath, ".py") {
			continue
		}
		dir := filepath.Dir(f.RelPath)
		for dir == "src" || strings.HasPrefix(dir, "src/") {
			needsInit[dir] = true
			if dir == "src" {
				break
			}
			dir = filepath.Dir(dir)
		}
	}
	var out []RenderedFile
	for dir := range needsInit {
		initPath := filepath.Join(dir, "__init__.py")
		if _, exists := existingFiles[initPath]; !exists {
			out = append(out, RenderedFile{RelPath: initPath, Content: []byte{}})
		}
	}
	return out
}
