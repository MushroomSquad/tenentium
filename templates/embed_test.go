package templates

import (
	"io/fs"
	"testing"
)

func TestFSRootedAtTemplates(t *testing.T) {
	// Verify that FS is rooted at templates/ and exposes core as a top-level entry
	entries, err := fs.ReadDir(FS, ".")
	if err != nil {
		t.Fatalf("failed to read root directory: %v", err)
	}
	if len(entries) == 0 {
		t.Fatal("root directory is empty")
	}

	// Verify core is present as a top-level entry
	foundCore := false
	for _, entry := range entries {
		if entry.Name() == "core" && entry.IsDir() {
			foundCore = true
			break
		}
	}
	if !foundCore {
		t.Fatal("core directory not found as top-level entry")
	}
}

func TestFSContainsCoreDirectory(t *testing.T) {
	entries, err := fs.ReadDir(FS, "core")
	if err != nil {
		t.Fatalf("failed to read core directory: %v", err)
	}
	if len(entries) == 0 {
		t.Fatal("core directory is empty")
	}
}

func TestFSContainsDefaultDirectory(t *testing.T) {
	entries, err := fs.ReadDir(FS, "core/default")
	if err != nil {
		t.Fatalf("failed to read core/default directory: %v", err)
	}
	if len(entries) == 0 {
		t.Fatal("core/default directory is empty")
	}
}

func TestFSContainsGitkeep(t *testing.T) {
	// Verify .gitkeep exists in core/default
	_, err := FS.Open("core/default/.gitkeep")
	if err != nil {
		t.Fatalf("failed to open .gitkeep: %v", err)
	}
}

func TestFSCanIterateFiles(t *testing.T) {
	err := fs.WalkDir(FS, "core", func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		// Just verify we can walk the directory structure
		return nil
	})
	if err != nil {
		t.Fatalf("failed to walk FS: %v", err)
	}
}
