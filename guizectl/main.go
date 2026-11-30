package main

import (
	"fmt"
	"io"
	"os"
)

const version = "0.1.0-dev"

const usage = "Usage: guizectl [command]\n\n" +
	"Commands:\n" +
	"  help, -h, --help  Show this help.\n" +
	"  version, --version  Print the version.\n"

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

func run(args []string, stdout, stderr io.Writer) int {
	if len(args) > 1 {
		fmt.Fprint(stderr, "guizectl: expected a single command\n", usage)
		return 2
	}

	command := "help"
	if len(args) == 1 {
		command = args[0]
	}

	var output string
	switch command {
	case "help", "-h", "--help":
		output = usage
	case "version", "--version":
		output = "guizectl " + version + "\n"
	default:
		fmt.Fprintf(stderr, "guizectl: unknown command %q\n%s", command, usage)
		return 2
	}

	if _, err := io.WriteString(stdout, output); err != nil {
		fmt.Fprintln(stderr, "guizectl: could not write command output")
		return 1
	}
	return 0
}
