package main

import (
	"fmt"
	"io"
	"os"
)

func run(output io.Writer) error {
	_, err := fmt.Fprintln(output, "Guize Go Worker scaffold")
	return err
}

func main() {
	if err := run(os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
