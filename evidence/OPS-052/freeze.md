# OPS-052 freeze handoff

Issue #514 | Branch `chore/OPS-052-freeze-poc008` | Target base `3d06d125c8728467d48cca024b94ee28b6a6eb61` | UTC `2026-12-07T22:39:01Z`

OPS-051 authorizes the POC-008 browser artifact qualification repair. The freeze records OPS-052 as recovery owner and GZ-021 as the affected completed task. The Program Foundation, Task and Registry stay reserved because the freeze transition preserves the existing Foundation entry. The registered lease, claims and roles are retained. Coordinator, Implementer and Integrator are /root. Independent Reviewer is dsh-host-review. Integration order is 43 with no shared paths.

The change is limited to the Program recovery event, the OPS-052 Task and Registry branch/base, and this handoff. The candidate SHA and official gate execution are recorded on the pull request. Before merge, withdrawing the PR abandons this freeze. After merge, recovery follows the separate evidence-backed thaw protocol.

Start implementation from the actual frozen main after independent review and official checks. Verify the exact freeze event, both registered claims, and the live lease. A subsequent implementation change can transition the Foundation, Task and Registry to in_progress and use the actual frozen main as its base. The authorized inputs and acceptance criteria remain in the [Task Spec](../../specs/tasks/OPS-052.md).

Archive the post-merge validation proof at `evidence/OPS-052/freeze-recovery/proof.json`, with the five command logs and nonempty zero-failure, zero-error, zero-skip JUnit in the same directory. Bind each log to the actual validated main commit and command with its exit code and SHA-256. Preserve pinned artifact checksums, positive and negative scan results, official CI and independent review.
