package main

import (
	"bytes"
	"testing"
)

func TestRunPrintsScaffoldStatus(t *testing.T) {
	var output bytes.Buffer
	if err := run(&output); err != nil {
		t.Fatal(err)
	}
	if got, want := output.String(), "Guize Go Worker scaffold\n"; got != want {
		t.Fatalf("output = %q, want %q", got, want)
	}
}
