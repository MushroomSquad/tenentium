package main

import "bytes"
import "testing"

func TestRun_UnknownCommand_PrintsUsageAndReturnsNonZero(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run([]string{"generator", "bogus"}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit code for unknown command")
	}
	if errOut.Len() == 0 {
		t.Fatalf("expected usage message on stderr")
	}
}

func TestRun_NoArgs_PrintsUsageAndReturnsNonZero(t *testing.T) {
	var out, errOut bytes.Buffer
	code := run([]string{"generator"}, &out, &errOut)
	if code == 0 {
		t.Fatalf("expected non-zero exit code when no subcommand given")
	}
}
