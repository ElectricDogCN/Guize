"""Run the fixed local diagnostic cases through the repository validator."""

from pathlib import Path

TEST = "specs/poc/test_program.py"


def run_canary(repo):
    """Execute the matching proposed assertions through the real repository validator."""
    import runpy

    tests = repo / TEST
    code = tests.read_text(encoding="utf-8")
    method = "    def test_186_local_storage_binds_reads_integrity_state_and_safe_lifecycle(self):\n"
    _, content = code.split(method, 1)
    setup = content.split("            self.exercise_storage_runtime_native_regressions", 1)[0]
    diagnostic = "            diagnostic = b'invalid range: failed to overlap\\n'\n"
    end = "            # Counts need not equal one;"
    scenarios = diagnostic + content.split(diagnostic, 1)[1].split(end, 1)[0]
    canary = "def validate_diagnostic_cases(self):\n" + setup + scenarios + "        finally:temp.cleanup()\n"
    scope = runpy.run_path(str(tests), run_name="poc004_range_canary")
    exec(compile(canary, str(tests), "exec"), scope)
    fixture = scope["TestPocProgram"]()
    fixture.setUp()
    scope["validate_diagnostic_cases"](fixture)
    print("PASS: empty legacy response and four exact diagnostic cases via validate_repository")


if __name__ == "__main__":
    run_canary(Path.cwd())
