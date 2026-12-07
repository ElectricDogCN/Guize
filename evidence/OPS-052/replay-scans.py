"""Replay the OPS-052 scanner against the original private archive and fixtures."""
import hashlib
from pathlib import Path
import sys
import tarfile
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'specs/poc'))
from test_program import CHECK, FRONTEND_LOOKALIKE_FIXTURES, FRONTEND_SECRET_FIXTURES

ARCHIVE_SHA = '87d947c8abd42c7a40dc13e485cd6017934cc95be6213078f3a6f84e2c2ed52c'
BUNDLES = {
    'react/assets/index-hAmeCPkz.js': (236090, '9596d014706b44d6ca418e6039e1369b920cb7e20b7091e6e67adba6e7231863', 4),
    'vue/assets/index-BCtkA2V-.js': (78703, '906497c1d692c9caae34a8ccb94051661ed480bfdc476535051666a34d88f391', 3),
}

archive = Path(sys.argv[1])
with archive.open('rb') as stream:
    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
assert digest == ARCHIVE_SHA
print(f'Archive SHA-256 {digest}')
print('Original source a49cd2954794eb55a2e43c2f81a2cca4f7aa7dca')
scanner = Path(CHECK.__file__)
print(f'Scanner SHA-256 {hashlib.sha256(scanner.read_bytes()).hexdigest()}')

with tarfile.open(archive) as retained, tempfile.TemporaryDirectory() as temporary:
    for member, (size, sha, count) in BUNDLES.items():
        source = retained.getmember('evidence/POC-008/profiles/local-v1/v1/builds/' + member)
        assert source.isfile() and source.size == size
        payload = retained.extractfile(source).read()
        path = Path(temporary) / Path(member).name
        path.write_bytes(payload)
        key_ends, other_secret = CHECK.frontend_bundle_findings(payload.decode('utf8'))
        cache = {}
        ordinary = CHECK.inspect_artifact(path, cache, textual=True)
        frontend = CHECK.inspect_artifact(path, cache, textual=True, frontend_bundle=True)
        assert ordinary['credential'] and not frontend['credential'] and not frontend['invalidUtf8']
        assert (frontend['size'], frontend['sha256']) == (size, 'sha256:' + sha)
        assert len(key_ends) == count and not other_secret
        assert CHECK.inspect_artifact(path, cache, textual=True)['credential']
        print(f'{member} bytes={size} sha256={sha} context_hits={count} ordinary=blocked frontend=passed')
    for name, cases in [('credential', FRONTEND_SECRET_FIXTURES), ('lookalike', FRONTEND_LOOKALIKE_FIXTURES)]:
        for case, payload in cases.items():
            path = Path(temporary) / (case + '.js')
            path.write_bytes(payload)
            assert CHECK.artifact_credential_scanner(True)(payload, final=True)
            assert CHECK.inspect_artifact(path, {}, textual=True, frontend_bundle=True)['credential']
            print(f'{name} {case}=blocked')
        print(f'{name} totals {len(cases)}/{len(cases)} blocked')
