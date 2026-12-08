"""Replay the fixed POC-008 scanner and comparison checks against retained files."""
import hashlib
from pathlib import Path
import subprocess
import sys

repo = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(repo / 'specs/poc'))
import check_program as check

root = Path(sys.argv[1]).resolve()
prefix = 'evidence/POC-008/profiles/local-v1/v1'
source = 'a49cd2954794eb55a2e43c2f81a2cca4f7aa7dca'
baseline = '69f75a4937547b8343ab38ad73d9191f5e371f2c'
bundles = {
    'react/assets/index-hAmeCPkz.js': (236090, '9596d014706b44d6ca418e6039e1369b920cb7e20b7091e6e67adba6e7231863'),
    'vue/assets/index-BCtkA2V-.js': (78703, '906497c1d692c9caae34a8ccb94051661ed480bfdc476535051666a34d88f391'),
}
scanner_bytes = Path(check.__file__).read_bytes().replace(b'\r\n', b'\n')
assert scanner_bytes == subprocess.check_output(
    ['git', 'show', f'{baseline}:specs/poc/check_program.py'], cwd=repo
)
print(f'Scanner source {baseline}')
print(f'Scanner Git bytes SHA-256 {hashlib.sha256(scanner_bytes).hexdigest()}')

execution = check.load(root / prefix / 'execution.json')
env = execution['environmentCaptured']
assert env['testedSource']['commit'] == source
for name, revision in [('source tree', source + '^{tree}'),
                       ('prototype tree', source + ':poc/POC-08-frontend-framework')]:
    oid = subprocess.check_output(['git', 'rev-parse', revision], cwd=repo, text=True).strip()
    if name == 'source tree':
        assert oid == env['testedSource']['tree']
    else:
        assert oid == subprocess.check_output(
            ['git', 'rev-parse', baseline + ':poc/POC-08-frontend-framework'],
            cwd=repo, text=True
        ).strip()
    print(f'{name}: {oid}')
print(f'Original measured source {source}')

for member, (size, digest) in bundles.items():
    path = root / prefix / 'builds' / member
    scan = check.inspect_artifact(path, {}, textual=True, frontend_bundle=True)
    assert (scan['size'], scan['sha256']) == (size, 'sha256:' + digest)
    assert not scan['credential'] and not scan['invalidUtf8']
    print(f'{member} bytes={size} sha256={digest} qualification=passed')

errors = []
window = env['executionWindow']
plan = check.load(repo / 'specs/poc/plans/POC-008.yaml')
defs = check.load(repo / 'specs/poc/program.schema.yaml')['$defs']
check.validate_qualified_frontend_comparison(
    root, plan, execution, prefix, 'pass',
    (check.utc(window['startedAt']), check.utc(window['finishedAt'])),
    defs, errors, {},
)
for error in errors:
    print(error)
if errors:
    sys.exit(1)

report = check.load(root / env['frontendComparisonRef'])
rubric = check.load(root / prefix / 'maintainability-rubric-definition.json')
weights = {row['criterionId']: row['weight'] for row in rubric['criteria']}
means = {}
for candidate in report['candidates']:
    name = candidate['candidateId']
    for row in candidate['scenarios']:
        observation = check.load(root / row['observationRef'])
        print(f'{name} {row["scenarioId"]} passed actions={len(observation["actions"])}')
    build = check.load(root / candidate['buildRef'])
    sizes = {Path(row['ref']).name: (root / row['ref']).stat().st_size
             for row in build['bundles']}
    total = sum(sizes.values())
    grades = {row['criterionId']: check.load(root / row['observationRef'])['grade']
              for row in candidate['scores']}
    means[name] = sum(weights[key] * grade for key, grade in grades.items()) / sum(weights.values())
    print(f'{name} coverage=10/10 bundle={sizes} total={total} KiB={total / 1024}')
    print(f'{name} grades={grades} weights={weights} weighted_mean={means[name]}')
print('Joint coverage 20/20 (100%); matching fixture outcomes 10/10')
print(f'Fixed decision rule: {rubric["decisionRule"]}')
print('Decision: ' + ('inconclusive' if means['react'] == means['vue'] else max(means, key=means.get)))
