# OPS-038 变更路径

## 当前实施

实际目标基线 `9816953253c86eed657f3817d774871c006ce6fd`，受测实现 `031db58fe733e792b7035d469b7561226cdf54e9`。
本表包括相对目标基线的 67 个变更路径，含本台账。标记 A 为新增，M 为修改。

- `M` `evidence/OPS-038/changed-files.md`
- `M` `evidence/OPS-038/handoff.md`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/README.md`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/SHA256SUMS`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-receipt.json`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/coordination.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/diff.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/evidence.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/finalization.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/history.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/integrity.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/lifecycle.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/linkage.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/markdown.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/readiness.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/schemas.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/scope.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/secrets.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/specSync.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/taskSpec.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/isolated-wait-results/transitions.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/SHA256SUMS`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/coordination.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/coordination.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/diff.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/diff.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/evidence.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/evidence.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/finalization.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/finalization.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/history.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/history.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/identity.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/integrity.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/integrity.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/lifecycle.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/lifecycle.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/markdown.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/markdown.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/readiness.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/readiness.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/schemas.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/schemas.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/scope.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/scope.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/targeted-junit.xml`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/targeted.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/targeted.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/taskSpec.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/taskSpec.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/transitions.exit`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/native-semantic/transitions.txt`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/run-summary.json`
- `A` `evidence/OPS-038/wait-lifecycle-implementation/test-collection.json`
- `M` `scripts/check-program-lifecycle-guards.py`
- `M` `scripts/check-program-plan-finalization.py`
- `M` `scripts/check-program-plan-history.py`
- `M` `scripts/check-program-plan-transitions.py`
- `M` `scripts/check-schemas.py`
- `M` `specs/coordination/active-work.yaml`
- `M` `specs/coordination/program-plan.yaml`
- `M` `specs/tasks/OPS-038.md`
- `M` `tests/governance/test_check_schemas.py`
- `M` `tests/governance/test_program_lifecycle_guards.py`
- `M` `tests/governance/test_program_plan_finalization.py`
- `M` `tests/governance/test_program_plan_history.py`
- `M` `tests/governance/test_program_plan_transitions.py`

## 初始登记历史

- `evidence/OPS-038/.gitattributes`
- `evidence/OPS-038/EVIDENCE-STRUCTURE.md`
- `evidence/OPS-038/assumptions.md`
- `evidence/OPS-038/changed-files.md`
- `evidence/OPS-038/commands.txt`
- `evidence/OPS-038/current-wait-transition-proof.json`
- `evidence/OPS-038/follow-ups.md`
- `evidence/OPS-038/handoff.md`
- `evidence/OPS-038/risks.md`
- `evidence/OPS-038/scope-readiness.json`
- `evidence/OPS-038/scope.md`
- `evidence/OPS-038/summary.md`
- `evidence/OPS-038/test-results/README.md`
- `specs/coordination/active-work.yaml`
- `specs/coordination/program-plan.yaml`
- `specs/tasks/OPS-038.md`

## 追加的原始验证记录

- `evidence/OPS-038/native-reservation-e1d849a6/identity.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/coordination.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/diff.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/evidence.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/finalization.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/history.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/integrity.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/lifecycle.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/markdown.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/readiness.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/schemas.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/scope.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/taskSpec.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/transitions.exit`
- `evidence/OPS-038/native-reservation-e1d849a6/coordination.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/diff.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/evidence.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/finalization.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/history.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/integrity.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/lifecycle.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/markdown.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/readiness.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/schemas.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/scope.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/taskSpec.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/transitions.txt`
- `evidence/OPS-038/native-reservation-e1d849a6/SHA256SUMS`
- `evidence/OPS-038/native-reservation-e1d849a6/.gitattributes`
- `evidence/OPS-038/initial-reservation-35ced3a0/SHA256SUMS`
- `evidence/OPS-038/initial-reservation-35ced3a0/.gitattributes`
- `evidence/OPS-038/initial-reservation-35ced3a0/transitions.txt`
- `evidence/OPS-038/initial-reservation-35ced3a0/lifecycle.txt`
