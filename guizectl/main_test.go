package main

import (
	"bytes"
	"io"
	"strings"
	"testing"
)

func TestRun(t *testing.T) {
	tests := []struct {
		name       string
		args       []string
		wantCode   int
		wantStdout string
		wantStderr string
	}{
		{name: "no arguments", wantStdout: usage},
		{name: "help command", args: []string{"help"}, wantStdout: usage},
		{name: "help flag", args: []string{"--help"}, wantStdout: usage},
		{name: "short help flag", args: []string{"-h"}, wantStdout: usage},
		{name: "version command", args: []string{"version"}, wantStdout: "guizectl 0.1.0-dev\n"},
		{name: "version flag", args: []string{"--version"}, wantStdout: "guizectl 0.1.0-dev\n"},
		{
			name:       "unknown command",
			args:       []string{"unknown"},
			wantCode:   2,
			wantStderr: "guizectl: unknown command \"unknown\"\n" + usage,
		},
		{
			name:       "extra arguments",
			args:       []string{"version", "--help"},
			wantCode:   2,
			wantStderr: "guizectl: expected a single command\n" + usage,
		},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			var stdout, stderr bytes.Buffer
			if got := run(test.args, &stdout, &stderr); got != test.wantCode {
				t.Errorf("exit status = %d, want %d", got, test.wantCode)
			}
			if got := stdout.String(); got != test.wantStdout {
				t.Errorf("stdout = %q, want %q", got, test.wantStdout)
			}
			if got := stderr.String(); got != test.wantStderr {
				t.Errorf("stderr = %q, want %q", got, test.wantStderr)
			}
		})
	}
}

type closedOutput struct{}

func (closedOutput) Write([]byte) (int, error) {
	return 0, io.ErrClosedPipe
}

func TestRunOutputFailure(t *testing.T) {
	var stderr bytes.Buffer
	if got := run([]string{"version"}, closedOutput{}, &stderr); got != 1 {
		t.Fatalf("exit status = %d, want 1", got)
	}
	if got := stderr.String(); !strings.Contains(got, "could not write command output") {
		t.Errorf("stderr = %q, want output failure diagnostic", got)
	}
}
