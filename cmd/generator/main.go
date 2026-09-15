package main

import (
	"flag"
	"fmt"
	"io"
	"os"

	"projectgen/internal/engine"
	"projectgen/internal/wizard"
	"projectgen/templates"
)

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) < 2 {
		fmt.Fprintln(stderr, "usage: generator <new|add-entity> [flags]")
		return 1
	}
	if err := engine.RegisterFastAPIComposition(templates.FS); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if err := engine.RegisterFlaskComposition(templates.FS); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if err := engine.RegisterLitestarComposition(templates.FS); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	// (Tasks 31-32 add their own Register<Framework>Composition calls here too.)
	switch args[1] {
	case "new":
		return runNew(args[2:], stdout, stderr)
	case "add-entity":
		return runAddEntity(args[2:], stdout, stderr)
	default:
		fmt.Fprintf(stderr, "unknown command %q\nusage: generator <new|add-entity> [flags]\n", args[1])
		return 1
	}
}

func runNew(args []string, stdout, stderr io.Writer) int {
	var bc engine.BuildContext
	var target string
	var err error
	if wizard.HasFlagInput(args) {
		bc, target, err = wizard.ParseFlags(args)
	} else {
		bc, target, err = wizard.RunInteractive(wizard.SurveyPrompter{})
	}
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if target == "" {
		fmt.Fprintln(stderr, "--target is required (or answer the target-directory prompt)")
		return 1
	}
	if err := engine.Generate(templates.FS, bc, target); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Generated project at %s\n", target)
	return 0
}

func runAddEntity(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("add-entity", flag.ContinueOnError)
	dir := fs.String("dir", ".", "project directory (must contain .generator/manifest.yaml)")
	force := fs.Bool("force", false, "overwrite scaffold files that already exist")
	useCase := fs.String("use-case", "", "also scaffold a full vertical slice for this use case")
	if err := fs.Parse(args); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if fs.NArg() < 1 {
		fmt.Fprintln(stderr, "usage: generator add-entity [--dir .] [--force] [--use-case verb_noun] <name>")
		return 1
	}
	// Go's flag package stops parsing at the first non-flag argument, so
	// `add-entity widget --use-case list_widgets` would silently drop
	// --use-case into fs.Args() and scaffold nothing. Reject the trailing
	// arguments instead of ignoring them.
	if fs.NArg() > 1 {
		fmt.Fprintf(stderr, "unexpected arguments after entity name: %v\nflags must precede the entity name: generator add-entity [--dir .] [--force] [--use-case verb_noun] <name>\n", fs.Args()[1:])
		return 1
	}
	entityName := fs.Arg(0)
	if err := wizard.AddEntity(templates.FS, *dir, entityName, wizard.AddEntityOptions{Force: *force, UseCase: *useCase}); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "Added entity %q and regenerated its composition-root registrations.\n", entityName)
	return 0
}

func main() {
	os.Exit(run(os.Args, os.Stdout, os.Stderr))
}
