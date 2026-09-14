package main

import (
	"fmt"
	"io"
	"os"
)

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) < 2 {
		fmt.Fprintln(stderr, "usage: generator <new|add-entity> [flags]")
		return 1
	}
	switch args[1] {
	case "new":
		fmt.Fprintln(stderr, "not implemented yet")
		return 1
	case "add-entity":
		fmt.Fprintln(stderr, "not implemented yet")
		return 1
	default:
		fmt.Fprintf(stderr, "unknown command %q\nusage: generator <new|add-entity> [flags]\n", args[1])
		return 1
	}
}

func main() {
	os.Exit(run(os.Args, os.Stdout, os.Stderr))
}
