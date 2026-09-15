package main

import (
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
	// (Tasks 29-32 add their own Register<Framework>Composition calls here too.)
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
	fmt.Fprintln(stderr, "not implemented yet")
	return 1
}

func main() {
	os.Exit(run(os.Args, os.Stdout, os.Stderr))
}
