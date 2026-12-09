"""Real Git histories prove bounded repair admission and preserve existing denial."""
import copy
import hashlib
import json
from datetime import datetime, timedelta, timezone
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('poc_repair_test',ROOT/'scripts/poc-contract-repair-admission.py')
PROOF = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROOF)
RESERVATION_MAIN = '3eb9bb69b4fb1df85a359750b73356b953429540'


class TestProspectiveScopeAmendment(unittest.TestCase):
    """Synthetic real Git merges exercise scope; none certify production CI."""
    @staticmethod
    def git(root, *args):
        return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.STDOUT).decode().strip()

    @classmethod
    def commit_at(cls, root, message, seconds):
        cls.git(root,'add','.')
        at=(cls.recorded+timedelta(seconds=seconds)).isoformat()
        subprocess.run(['git','-C',str(root),'commit','--quiet','-m',message],check=True,capture_output=True,
                       env=dict(os.environ,GIT_AUTHOR_DATE=at,GIT_COMMITTER_DATE=at))
        return cls.git(root,'rev-parse','HEAD')

    @classmethod
    def merge_at(cls, root, source, message, seconds):
        at=(cls.recorded+timedelta(seconds=seconds)).isoformat()
        subprocess.run(['git','-C',str(root),'merge','--quiet','--no-ff','-m',message,source],check=True,capture_output=True,
                       env=dict(os.environ,GIT_AUTHOR_DATE=at,GIT_COMMITTER_DATE=at))
        return cls.git(root,'rev-parse','HEAD')

    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='guize-scope-amendment-fixture-')
        cls.fixture=Path(cls.temporary.name,'repo')
        subprocess.run(['git','clone','--local','--quiet',str(ROOT),str(cls.fixture)],check=True,capture_output=True)
        cls.git(cls.fixture,'config','user.name','Scope amendment fixture')
        cls.git(cls.fixture,'config','user.email','fixture@example.invalid')
        cls.git(cls.fixture,'config','core.autocrlf','false')
        cls.base=PROOF.SCOPE_AMENDMENT_BASE
        cls.record=(ROOT/PROOF.SCOPE_AMENDMENT).read_bytes()
        cls.recorded=datetime.fromisoformat(json.loads(cls.record)['approvalEvidence']['recordedAt'])
        cls.git(cls.fixture,'checkout','-B','main',cls.base)
        cls.git(cls.fixture,'update-ref','refs/remotes/origin/main',cls.base)
        cls.git(cls.fixture,'switch','-c','chore/OPS-017-fixture-amendment')
        (cls.fixture/PROOF.SCOPE_AMENDMENT).write_bytes(cls.record)
        active=yaml.safe_load((cls.fixture/PROOF.ACTIVE).read_bytes())
        own=next(x for x in active['tasks'] if x['taskId']=='OPS-017')
        own.update(baseSha=cls.base,branch='chore/OPS-017-fixture-amendment',
                   exclusivePaths=sorted(PROOF.SOURCE_COMPATIBILITY.claims|PROOF.SCOPE_SUPPLEMENT))
        (cls.fixture/PROOF.ACTIVE).write_text(yaml.safe_dump(active,sort_keys=False,allow_unicode=True),encoding='utf-8')
        # The synthetic introduction is always an in-progress task at N,
        # even when the real checkout has moved to a later base or phase.
        baseline=cls.git(cls.fixture,'show',cls.base+':specs/tasks/OPS-017.md')
        front=baseline.split('---',2)[1]
        front=re.sub(r'^baseSha:.*$','baseSha: '+cls.base,front,flags=re.M)
        body=(ROOT/'specs/tasks/OPS-017.md').read_text(encoding='utf-8').split('---',2)[2]
        text='---'+front+'---'+body
        text=re.sub(r'^workBranch:.*$','workBranch: chore/OPS-017-fixture-amendment',text,flags=re.M)
        (cls.fixture/'specs/tasks/OPS-017.md').write_text(text,encoding='utf-8')
        with (cls.fixture/'AGENTS.md').open('a',encoding='utf-8') as f:f.write('\nSynthetic scope protocol implementation.\n')
        cls.source=cls.commit_at(cls.fixture,'OPS-017 fixture scope declaration (#2991)',2)
        cls.git(cls.fixture,'switch','main')
        cls.integrated=cls.merge_at(cls.fixture,cls.source,'OPS-017 fixture scope main (#2991)',3)
        cls.git(cls.fixture,'update-ref','refs/remotes/origin/main',cls.integrated)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.working=tempfile.TemporaryDirectory(prefix='guize-scope-amendment-case-')
        self.addCleanup(self.working.cleanup)
        self.repo=Path(self.working.name,'repo')
        subprocess.run(['git','clone','--local','--quiet',str(self.fixture),str(self.repo)],check=True,capture_output=True)
        self.git(self.repo,'config','user.name','Scope amendment case')
        self.git(self.repo,'config','user.email','fixture@example.invalid')
        self.git(self.repo,'config','core.autocrlf','false')
        self.git(self.repo,'update-ref','refs/remotes/origin/main',self.integrated)

    def unadmit(self, head):
        self.git(self.repo,'checkout','--detach',head)
        self.git(self.repo,'update-ref','refs/heads/main',self.base)
        self.git(self.repo,'update-ref','refs/remotes/origin/main',self.base)

    def supplemental_write(self, seconds=10):
        with (self.repo/'scripts/program-planning-revision.py').open('a',encoding='utf-8') as f:f.write('\n# Synthetic separately scoped implementation.\n')
        return self.commit_at(self.repo,'OPS-017 fixture supplemental implementation (#2992)',seconds)

    def test_declaration_does_not_grant_write_before_main(self):
        self.unadmit(self.source)
        PROOF.audit_scope_amendment(str(self.repo),self.base,self.source)
        changed=self.supplemental_write()
        with self.assertRaisesRegex(PROOF.AdmissionError,'previously integrated amendment main'):
            PROOF.audit_scope_amendment(str(self.repo),self.base,changed)

    def test_side_or_virtual_merge_does_not_grant_scope(self):
        self.unadmit(self.integrated)
        self.assertIsNone(PROOF.scope_integration(str(self.repo),self.integrated))
        changed=self.supplemental_write()
        with self.assertRaisesRegex(PROOF.AdmissionError,'previously integrated amendment main'):
            PROOF.audit_scope_amendment(str(self.repo),self.base,changed)

    def test_canonical_integration_admits_later_registered_write(self):
        self.assertEqual(PROOF.scope_integration(str(self.repo),self.integrated),self.integrated)
        changed=self.supplemental_write()
        PROOF.audit_scope_amendment(str(self.repo),self.integrated,changed)
        self.assertEqual(self.git(self.repo,'show',changed+':'+PROOF.SOURCE_COMPATIBILITY.intent),
                         self.git(self.repo,'show',self.base+':'+PROOF.SOURCE_COMPATIBILITY.intent))

    def test_scope_record_edit_restore_in_introduced_history_rejected(self):
        (self.repo/PROOF.SCOPE_AMENDMENT).write_bytes(self.record+b' ')
        self.commit_at(self.repo,'OPS-017 fixture invalid scope record',10)
        (self.repo/PROOF.SCOPE_AMENDMENT).write_bytes(self.record)
        restored=self.commit_at(self.repo,'OPS-017 fixture restore scope record',11)
        with self.assertRaisesRegex(PROOF.AdmissionError,'approved immutable record'):
            PROOF.audit_scope_amendment(str(self.repo),self.integrated,restored)

    def test_ph_edit_restore_before_integration_rejected(self):
        self.unadmit(self.source)
        path=self.repo/'scripts/program-planning-revision.py';raw=path.read_bytes()
        self.supplemental_write()
        path.write_bytes(raw);restored=self.commit_at(self.repo,'OPS-017 fixture restore premature code',11)
        with self.assertRaisesRegex(PROOF.AdmissionError,'previously integrated amendment main'):
            PROOF.audit_scope_amendment(str(self.repo),self.base,restored)

    def test_late_scope_record_introduction_rejected(self):
        self.unadmit(self.base)
        (self.repo/'evidence/OPS-017/unrelated-fixture.txt').write_text('fixture\n',encoding='utf-8')
        self.commit_at(self.repo,'OPS-017 fixture intervening source',10)
        (self.repo/PROOF.SCOPE_AMENDMENT).write_bytes(self.record)
        late=self.commit_at(self.repo,'OPS-017 fixture late declaration',11)
        with self.assertRaisesRegex(PROOF.AdmissionError,'late or on another baseline'):
            PROOF.audit_scope_amendment(str(self.repo),self.base,late)

    def test_unrecorded_extended_declaration_denied(self):
        self.unadmit(self.base)
        active=yaml.safe_load((self.repo/PROOF.ACTIVE).read_bytes())
        next(x for x in active['tasks'] if x['taskId']=='OPS-017')['exclusivePaths']=sorted(PROOF.SOURCE_COMPATIBILITY.claims|PROOF.SCOPE_SUPPLEMENT)
        (self.repo/PROOF.ACTIVE).write_text(yaml.safe_dump(active,sort_keys=False),encoding='utf-8')
        bad=self.commit_at(self.repo,'OPS-017 fixture unrecorded extension',10)
        with self.assertRaisesRegex(PROOF.AdmissionError,'exact declared paths'):
            PROOF.audit_scope_amendment(str(self.repo),self.base,bad)

    def complete_authority_fixture(self):
        branch='chore/OPS-017-fixture-performance'
        self.git(self.repo,'switch','-c',branch)
        TestBoundPocContractRepair.lifecycle(self.repo,'OPS-017','in_progress','implementer',self.integrated,branch)
        source=self.supplemental_write()
        self.git(self.repo,'switch','main')
        code=self.merge_at(self.repo,source,'OPS-017 fixture latest performance code (#2992)',11)
        self.git(self.repo,'update-ref','refs/remotes/origin/main',code)
        branch='chore/OPS-017-fixture-review'
        self.git(self.repo,'switch','-c',branch)
        TestBoundPocContractRepair.lifecycle(self.repo,'OPS-017','review','reviewer',code,branch)
        source=self.commit_at(self.repo,'OPS-017 fixture independent Review (#2993)',12)
        self.git(self.repo,'switch','main')
        review=self.merge_at(self.repo,source,'OPS-017 fixture Review main (#2993)',13)
        self.git(self.repo,'update-ref','refs/remotes/origin/main',review)
        branch='chore/OPS-017-fixture-completion'
        self.git(self.repo,'switch','-c',branch)
        TestBoundPocContractRepair.lifecycle(self.repo,'OPS-017','completed','integrator',review,branch)
        active=yaml.safe_load((self.repo/PROOF.ACTIVE).read_bytes());active['tasks']=[x for x in active['tasks'] if x['taskId']!='OPS-017']
        plan=yaml.safe_load((self.repo/PROOF.PLAN).read_bytes());next(x for x in plan['foundationTasks'] if x['taskId']=='OPS-017').update(status='completed',completionRef='PR-2992',mergeCommit=code)
        TestBoundPocContractRepair.write(self.repo,PROOF.ACTIVE,active)
        TestBoundPocContractRepair.write(self.repo,PROOF.PLAN,plan)
        source=self.commit_at(self.repo,'OPS-017 fixture normal Completion (#2994)',14)
        self.git(self.repo,'switch','main')
        completed=self.merge_at(self.repo,source,'OPS-017 fixture Completion main (#2994)',15)
        self.git(self.repo,'update-ref','refs/remotes/origin/main',completed)
        return completed,code

    def test_normal_completed_authority_uses_latest_ph_only_code_identity(self):
        completed,code=self.complete_authority_fixture()
        intent,_=PROOF.authority(str(self.repo),completed,successor='OPS-018')
        self.assertEqual(set(intent['authorityClaims']),set(PROOF.SOURCE_COMPATIBILITY.claims))
        self.assertFalse(PROOF.SOURCE_COMPATIBILITY.claims & set(self.git(self.repo,'diff','--name-only',code+'^1',code).splitlines()))

    def test_authority_rejects_record_deleted_after_amended_implementation(self):
        completed,_=self.complete_authority_fixture()
        (self.repo/PROOF.SCOPE_AMENDMENT).unlink()
        removed=self.commit_at(self.repo,'OPS-017 fixture delete scope proof after Completion',20)
        self.git(self.repo,'update-ref','refs/remotes/origin/main',removed)
        with self.assertRaisesRegex(PROOF.AdmissionError,'cannot be removed'):
            PROOF.authority(str(self.repo),removed,successor='OPS-018')

    def test_no_task_lifecycle_rejects_record_deletion(self):
        (self.repo/PROOF.SCOPE_AMENDMENT).unlink()
        removed=self.commit_at(self.repo,'OPS-017 fixture delete scope proof',20)
        result=subprocess.run([sys.executable,str(ROOT/'scripts/check-program-lifecycle-guards.py'),
            '--repo-root',str(self.repo),'--base-ref',self.integrated,'--head-ref',removed,
            '--branch-name','chore/OPS-017-fixture-amendment'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Scope amendment cannot be removed',result.stdout+result.stderr)

    def test_clean_main_import_into_old_peer_does_not_become_local_write(self):
        # The real POC005 creation base predates N and older P/H work. The
        # policy must preserve N's prefix while auditing independent peer work.
        old_base='746e23e582501fa08380c3f3301bdc1774902f7c'
        self.git(self.repo,'checkout','-b','chore/POC-005-fixture-old-peer',old_base)
        path=self.repo/'evidence/POC-005/scope-import-fixture.txt'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text('independent peer fixture\n',encoding='utf-8')
        peer=self.commit_at(self.repo,'POC-005 fixture independent peer work',10)
        imported=self.merge_at(self.repo,self.integrated,'POC-005 fixture clean accepted main import',11)
        PROOF.audit_scope_amendment(str(self.repo),peer,imported)
        self.assertEqual((self.repo/PROOF.SCOPE_AMENDMENT).read_bytes(),self.record)

        # A locally edited/restored supplemental file on the same old peer is
        # outside N's prefix and cannot be erased by a later clean main import.
        self.git(self.repo,'checkout','-b','chore/POC-005-fixture-old-peer-attack',old_base)
        target=self.repo/'scripts/check-program-plan-history.py';raw=target.read_bytes()
        with target.open('a',encoding='utf-8') as f:f.write('\n# Unadmitted peer modification.\n')
        self.commit_at(self.repo,'POC-005 fixture unadmitted P/H edit',12)
        target.write_bytes(raw)
        self.commit_at(self.repo,'POC-005 fixture restore P/H before main import',13)
        attacked=self.merge_at(self.repo,self.integrated,'POC-005 fixture import after restored local work',14)
        with self.assertRaisesRegex(PROOF.AdmissionError,'previously integrated amendment main'):
            PROOF.audit_scope_amendment(str(self.repo),old_base,attacked)


class TestSafeYamlReaders(unittest.TestCase):
    """Exercise the real public readers with C available and with the fallback."""
    @classmethod
    def setUpClass(cls):
        for attr,path in [('planning','program-planning-revision.py'),
                          ('history','check-program-plan-history.py')]:
            name='guize_safe_yaml_'+attr
            spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/path)
            module=importlib.util.module_from_spec(spec)
            sys.modules[name]=module
            cls.addClassCleanup(sys.modules.pop,name,None)
            spec.loader.exec_module(module)
            setattr(cls,attr,module)

    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory(prefix='guize-safe-yaml-')
        self.addCleanup(self.temporary.cleanup)
        self.repo=Path(self.temporary.name,'repo')
        self.repo.mkdir()
        self.git('init','--quiet','-b','main')
        self.git('config','user.name','Safe YAML fixture')
        self.git('config','user.email','fixture@example.invalid')
        self.git('config','core.autocrlf','false')
        (self.repo/'specs/tasks').mkdir(parents=True)

    def git(self,*args):
        return subprocess.check_output(['git','-C',str(self.repo),*args],
                                       stderr=subprocess.STDOUT).decode().strip()

    def commit_document(self,text,label):
        (self.repo/'document.yaml').write_text(text,encoding='utf-8',newline='\n')
        (self.repo/'specs/tasks/YAML-PROBE.md').write_text(
            '---\n'+text+'---\nBody stays unchanged.\n',encoding='utf-8',newline='\n')
        self.git('add','.')
        self.git('commit','--quiet','-m',label)
        return self.git('rev-parse','HEAD')

    @staticmethod
    def modes():
        return [False,True] if hasattr(yaml,'CSafeLoader') else [True]

    def test_typed_metadata_anchors_and_body_agree_with_safe_loader(self):
        text=('enabled: true\ncount: 012\nratio: 1.25\nwhen: 2026-11-02\n'
              'title: 归泽\nitems: [1, null, false]\n'
              'base: &base {role: reviewer}\nmerged: {<<: *base, allowed: true}\n')
        expected=yaml.safe_load(text)
        head=self.commit_document(text,'typed safe metadata')
        front='---\n'+text+'---\nBody stays unchanged.\n'
        for fallback in self.modes():
            with self.subTest(fallback=fallback),mock.patch.dict(yaml.__dict__):
                if fallback:yaml.__dict__.pop('CSafeLoader',None)
                self.planning.committed_document.cache_clear()
                self.planning.spec_index.cache_clear()
                values=[self.planning.committed_document(str(self.repo),head,'document.yaml'),
                        self.history.load_current(str(self.repo),'document.yaml'),
                        self.history.parse_front_matter(front)[0],
                        self.planning.spec_index(str(self.repo),head)[0][1]]
                for actual in values:
                    self.assertEqual(actual,expected)
                    for key in ['enabled','count','ratio','when','title','items']:
                        self.assertIs(type(actual[key]),type(expected[key]))
                self.assertEqual(self.history.parse_front_matter(front)[1],
                                 '\nBody stays unchanged.\n')

    def test_unsafe_tags_and_malformed_metadata_stay_rejected(self):
        samples=['!!python/name:builtins.len ""\n','value: !unregistered x\n',
                 'value: *missing\n','value: [\n']
        for index,text in enumerate(samples):
            head=self.commit_document(text,'invalid metadata '+str(index))
            front='---\n'+text+'---\nBody stays unchanged.\n'
            for fallback in self.modes():
                with self.subTest(sample=index,fallback=fallback),mock.patch.dict(yaml.__dict__):
                    if fallback:yaml.__dict__.pop('CSafeLoader',None)
                    self.planning.committed_document.cache_clear()
                    self.planning.spec_index.cache_clear()
                    with self.assertRaises(yaml.YAMLError):
                        self.planning.committed_document(str(self.repo),head,'document.yaml')
                    with self.assertRaises(yaml.YAMLError):
                        self.planning.spec_index(str(self.repo),head)
                    with self.assertRaises(yaml.YAMLError):
                        self.history.load_current(str(self.repo),'document.yaml')
                    self.assertEqual(self.history.parse_front_matter(front),
                                     ({},'\nBody stays unchanged.\n'))

    def test_registered_current_indexes_keep_identical_typed_content(self):
        plan=yaml.safe_load((ROOT/self.planning.PLAN).read_text(encoding='utf-8'))
        expected=self.planning.validate_edge_indexes(str(ROOT),plan)
        for fallback in self.modes():
            with self.subTest(fallback=fallback),mock.patch.dict(yaml.__dict__):
                if fallback:yaml.__dict__.pop('CSafeLoader',None)
                actual=self.planning.validate_edge_indexes(str(ROOT),plan)
                self.assertEqual(json.dumps(actual,sort_keys=True,ensure_ascii=False),
                                 json.dumps(expected,sort_keys=True,ensure_ascii=False))


class TestBoundPocContractRepair(unittest.TestCase):
    @classmethod
    def git(cls, root, *args):
        return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.STDOUT).decode().strip()

    @staticmethod
    def write(root, path, value):
        target = Path(root,path)
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(yaml.safe_dump(value,allow_unicode=True,sort_keys=False) if isinstance(value,dict) else value,
                          encoding='utf-8',newline='\n')

    @classmethod
    def commit(cls, root, message, *, timestamp=None):
        cls.git(root,'add','.')
        environment = dict(os.environ)
        if timestamp is not None:
            environment.update(GIT_AUTHOR_DATE=timestamp,GIT_COMMITTER_DATE=timestamp)
        subprocess.run(['git','-C',str(root),'commit','--quiet','-m',message],
                       env=environment,check=True,capture_output=True)
        return cls.git(root,'rev-parse','HEAD')

    @staticmethod
    def front_fields(front, fields):
        # Task front matter uses the repository's scalar-line parser, not YAML.
        # Preserve its exact unquoted timestamp/list representation.
        for key,value in fields.items():
            front,count = re.subn(r'^'+re.escape(key)+r':.*$',key+': '+str(value),front,flags=re.M)
            if count != 1:
                raise AssertionError('Missing fixture Task field '+key)
        return front

    @classmethod
    def lifecycle(cls, root, task_id, status, role, base, branch):
        active = yaml.safe_load(Path(root,PROOF.ACTIVE).read_bytes())
        own = next(x for x in active['tasks'] if x['taskId'] == task_id)
        own.update(status=status,agentRole=role,baseSha=base,branch=branch)
        plan = yaml.safe_load(Path(root,PROOF.PLAN).read_bytes())
        next(x for x in plan['foundationTasks'] if x['taskId']==task_id)['status'] = status
        cls.write(root,PROOF.ACTIVE,active)
        cls.write(root,PROOF.PLAN,plan)
        path = Path(root,'specs/tasks/'+task_id+'.md')
        front,body = path.read_text(encoding='utf-8')[4:].split('\n---\n',1)
        front = cls.front_fields(front,dict(status=status,agentRole=role,baseSha=base,workBranch=branch,
                      leaseExpiresAt=own['lease']['expiresAt']))
        cls.write(root,'specs/tasks/'+task_id+'.md','---\n'+front+'\n---\n'+body)

    @classmethod
    def authority_timestamp(cls, seconds):
        # These isolated commits model the original authority's history. Their
        # integration times must remain inside its real historical lease even
        # when this test runs after that lease has expired.
        observed = cls.authority_registered_at+timedelta(seconds=seconds)
        assert cls.authority_acquired_at <= observed < cls.authority_expires_at
        return observed.isoformat()

    @classmethod
    def setUpClass(cls):
        # Start from the actual immutable intent and canonical reservation.
        # Subsequent commits are isolated test history, never production proof.
        cls.temporary = tempfile.TemporaryDirectory(prefix='guize-poc-admission-')
        cls.fixture = Path(cls.temporary.name,'fixture')
        subprocess.run(['git','clone','--shared','--quiet',str(ROOT),str(cls.fixture)],check=True,capture_output=True)
        cls.git(cls.fixture,'checkout','--detach',RESERVATION_MAIN)
        cls.git(cls.fixture,'config','user.email','test@example.com')
        cls.git(cls.fixture,'config','user.name','Bound repair test')
        cls.git(cls.fixture,'config','core.autocrlf','false')
        authority = PROOF.entry_at(str(cls.fixture),RESERVATION_MAIN,'OPS-013')
        cls.authority_registered_at = datetime.fromtimestamp(
            int(cls.git(cls.fixture,'show','-s','--format=%ct',RESERVATION_MAIN)),timezone.utc)
        cls.authority_acquired_at = datetime.fromisoformat(authority['lease']['acquiredAt'].replace('Z','+00:00'))
        cls.authority_expires_at = datetime.fromisoformat(authority['lease']['expiresAt'].replace('Z','+00:00'))
        cls.lifecycle(cls.fixture,'OPS-013','in_progress','implementer',RESERVATION_MAIN,'chore/OPS-013-contract-repair-admission')
        cls.activation = cls.commit(cls.fixture,'OPS-013 fixture metadata activation',timestamp=cls.authority_timestamp(1))
        with Path(cls.fixture,'AGENTS.md').open('a',encoding='utf-8') as stream:
            stream.write('\nTest fixture nonempty registered implementation.\n')
        cls.code = cls.commit(cls.fixture,'OPS-013 fixture implementation (#2001)',timestamp=cls.authority_timestamp(2))
        cls.lifecycle(cls.fixture,'OPS-013','review','reviewer',cls.code,'chore/OPS-013-fixture-review')
        cls.review = cls.commit(cls.fixture,'OPS-013 independent fixture Review (#2002)',timestamp=cls.authority_timestamp(3))
        cls.lifecycle(cls.fixture,'OPS-013','completed','integrator',cls.review,'chore/OPS-013-fixture-completion')
        plan = yaml.safe_load(Path(cls.fixture,PROOF.PLAN).read_bytes())
        next(x for x in plan['foundationTasks'] if x['taskId']=='OPS-013').update(completionRef='PR-2001',mergeCommit=cls.code)
        active = yaml.safe_load(Path(cls.fixture,PROOF.ACTIVE).read_bytes())
        active['tasks'] = [x for x in active['tasks'] if x['taskId'] != 'OPS-013']
        cls.write(cls.fixture,PROOF.PLAN,plan)
        cls.write(cls.fixture,PROOF.ACTIVE,active)
        cls.completed = cls.commit(cls.fixture,'OPS-013 fixture normal Completion (#2003)',timestamp=cls.authority_timestamp(4))

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.working = tempfile.TemporaryDirectory(prefix='guize-poc-repair-case-')
        self.addCleanup(self.working.cleanup)
        self.repo = Path(self.working.name,'repo')
        subprocess.run(['git','clone','--shared','--quiet',str(self.fixture),str(self.repo)],check=True,capture_output=True)
        self.git(self.repo,'checkout','--detach',self.completed)
        self.git(self.repo,'config','user.email','test@example.com')
        self.git(self.repo,'config','user.name','Bound repair case')
        self.git(self.repo,'config','core.autocrlf','false')
        original = PROOF.entry_at(str(self.repo),RESERVATION_MAIN,'OPS-013')
        now = datetime.now(timezone.utc).replace(microsecond=0)
        self.entry = copy.deepcopy(original)
        self.entry.update(taskId='OPS-014',programTaskId='OPS-014',issue=2004,title='Bound contract repair',
            branch='chore/OPS-014-contract-repair',baseSha=self.completed,dependsOn=['OPS-013'],
            handoffPath='evidence/OPS-014/handoff.md',
            exclusivePaths=sorted(PROOF.REPAIR_PATHS),integrationOrder=10,
            lease={'acquiredAt':(now-timedelta(minutes=1)).isoformat().replace('+00:00','Z'),
                   'expiresAt':(now+timedelta(days=1)).isoformat().replace('+00:00','Z')})

    def claims(self, *, base=None, entry=None):
        return PROOF.prove_claims(str(self.repo),'OPS-014',entry or self.entry,base or self.completed)

    def register(self, *, contract_edit=False, timestamp=None):
        plan = yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
        plan['foundationTasks'].append(dict(taskId='OPS-014',title=self.entry['title'],status='reserved',completionRef='ISSUE-2004',mergeCommit=None))
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        active['tasks'].append(self.entry)
        self.write(self.repo,PROOF.PLAN,plan)
        self.write(self.repo,PROOF.ACTIVE,active)
        text = Path(self.repo,'specs/tasks/OPS-013.md').read_text(encoding='utf-8')
        front,body = text[4:].split('\n---\n',1)
        front = self.front_fields(front,dict(id='OPS-014',titleZh=self.entry['title'],status='reserved',issue=2004,
            agentRole='coordinator',baseSha=self.completed,workBranch=self.entry['branch'],
            evidencePath='evidence/OPS-014',programTaskId='OPS-014',dependsOn='OPS-013',
            handoffPath='evidence/OPS-014/handoff.md',integrationOrder=10,
            leaseExpiresAt=self.entry['lease']['expiresAt']))
        start = body.index('## 独占写范围\n')
        end = body.index('\n## ',start+4)
        body = body[:start]+'## 独占写范围\n\n'+''.join('- `'+p+'`\n' for p in sorted(PROOF.REPAIR_PATHS))+body[end:]
        self.write(self.repo,'specs/tasks/OPS-014.md','---\n'+front+'\n---\n'+body)
        self.write(self.repo,'evidence/OPS-014/handoff.md','# Fixture handoff\n')
        if contract_edit:
            with Path(self.repo,'specs/poc/check_program.py').open('a',encoding='utf-8') as stream:
                stream.write('\n# premature fixture contract edit\n')
        return self.commit(self.repo,'OPS-014 fixture metadata reservation (#2004)',timestamp=timestamp)

    def test_actual_uncompleted_authority_cannot_grant_scope(self):
        with self.assertRaisesRegex(PROOF.AdmissionError,'not normally completed'):
            PROOF.authority(str(self.repo),RESERVATION_MAIN)

    def test_completed_authority_admits_only_declared_prospective_reservation(self):
        self.assertEqual(self.claims(),PROOF.REPAIR_PATHS)

    def test_candidate_or_sibling_completion_is_not_projected_into_base(self):
        entry = dict(self.entry,baseSha=RESERVATION_MAIN)
        with self.assertRaisesRegex(PROOF.AdmissionError,'not normally completed'):
            self.claims(base=RESERVATION_MAIN,entry=entry)

    def test_task_id_or_missing_repository_context_does_not_grant_scope(self):
        self.assertEqual(PROOF.authenticated_claims(None,'OPS-014',self.entry,self.completed),set())
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-099',self.entry,self.completed),set())
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-014',{},self.completed),set())

    def test_widened_claims_are_rejected(self):
        for extra in ['specs/poc/**','scripts/**','specs/designs/module-ownership.yaml']:
            with self.subTest(extra=extra), self.assertRaisesRegex(PROOF.AdmissionError,'exact declared paths'):
                self.claims(entry=dict(self.entry,exclusivePaths=self.entry['exclusivePaths']+[extra]))

    def test_nonindependent_or_unassigned_roles_are_rejected(self):
        for role in [self.entry['implementer'],'unassigned']:
            with self.subTest(role=role), self.assertRaisesRegex(PROOF.AdmissionError,'independent roles'):
                self.claims(entry=dict(self.entry,reviewer=role))

    def test_expired_and_overlong_leases_are_rejected(self):
        now = datetime.now(timezone.utc)
        for left,right in [(now-timedelta(days=2),now-timedelta(days=1)),(now-timedelta(minutes=1),now+timedelta(days=8))]:
            with self.subTest(end=right), self.assertRaisesRegex(PROOF.AdmissionError,'lease is invalid'):
                self.claims(entry=dict(self.entry,lease={'acquiredAt':left.isoformat(),'expiresAt':right.isoformat()}))

    def test_unregistered_working_state_is_rejected(self):
        with self.assertRaisesRegex(PROOF.AdmissionError,'Unregistered repair cannot implement'):
            self.claims(entry=dict(self.entry,status='in_progress',agentRole='implementer'))

    def test_worktree_intent_does_not_override_committed_authority(self):
        self.write(self.repo,PROOF.INTENT,'{}\n')
        self.assertEqual(self.claims(),PROOF.REPAIR_PATHS)

    def test_committed_authority_tamper_is_rejected(self):
        self.write(self.repo,PROOF.INTENT,'{}\n')
        tampered = self.commit(self.repo,'fixture altered immutable intent')
        with self.assertRaisesRegex(PROOF.AdmissionError,'intent changed'):
            self.claims(base=tampered,entry=dict(self.entry,baseSha=tampered))

    def test_changed_original_contract_baseline_is_rejected(self):
        with Path(self.repo,'specs/poc/check_program.py').open('a',encoding='utf-8') as stream:
            stream.write('\n# fixture different contract before reservation\n')
        altered = self.commit(self.repo,'fixture old contract differs')
        with self.assertRaisesRegex(PROOF.AdmissionError,'approved contract'):
            self.claims(base=altered,entry=dict(self.entry,baseSha=altered))

    def test_real_original_repair_registration_is_required_for_working_claims(self):
        registration = self.register()
        working = dict(self.entry,status='in_progress',agentRole='implementer',baseSha=registration)
        self.assertEqual(self.claims(base=registration,entry=working),PROOF.REPAIR_PATHS)

    def test_original_registration_cannot_already_edit_contract(self):
        registration = self.register(contract_edit=True)
        with self.assertRaisesRegex(PROOF.AdmissionError,'not metadata-only'):
            self.claims(base=registration)

    def test_active_program_does_not_authorize_contract_change(self):
        registration = self.register()
        with Path(self.repo,'specs/poc/check_program.py').open('a',encoding='utf-8') as stream:
            stream.write('\n# fixture active-contract edit\n')
        code = self.commit(self.repo,'OPS-014 fixture premature code')
        errors = []
        PROOF.validate_repair_changes(str(self.repo),registration,code,'OPS-014',PROOF.REPAIR_PATHS,errors)
        self.assertTrue(any('preceding unchanged frozen' in e for e in errors),errors)

    def test_high_risk_capacity_is_not_added_by_authorization(self):
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        peer = dict(self.entry,taskId='OPS-099',programTaskId='OPS-099',exclusivePaths=['scripts/other-repair.py'])
        active['tasks'].append(peer)
        self.write(self.repo,PROOF.ACTIVE,active)
        crowded = self.commit(self.repo,'fixture existing independent high-risk lease')
        with self.assertRaisesRegex(PROOF.AdmissionError,'capacity'):
            self.claims(base=crowded,entry=dict(self.entry,baseSha=crowded))

    def test_declared_frozen_recovery_precedes_actual_contract_edit(self):
        registration = self.register()
        plan = yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
        plan.update(status='frozen',recovery=dict(taskId='OPS-014',reason='Fixture real completed contract recovery',
            affectedTasks=['GZ-021'],sourceCommit=registration,
            frozenAt=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z'),
            verificationPath='evidence/OPS-014/recovery-proof.json'))
        self.write(self.repo,PROOF.PLAN,plan)
        frozen = self.commit(self.repo,'OPS-014 fixture independent metadata freeze')
        self.lifecycle(self.repo,'OPS-014','in_progress','implementer',frozen,self.entry['branch'])
        activation = self.commit(self.repo,'OPS-014 fixture separate metadata activation')
        with Path(self.repo,'specs/poc/check_program.py').open('a',encoding='utf-8') as stream:
            stream.write('\n# fixture registered frozen contract repair\n')
        code = self.commit(self.repo,'OPS-014 fixture repair after freeze')
        errors = []
        PROOF.validate_repair_changes(str(self.repo),activation,code,'OPS-014',PROOF.REPAIR_PATHS,errors)
        self.assertEqual(errors,[])

    def test_false_parent_baseline_cannot_reserve_repair(self):
        with self.assertRaisesRegex(PROOF.AdmissionError,'Unregistered repair'):
            self.claims(entry=dict(self.entry,baseSha=RESERVATION_MAIN))

    def test_intermediate_claim_expansion_is_rejected_after_restoration(self):
        self.register()
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        own = next(x for x in active['tasks'] if x['taskId']=='OPS-014')
        own['exclusivePaths'] = own['exclusivePaths']+['scripts/**']
        self.write(self.repo,PROOF.ACTIVE,active)
        self.commit(self.repo,'OPS-014 fixture impermissible intermediate claim')
        own['exclusivePaths'] = list(self.entry['exclusivePaths'])
        self.write(self.repo,PROOF.ACTIVE,active)
        restored = self.commit(self.repo,'OPS-014 fixture restored final claims')
        with self.assertRaisesRegex(PROOF.AdmissionError,'exact declared paths'):
            self.claims(base=restored)

    def test_rename_keeps_both_paths_and_cannot_hide_active_contract_change(self):
        registration = self.register()
        destination = 'evidence/OPS-014/renamed-contract.py'
        self.git(self.repo,'mv','specs/poc/check_program.py',destination)
        renamed = self.commit(self.repo,'OPS-014 fixture contract rename into Evidence')
        paths = PROOF.changed(str(self.repo),registration,renamed)
        self.assertIn('specs/poc/check_program.py',paths)
        self.assertIn(destination,paths)
        errors = []
        PROOF.validate_repair_changes(str(self.repo),registration,renamed,'OPS-014',paths,errors)
        self.assertTrue(errors)

    def test_original_diagnostic_evidence_cannot_change_after_registration(self):
        Path(self.repo,'evidence/OPS-013/unsatisfiable-response.bin').write_bytes(b'')
        altered = self.commit(self.repo,'fixture altered the declared original 416 response')
        with self.assertRaisesRegex(PROOF.AdmissionError,'defect evidence changed'):
            self.claims(base=altered,entry=dict(self.entry,baseSha=altered))

    def test_completion_without_independent_review_does_not_grant_authority(self):
        self.git(self.repo,'checkout','--detach',self.code)
        for name in [PROOF.PLAN,PROOF.ACTIVE,'specs/tasks/OPS-013.md']:
            self.write(self.repo,name,PROOF.blob(str(self.repo),self.completed,name).decode())
        premature = self.commit(self.repo,'OPS-013 fixture direct Completion without Review',timestamp=self.authority_timestamp(3))
        with self.assertRaisesRegex(PROOF.AdmissionError,'independent Review'):
            self.claims(base=premature,entry=dict(self.entry,baseSha=premature))

    def test_authority_does_not_change_ordinary_or_legacy_claim_results(self):
        guards = PROOF.history_module().RECOVERY
        ownership = {'modules':[{'id':'MOD-GOV','ownedPaths':['scripts/**']} ]}
        entry = dict(self.entry,taskId='OPS-099',programTaskId='OPS-099',exclusivePaths=['specs/poc/check_program.py'])
        self.assertFalse(guards.foundation_claims_valid(str(self.repo),'OPS-099',entry,ownership,self.completed))
        legacy = dict(entry,taskId='GZ-014',exclusivePaths=['AGENTS.md'])
        self.assertTrue(guards.foundation_claims_valid(str(self.repo),'GZ-014',legacy,ownership,self.completed))

    def test_historical_reservation_remains_valid_after_expiry_and_renewal(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        utc = lambda value: value.isoformat().replace('+00:00','Z')
        self.entry['lease'] = dict(acquiredAt=utc(now-timedelta(minutes=1)),
                                  expiresAt=utc(now+timedelta(minutes=10)))
        original = copy.deepcopy(self.entry)
        registration = self.register()
        renewed = copy.deepcopy(original)
        renewed['lease'] = dict(acquiredAt=utc(now+timedelta(minutes=5)),
                                expiresAt=utc(now+timedelta(days=1)))
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        next(x for x in active['tasks'] if x['taskId']=='OPS-014')['lease'] = renewed['lease']
        self.write(self.repo,PROOF.ACTIVE,active)
        task = Path(self.repo,'specs/tasks/OPS-014.md')
        front,body = task.read_text(encoding='utf-8')[4:].split('\n---\n',1)
        front = self.front_fields(front,dict(leaseExpiresAt=renewed['lease']['expiresAt']))
        self.write(self.repo,'specs/tasks/OPS-014.md','---\n'+front+'\n---\n'+body)
        renewal = self.commit(self.repo,'OPS-014 fixture metadata-only lease renewal',
                              timestamp=utc(now+timedelta(minutes=6)))

        class AfterOriginalExpiry(datetime):
            @classmethod
            def now(cls, tz=None):
                return (now+timedelta(minutes=20)).astimezone(tz)

        # Simulate later audit time without changing any machine clock. The
        # original and renewed snapshots retain their real Git timestamps.
        with mock.patch.object(PROOF,'datetime',AfterOriginalExpiry):
            self.assertEqual(PROOF.prove_claims(str(self.repo),'OPS-014',original,
                             self.completed,observed_ref=registration),PROOF.REPAIR_PATHS)
            self.assertEqual(self.claims(base=renewal,entry=renewed),PROOF.REPAIR_PATHS)
            with self.assertRaisesRegex(PROOF.AdmissionError,'lease is invalid'):
                self.claims(entry=original)

    def integrated_authority(self, *, role='integrator', forge_task_role=False):
        self.git(self.repo,'checkout','--detach',self.activation)
        self.lifecycle(self.repo,'OPS-013','review','reviewer',self.activation,
                       'chore/OPS-013-fixture-review-baseline')
        baseline = self.commit(self.repo,'OPS-013 fixture review baseline (#2002)',timestamp=self.authority_timestamp(2))
        # The source includes separately registered implementation and Review
        # commits. Retain it under a ref even though the integration is squash.
        self.git(self.repo,'branch','fixture-reviewed-source',self.review)
        squash = subprocess.run(['git','-C',str(self.repo),'merge','--squash',self.review],
                                capture_output=True)
        if squash.returncode:
            conflicts = set(self.git(self.repo,'diff','--name-only','--diff-filter=U').splitlines())
            self.assertTrue(conflicts)
            self.assertLessEqual(conflicts,{PROOF.PLAN,PROOF.ACTIVE,'specs/tasks/OPS-013.md'})
        for path in [PROOF.PLAN,PROOF.ACTIVE,'specs/tasks/OPS-013.md']:
            self.write(self.repo,path,PROOF.blob(str(self.repo),baseline,path).decode())
        self.lifecycle(self.repo,'OPS-013','integration',role,baseline,
                       'chore/OPS-013-fixture-integration')
        if forge_task_role:
            path = 'specs/tasks/OPS-013.md'
            text = Path(self.repo,path).read_text(encoding='utf-8')
            self.write(self.repo,path,text.replace('agentRole: integrator','agentRole: reviewer'))
        implementation = self.commit(self.repo,'OPS-013 fixture reviewed source integration (#2001)',timestamp=self.authority_timestamp(4))
        self.assertEqual(PROOF.blob(str(self.repo),implementation,'AGENTS.md'),
                         PROOF.blob(str(self.repo),self.review,'AGENTS.md'))
        self.lifecycle(self.repo,'OPS-013','completed','integrator',implementation,
                       'chore/OPS-013-fixture-completion')
        plan = yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
        next(x for x in plan['foundationTasks'] if x['taskId']=='OPS-013').update(
            completionRef='PR-2001',mergeCommit=implementation)
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        active['tasks'] = [x for x in active['tasks'] if x['taskId']!='OPS-013']
        self.write(self.repo,PROOF.PLAN,plan)
        self.write(self.repo,PROOF.ACTIVE,active)
        return self.commit(self.repo,'OPS-013 fixture immediate normal Completion (#2003)',timestamp=self.authority_timestamp(5))

    def test_reviewed_integration_can_complete_without_extra_review_commit(self):
        completed = self.integrated_authority()
        self.assertEqual(self.claims(base=completed,entry=dict(self.entry,baseSha=completed)),
                         PROOF.REPAIR_PATHS)

    def test_implementation_role_cannot_impersonate_integrator_review(self):
        completed = self.integrated_authority(role='implementer')
        with self.assertRaisesRegex(PROOF.AdmissionError,'independent Review'):
            self.claims(base=completed,entry=dict(self.entry,baseSha=completed))

    def test_integration_label_does_not_bypass_normal_history_binding(self):
        completed = self.integrated_authority(forge_task_role=True)
        with self.assertRaisesRegex(PROOF.AdmissionError,'Normal authority Foundation history rejected'):
            self.claims(base=completed,entry=dict(self.entry,baseSha=completed))

    def test_fractional_acquisition_uses_only_historical_git_second_tolerance(self):
        observed = datetime.now(timezone.utc).replace(microsecond=0)
        utc = lambda value:value.isoformat().replace('+00:00','Z')
        self.entry['lease'] = dict(acquiredAt=utc(observed+timedelta(microseconds=500000)),
                                  expiresAt=utc(observed+timedelta(days=1)))
        original = copy.deepcopy(self.entry)
        registration = self.register(timestamp=utc(observed))

        class AtGitSecond(datetime):
            @classmethod
            def now(cls, tz=None):
                return observed.astimezone(tz)

        with mock.patch.object(PROOF,'datetime',AtGitSecond):
            # A half-second future lease remains invalid for wall-clock admission.
            with self.assertRaisesRegex(PROOF.AdmissionError,'lease is invalid'):
                self.claims(entry=original)
            # Git loses only fractional precision, never a whole second or expiry.
            for lease in [dict(acquiredAt=utc(observed+timedelta(seconds=1)),expiresAt=utc(observed+timedelta(days=1))),
                          dict(acquiredAt=utc(observed-timedelta(seconds=1)),expiresAt=utc(observed))]:
                with self.subTest(lease=lease),self.assertRaisesRegex(PROOF.AdmissionError,'lease is invalid'):
                    PROOF.prove_claims(str(self.repo),'OPS-014',dict(original,lease=lease),
                                       self.completed,observed_ref=registration)
            self.assertEqual(PROOF.prove_claims(str(self.repo),'OPS-014',original,
                             self.completed,observed_ref=registration),PROOF.REPAIR_PATHS)
        renewed = copy.deepcopy(original)
        renewed['lease']['acquiredAt'] = utc(observed+timedelta(seconds=1,microseconds=500000))
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        next(x for x in active['tasks'] if x['taskId']=='OPS-014')['lease'] = renewed['lease']
        self.write(self.repo,PROOF.ACTIVE,active)
        renewal = self.commit(self.repo,'OPS-014 fixture fractional metadata renewal',
                              timestamp=utc(observed+timedelta(seconds=1)))

        class AfterRenewal(datetime):
            @classmethod
            def now(cls, tz=None):
                return (observed+timedelta(seconds=2)).astimezone(tz)

        with mock.patch.object(PROOF,'datetime',AfterRenewal):
            self.assertEqual(self.claims(base=renewal,entry=renewed),PROOF.REPAIR_PATHS)

    def test_intent_edit_and_restoration_after_successor_registration_is_rejected(self):
        registration = self.register()
        original = PROOF.blob(str(self.repo),registration,PROOF.INTENT)
        self.write(self.repo,PROOF.INTENT,'{}\n')
        self.commit(self.repo,'OPS-014 fixture forbidden post-registration intent edit')
        Path(self.repo,PROOF.INTENT).write_bytes(original)
        restored = self.commit(self.repo,'OPS-014 fixture restored intent does not erase history')
        with self.assertRaisesRegex(PROOF.AdmissionError,'intent changed'):
            self.claims(base=restored)

    def test_diagnostic_edit_after_successor_registration_is_rejected(self):
        self.register()
        Path(self.repo,'evidence/OPS-013/unsatisfiable-response.bin').write_bytes(b'altered diagnostic\n')
        altered = self.commit(self.repo,'OPS-014 fixture forbidden post-registration diagnostic edit')
        with self.assertRaisesRegex(PROOF.AdmissionError,'defect evidence changed'):
            self.claims(base=altered)


class TestSourceCiMaintenanceAdmission(unittest.TestCase):
    git = staticmethod(TestBoundPocContractRepair.git)
    write = staticmethod(TestBoundPocContractRepair.write)
    commit = staticmethod(TestBoundPocContractRepair.commit)

    def test_source_ci_maintenance_restores_scope_only_after_canonical_repair(self):
        with tempfile.TemporaryDirectory(prefix='guize-ci-scope-restoration-') as directory:
            root = Path(directory)
            self.git(root, 'init', '--quiet', '-b', 'main')
            self.git(root, 'config', 'user.email', 'fixture@example.invalid')
            self.git(root, 'config', 'user.name', 'CI scope restoration fixture')
            self.git(root, 'config', 'core.autocrlf', 'false')
            task = 'OPS-036'
            original = ['specs/poc/check_program.py', 'specs/poc/test_program.py']
            task_file = 'specs/tasks/OPS-036.md'
            handoff_file = 'evidence/OPS-036/handoff.md'
            governance_file = 'scripts/ci-check.py'
            owner = {'taskId': task, 'status': 'review', 'agentRole': 'reviewer', 'exclusivePaths': original}
            registry = {'policy': {'maxActiveTasks': 3, 'maxHighRiskTasks': 1}, 'tasks': [owner]}
            self.write(root, PROOF.ACTIVE, registry)
            for path in (*original, task_file, handoff_file):
                self.write(root, path, 'Existing fixture content\n')
            base = self.commit(root, 'Original repair scope')
            self.git(root, 'checkout', '--quiet', '--detach', base)
            active = dict(owner, status='integration', agentRole='integrator', branch='chore/OPS-036-ci-maintenance-admission',
                          baseSha=base, exclusivePaths=[governance_file])
            self.write(root, PROOF.ACTIVE, dict(registry, tasks=[active]))
            intent = {
                'maintenanceScope': [governance_file],
                'originalScope': original,
                'protectedBlobs': {path: self.git(root, 'rev-parse', base + ':' + path) for path in original},
            }
            raw = json.dumps(intent, sort_keys=True)
            self.write(root, PROOF.SOURCE_CI_INTENT, raw)
            registration = self.commit(root, 'Exact maintenance metadata')
            self.git(root, 'switch', 'main')
            self.git(root, 'merge', '--quiet', '--no-ff', '--no-edit', registration)
            admitted = self.git(root, 'rev-parse', 'HEAD')
            self.git(root, 'update-ref', 'refs/remotes/origin/main', base)

            def restore(parent):
                self.git(root, 'checkout', '--quiet', '--detach', parent)
                entry = dict(active, exclusivePaths=original, baseSha=parent, branch=PROOF.SOURCE_CI_CLOSE_BRANCH)
                self.write(root, PROOF.ACTIVE, dict(registry, tasks=[entry]))
                self.write(root, task_file, 'Restored original scope\n')
                self.write(root, handoff_file, 'Restoration handoff\n')
                return self.commit(root, 'Separate restoration metadata')

            approved_bytes = 'Approved CI change\n'
            self.write(root, governance_file, approved_bytes)
            approved_oid = self.git(root, 'hash-object', str(root / governance_file))
            (root / governance_file).unlink()
            with mock.patch.multiple(PROOF, SOURCE_CI_BASE=base, SOURCE_CI_REGISTRATION=registration,
                                     SOURCE_CI_INTENT_DIGEST=hashlib.sha256(raw.encode()).hexdigest(),
                                     SOURCE_CI_REPAIR_BLOBS={governance_file: approved_oid}):
                self.assertEqual(PROOF.source_ci_maintenance_nodes(str(root), base), set())
                with self.assertRaisesRegex(PROOF.AdmissionError, 'actual first-parent main'):
                    PROOF.source_ci_maintenance_nodes(str(root), admitted)
                self.git(root, 'update-ref', 'refs/remotes/origin/main', admitted)
                self.assertEqual(PROOF.source_ci_maintenance_nodes(str(root), admitted), {admitted})
                premature = restore(admitted)
                with self.assertRaisesRegex(PROOF.AdmissionError, 'fixed CI repair'):
                    PROOF.validate_source_ci_maintenance_edge(str(root), admitted, premature, {PROOF.ACTIVE})
                self.git(root, 'checkout', '--quiet', '--detach', admitted)
                self.write(root, PROOF.ACTIVE, dict(registry, tasks=[]))
                released = self.commit(root, 'Premature release metadata')
                with self.assertRaisesRegex(PROOF.AdmissionError, 'restore the original POC scope'):
                    PROOF.validate_source_ci_maintenance_edge(str(root), admitted, released, {PROOF.ACTIVE})

                self.git(root, 'checkout', '--quiet', '--detach', admitted)
                implementing = dict(active, branch=PROOF.SOURCE_CI_IMPLEMENTATION_BRANCH, baseSha=admitted)
                self.write(root, PROOF.ACTIVE, dict(registry, tasks=[implementing]))
                premature_activation = self.commit(root, 'Switch branches without the repair')
                self.git(root, 'update-ref', 'refs/remotes/origin/main', premature_activation)
                with self.assertRaisesRegex(PROOF.AdmissionError, 'lacks its reviewed repair'):
                    PROOF.source_ci_maintenance_nodes(str(root), premature_activation)

                self.git(root, 'checkout', '--quiet', '--detach', admitted)
                self.write(root, PROOF.ACTIVE, dict(registry, tasks=[implementing]))
                self.write(root, governance_file, approved_bytes)
                implementation = self.commit(root, 'Implement the reviewed CI change')
                self.git(root, 'update-ref', 'refs/remotes/origin/main', implementation)
                restored = restore(implementation)
                self.assertEqual(PROOF.source_ci_maintenance_nodes(str(root), restored), {admitted, implementation})
                PROOF.validate_source_ci_maintenance_edge(str(root), implementation, restored, {PROOF.ACTIVE})
                self.git(root, 'update-ref', 'refs/remotes/origin/main', restored)
                self.write(root, PROOF.ACTIVE, dict(registry, tasks=[active]))
                reopened = self.commit(root, 'Try to reopen the completed CI scope')
                self.git(root, 'update-ref', 'refs/remotes/origin/main', reopened)
                with self.assertRaisesRegex(PROOF.AdmissionError, 'cannot re-enter'):
                    PROOF.source_ci_maintenance_nodes(str(root), reopened)

    def test_recorded_ci_maintenance_requires_actual_activation_implementation_and_restoration(self):
        with tempfile.TemporaryDirectory(prefix='guize-recorded-ci-maintenance-') as directory:
            root = Path(directory)
            self.git(root, 'init', '--quiet', '-b', 'main')
            self.git(root, 'config', 'user.email', 'fixture@example.invalid')
            self.git(root, 'config', 'user.name', 'Recorded CI maintenance fixture')
            self.git(root, 'config', 'core.autocrlf', 'false')
            task = 'OPS-040'
            task_file = f'specs/tasks/{task}.md'
            evidence = f'evidence/{task}/handoff.md'
            original = sorted(PROOF.RECORDED_QUALIFICATION.paths)
            claims = sorted(PROOF.RECORDED_CI_PATHS)
            lease = {'acquiredAt': '2026-01-01T00:00:00Z', 'expiresAt': '2026-01-08T00:00:00Z'}
            entry = {'taskId': task, 'status': 'review', 'agentRole': 'reviewer',
                     'exclusivePaths': original, 'lease': lease}
            plan = {'status': 'active', 'tasks': [{'taskId': 'GZ-021', 'status': 'completed'}]}
            for path in PROOF.SOURCE_DEPENDENCY_PINS | {PROOF.RECORDED_QUALIFICATION.intent,
                                                        task_file, evidence, *claims}:
                self.write(root, path, 'Original fixture bytes\n')
            self.write(root, PROOF.ACTIVE, {'tasks': [entry]})
            base = self.commit(root, 'Original qualification scope')

            def capture(parent, updates, message):
                self.git(root, 'checkout', '--quiet', '--detach', parent)
                for path, value in updates.items():
                    self.write(root, path, value)
                return self.commit(root, message)

            def integrate(source):
                self.git(root, 'switch', 'main')
                self.git(root, 'merge', '--quiet', '--no-ff', '--no-edit', source)
                merged = self.git(root, 'rev-parse', 'HEAD')
                self.git(root, 'update-ref', 'refs/remotes/origin/main', merged)
                return merged

            waiting = dict(entry, status='blocked', agentRole='integrator', exclusivePaths=claims,
                           baseSha=base, branch='chore/OPS-040-ci-maintenance-blocked-admission')
            raw = json.dumps({'maintenanceClaims': claims, 'unchangedLease': lease})
            admitted = integrate(capture(base, {PROOF.ACTIVE: {'tasks': [waiting]},
                                               PROOF.RECORDED_CI_INTENT: raw}, 'Register maintenance'))
            active = dict(waiting, status='in_progress', agentRole='implementer', baseSha=admitted,
                          branch=PROOF.RECORDED_CI_ACTIVE_BRANCH)
            activation_source = capture(admitted, {PROOF.ACTIVE: {'tasks': [active]}, task_file: admitted},
                                        'Activate maintenance')
            activated = integrate(activation_source)
            with mock.patch.multiple(PROOF, RECORDED_CI_ADMISSION=admitted, RECORDED_CI_ACTIVATION=activated,
                                     RECORDED_CI_INTENT_SHA256=hashlib.sha256(raw.encode()).hexdigest()):
                self.assertEqual(PROOF.recorded_ci_maintenance(str(root), base), (set(), None, None))
                self.assertEqual(PROOF.recorded_ci_maintenance(str(root), activated),
                                 ({admitted, activated}, None, None))
                PROOF.validate_recorded_ci_edge(str(root), admitted, activation_source, {PROOF.ACTIVE})
                premature = capture(activated, {PROOF.ACTIVE: {'tasks': [entry]}}, 'Premature restoration')
                with self.assertRaisesRegex(PROOF.AdmissionError, 'earlier integrated maintenance repair'):
                    PROOF.validate_recorded_ci_edge(str(root), activated, premature, {PROOF.ACTIVE})
                with self.assertRaisesRegex(PROOF.AdmissionError, 'restored on actual main before POC writes'):
                    PROOF.validate_active_recorded_qualification_write(str(root), activated, activated, plan, plan)
                foreign = capture(activated, {**dict.fromkeys(claims, 'Changed fixture bytes\n'),
                                               original[0]: 'Changed protected bytes\n'}, 'Foreign edit')
                with self.assertRaisesRegex(PROOF.AdmissionError, 'cannot write protected inputs'):
                    PROOF.validate_recorded_ci_edge(str(root), activated, foreign, set(claims) | {original[0]})
                implementation_updates = {**dict.fromkeys(claims, 'Changed fixture bytes\n'),
                                          PROOF.ACTIVE: {'tasks': [dict(active, baseSha=activated)]},
                                          task_file: activated}
                source = capture(activated, implementation_updates, 'Maintain CI')
                PROOF.validate_recorded_ci_edge(str(root), activated, source, set(implementation_updates))
                with self.assertRaisesRegex(PROOF.AdmissionError, 'side branch'):
                    PROOF.recorded_ci_maintenance(str(root), source)
                implementation = integrate(source)
                restore_entry = dict(active, branch=PROOF.RECORDED_CI_RESTORE_BRANCH,
                                     baseSha=implementation, exclusivePaths=original)
                restore_files = {PROOF.ACTIVE: {'tasks': [restore_entry]}, task_file: 'Restored scope\n',
                                 evidence: 'Restoration handoff\n', PROOF.RECORDED_CI_RESTORATION: json.dumps({
                                     'schemaVersion': 1, 'taskId': task, 'activation': activated,
                                     'implementation': implementation, 'implementationSource': source,
                                     'implementationTree': self.git(root, 'rev-parse', implementation + '^{tree}'),
                                 })}
                restore_source = capture(implementation, restore_files, 'Restore scope separately')
                PROOF.validate_recorded_ci_edge(str(root), implementation, restore_source, set(restore_files))
                with self.assertRaisesRegex(PROOF.AdmissionError, 'side branch'):
                    PROOF.recorded_ci_maintenance(str(root), restore_source)
                restored = integrate(restore_source)
                self.assertEqual(PROOF.recorded_ci_maintenance(str(root), restored),
                                 ({admitted, activated, implementation}, implementation, restored))
                reopened = capture(restored, {PROOF.ACTIVE: {'tasks': [active]}}, 'Try reopening maintenance')
                with self.assertRaisesRegex(PROOF.AdmissionError, 'cannot reopen'):
                    PROOF.recorded_ci_maintenance(str(root), reopened)
                reverted = capture(reopened, {PROOF.ACTIVE: {'tasks': [restore_entry]}}, 'Hide reopening at tip')
                with self.assertRaisesRegex(PROOF.AdmissionError, 'cannot reopen'):
                    PROOF.validate_recorded_ci_edge(str(root), restored, reverted, set())


class TestFoundationCleanImports(unittest.TestCase):
    """Real, small Git graphs reproduce both POC main-import shapes.

    These are classifier fixtures, not production admission certificates.
    The actual POC source still has to pass its independent complete gates.
    """

    own_task = 'specs/tasks/OPS-014.md'
    peer_task = 'specs/tasks/POC-005.md'
    claims = sorted(PROOF.REPAIR_PATHS)

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args],
                                       stderr=subprocess.STDOUT).decode().strip()

    def write(self, path, value):
        target = self.repo/path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, dict):
            value = yaml.safe_dump(value, allow_unicode=True, sort_keys=False)
        target.write_text(value, encoding='utf-8', newline='\n')

    def commit(self, message):
        self.git('add', '.')
        self.git('commit', '--quiet', '-m', message)
        return self.git('rev-parse', 'HEAD')

    def document(self, ref, path):
        return yaml.safe_load(self.git('show', ref+':'+path))

    def own_row(self, status):
        return dict(taskId='OPS-014', status=status, agentRole='reviewer' if status == 'review' else 'implementer',
                    exclusivePaths=self.claims, sharedPaths=[], issue=2004,
                    implementer='fixture-implementer', reviewer='fixture-reviewer',
                    lease=dict(acquiredAt='2026-10-24T00:00:00Z', expiresAt='2026-10-31T00:00:00Z'))

    def accepted_snapshot(self, status, count):
        plan = self.document(self.common, PROOF.PLAN)
        plan['foundationTasks'] = [dict(taskId='OPS-014', title='Fixture Foundation', status=status,
                                       completionRef='ISSUE-2004', mergeCommit=None)]
        plan['recovery'] = dict(taskId='OPS-014', sourceCommit=self.common, reason='fixture retained recovery')
        active = self.document(self.common, PROOF.ACTIVE)
        active['tasks'].append(self.own_row(status))
        self.write(PROOF.PLAN, plan)
        self.write(PROOF.ACTIVE, active)
        self.write(self.own_task, '---\nid: OPS-014\nstatus: '+status+'\n---\nComplete fixture Task body.\n')
        for index in range(count):
            self.write(f'evidence/OPS-014/{status}-{index:03}.txt', f'Admitted {status} evidence {index}\n')
        for path in self.claims:
            self.write(path, '# Admitted immutable contract repair.\n')
        return self.commit('Fixture admitted main '+status)

    def merge_main(self, incoming, *, resolve_own_task=False, drop_recovery=False):
        previous = self.git('rev-parse', 'HEAD')
        merged = subprocess.run(['git', '-C', str(self.repo), 'merge', '--no-commit', '--no-ff', incoming],
                                capture_output=True)
        self.assertIn(merged.returncode, (0, 1), merged.stderr)
        conflicts = set(self.git('diff', '--name-only', '--diff-filter=U').splitlines())
        self.assertLessEqual(conflicts, {PROOF.PLAN, PROOF.ACTIVE, self.own_task})
        for path, collection in ((PROOF.PLAN, 'tasks'), (PROOF.ACTIVE, 'tasks')):
            actual = self.document(incoming, path)
            peer = next(row for row in self.document(previous, path)[collection] if row['taskId'] == 'POC-005')
            actual[collection] = [peer if row['taskId'] == 'POC-005' else row for row in actual[collection]]
            if path == PROOF.PLAN and drop_recovery:
                actual['recovery'] = None
            self.write(path, actual)
        if resolve_own_task:
            self.write(self.own_task, self.git('show', incoming+':'+self.own_task)+'\n')
        self.git('add', '.')
        self.git('commit', '--quiet', '-m', 'Fixture peer imports admitted main')
        return self.git('rev-parse', 'HEAD')

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='guize-clean-import-')
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        self.git('init', '--quiet', '-b', 'main')
        for key, value in [('user.name', 'Clean import fixture'), ('user.email', 'fixture@example.invalid'),
                           ('core.autocrlf', 'false')]:
            self.git('config', key, value)
        peer = dict(taskId='POC-005', status='reserved', exclusivePaths=['poc/POC-05-metadata-scale/**'])
        self.write(PROOF.PLAN, dict(status='active', recovery=None, foundationTasks=[], tasks=[peer]))
        self.write(PROOF.ACTIVE, dict(tasks=[peer]))
        self.write(PROOF.LEDGER, dict(records=[]))
        self.write(self.peer_task, '---\nid: POC-005\nstatus: reserved\n---\nPeer fixture.\n')
        for path in self.claims:
            self.write(path, '# Original fixture contract.\n')
        self.common = self.commit('Fixture accepted reservation base')
        self.git('switch', '-c', 'peer')
        for path in (PROOF.PLAN, PROOF.ACTIVE):
            value = self.document(self.common, path)
            value['tasks'][0]['status'] = 'in_progress'
            self.write(path, value)
        self.write(self.peer_task, '---\nid: POC-005\nstatus: in_progress\n---\nPeer implementation.\n')
        self.write('poc/POC-05-metadata-scale/fixture.py', '# Actual peer work.\n')
        self.peer_work = self.commit('Fixture independently owned peer work')
        self.git('switch', 'main')
        self.incoming_first = self.accepted_snapshot('in_progress', 143)
        self.incoming_review = self.accepted_snapshot('review', 25)
        self.base = self.incoming_review
        self.git('switch', 'peer')
        self.first_import = self.merge_main(self.incoming_first)
        self.tip = self.merge_main(self.incoming_review)
        self.history = PROOF.history_module()

    def selected(self, *, hint='POC-005', branch='chore/POC-005-fixture', base=None, head='HEAD'):
        base = base or self.base
        before = next((row for row in self.document(base, PROOF.PLAN)['foundationTasks']
                       if row['taskId'] == 'OPS-014'), None)
        after = next(row for row in self.document(head, PROOF.PLAN)['foundationTasks'] if row['taskId'] == 'OPS-014')
        errors = []
        result = self.history.foundation_preflight_needed(str(self.repo), 'OPS-014', base, head,
            before, after, self.document(base, PROOF.ACTIVE), hint, branch, errors)
        self.assertEqual(errors, [])
        return result

    def test_two_admitted_imports_with_all_evidence_contracts_and_mixed_yaml_are_peer_work(self):
        self.assertEqual(self.git('show', '-s', '--format=%P', self.first_import).split()[1], self.incoming_first)
        for hint, branch in [('POC-005', 'chore/POC-005-fixture'), ('', 'main')]:
            with self.subTest(hint=hint, branch=branch):
                self.assertFalse(self.selected(hint=hint, branch=branch))

    def test_actual_foundation_identity_remains_a_positive_signal(self):
        self.assertTrue(self.selected(hint='OPS-014'))
        self.assertTrue(self.selected(hint='', branch='chore/OPS-014-fixture'))

    def test_nonimported_task_evidence_claim_and_complete_own_rows_remain_signals(self):
        cases = [('task', self.own_task), ('evidence', 'evidence/OPS-014/review-000.txt'),
                 ('claim', self.claims[0]), ('registry', PROOF.ACTIVE), ('plan', PROOF.PLAN), ('recovery', PROOF.PLAN)]
        for kind, path in cases:
            with self.subTest(kind=kind):
                self.git('checkout', '--detach', self.tip)
                if kind in {'task', 'evidence', 'claim'}:
                    self.write(path, (self.repo/path).read_text(encoding='utf-8')+'Own local mutation.\n')
                else:
                    value = self.document(self.tip, path)
                    if kind == 'registry':
                        next(row for row in value['tasks'] if row['taskId'] == 'OPS-014')['lease']['expiresAt'] = '2026-11-01T00:00:00Z'
                    elif kind == 'plan':
                        value['foundationTasks'][0]['title'] = 'Hidden own semantic change'
                    else:
                        value['recovery']['reason'] = 'Changed recovery under peer hint'
                    self.write(path, value)
                self.commit('OPS-014 contract edit under a peer hint' if kind == 'claim' else 'Fixture own metadata change under a peer hint')
                self.assertTrue(self.selected())

    def test_temporary_own_change_restored_at_tip_is_not_erased(self):
        raw = (self.repo/self.own_task).read_bytes()
        self.write(self.own_task, 'Temporary forbidden own Task.\n')
        self.commit('Fixture temporary own mutation')
        (self.repo/self.own_task).write_bytes(raw)
        self.commit('Fixture restoration does not erase own history')
        self.assertEqual(self.git('rev-parse', 'HEAD^{tree}'), self.git('rev-parse', self.tip+'^{tree}'))
        self.assertTrue(self.selected())

    def test_conflicted_own_task_resolved_to_incoming_is_not_a_clean_import(self):
        self.git('checkout', '--detach', self.peer_work)
        self.write(self.own_task, 'Own conflicting Task before accepted import.\n')
        previous = self.commit('Fixture own add/add conflict')
        node = self.merge_main(self.incoming_first, resolve_own_task=True)
        self.merge_main(self.incoming_review)
        imports = self.history.clean_synchronization_paths(str(self.repo), node, {self.own_task}, [self.incoming_first])
        self.assertNotIn(self.own_task, imports)
        self.assertTrue(self.selected())
        self.assertNotEqual(previous, self.peer_work)

    def test_unadmitted_secondary_parent_cannot_authorize_its_own_import(self):
        self.assertTrue(self.selected(base=self.common))

    def test_import_cannot_drop_owned_incoming_recovery_then_restore_it(self):
        self.git('checkout', '--detach', self.peer_work)
        missing = self.merge_main(self.incoming_first, drop_recovery=True)
        self.assertTrue(self.selected(head=missing))
        self.merge_main(self.incoming_review)
        self.assertEqual(self.document('HEAD', PROOF.PLAN)['recovery'],
                         self.document(self.base, PROOF.PLAN)['recovery'])
        self.assertTrue(self.selected())

    def test_duplicate_and_unreadable_own_projection_fail_closed(self):
        for broken in ['duplicate', 'unreadable']:
            with self.subTest(broken=broken):
                self.git('checkout', '--detach', self.tip)
                if broken == 'duplicate':
                    value = self.document(self.tip, PROOF.ACTIVE)
                    value['tasks'].append(copy.deepcopy(next(row for row in value['tasks'] if row['taskId'] == 'OPS-014')))
                    self.write(PROOF.ACTIVE, value)
                else:
                    self.write(PROOF.ACTIVE, 'tasks: [broken\n')
                self.commit('Fixture ambiguous own metadata')
                self.assertTrue(self.selected())

    def test_renamed_claim_keeps_both_sides_as_local_work(self):
        renamed = 'poc/POC-05-metadata-scale/renamed-contract.py'
        self.git('mv', self.claims[0], renamed)
        self.commit('OPS-014 claimed-code rename under peer hint')
        paths = self.history.RECOVERY.changed_paths(str(self.repo), self.tip, 'HEAD')
        self.assertIn(self.claims[0], paths)
        self.assertIn(renamed, paths)
        self.assertTrue(self.selected())

    def test_task_blob_line_endings_and_mode_are_real_own_changes(self):
        for kind in ['crlf', 'mode']:
            with self.subTest(kind=kind):
                self.git('checkout', '--detach', self.tip)
                if kind == 'crlf':
                    raw = (self.repo/self.own_task).read_bytes()
                    (self.repo/self.own_task).write_bytes(raw.replace(b'\n', b'\r\n'))
                    self.commit('Fixture raw Task line-ending mutation')
                else:
                    self.git('update-index', '--chmod=+x', self.own_task)
                    self.git('commit', '--quiet', '-m', 'Fixture raw Task mode mutation')
                self.assertTrue(self.selected())


class TestSourceCompatibilityRepairAdmission(unittest.TestCase):
    """Real isolated Git graphs; these fixtures never certify project completion."""
    git = classmethod(TestBoundPocContractRepair.git.__func__)
    write = staticmethod(TestBoundPocContractRepair.write)
    commit = classmethod(TestBoundPocContractRepair.commit.__func__)
    front_fields = staticmethod(TestBoundPocContractRepair.front_fields)
    lifecycle = classmethod(TestBoundPocContractRepair.lifecycle.__func__)
    authority_timestamp = classmethod(TestBoundPocContractRepair.authority_timestamp.__func__)
    reservation = 'dcfefbeca496b43d40c4145c751191bdd386375d'

    @classmethod
    def complete_authority(cls, root, code, *, review=True):
        previous = code
        code_seconds = int(cls.git(root,'show','-s','--format=%ct',code))-int(cls.authority_registered_at.timestamp())
        if review:
            cls.lifecycle(root,'OPS-017','review','reviewer',code,'chore/OPS-017-fixture-review')
            previous = cls.commit(root,'OPS-017 fixture independent Review (#2012)',timestamp=cls.authority_timestamp(code_seconds+1))
        cls.lifecycle(root,'OPS-017','completed','integrator',previous,'chore/OPS-017-fixture-completion')
        plan = yaml.safe_load(Path(root,PROOF.PLAN).read_bytes())
        next(x for x in plan['foundationTasks'] if x['taskId']=='OPS-017').update(completionRef='PR-2011',mergeCommit=code)
        active = yaml.safe_load(Path(root,PROOF.ACTIVE).read_bytes())
        active['tasks'] = [x for x in active['tasks'] if x['taskId'] != 'OPS-017']
        cls.write(root,PROOF.PLAN,plan);cls.write(root,PROOF.ACTIVE,active)
        return cls.commit(root,'OPS-017 fixture normal Completion (#2013)',timestamp=cls.authority_timestamp(code_seconds+(2 if review else 1)))

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='guize-source-admission-')
        cls.fixture = Path(cls.temporary.name,'fixture')
        subprocess.run(['git','clone','--local','--quiet',str(ROOT),str(cls.fixture)],check=True,capture_output=True)
        cls.git(cls.fixture,'checkout','--detach',cls.reservation)
        for key,value in [('user.email','test@example.com'),('user.name','Source admission fixture'),('core.autocrlf','false')]:
            cls.git(cls.fixture,'config',key,value)
        authority = PROOF.entry_at(str(cls.fixture),cls.reservation,'OPS-017')
        cls.authority_registered_at = datetime.fromtimestamp(
            int(cls.git(cls.fixture,'show','-s','--format=%ct',cls.reservation)),timezone.utc)
        cls.authority_acquired_at = datetime.fromisoformat(authority['lease']['acquiredAt'].replace('Z','+00:00'))
        cls.authority_expires_at = datetime.fromisoformat(authority['lease']['expiresAt'].replace('Z','+00:00'))
        cls.lifecycle(cls.fixture,'OPS-017','in_progress','implementer',cls.reservation,'chore/OPS-017-fixture-implementation')
        cls.activation = cls.commit(cls.fixture,'OPS-017 fixture separate activation',timestamp=cls.authority_timestamp(1))
        for path in sorted(PROOF.SOURCE_COMPATIBILITY.claims):
            with Path(cls.fixture,path).open('a',encoding='utf-8') as stream:
                stream.write('\n# Fixture nonempty registered implementation coverage.\n')
        cls.code = cls.commit(cls.fixture,'OPS-017 fixture four-claim implementation (#2011)',timestamp=cls.authority_timestamp(2))
        cls.completed = cls.complete_authority(cls.fixture,cls.code)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.working = tempfile.TemporaryDirectory(prefix='guize-source-admission-case-')
        self.addCleanup(self.working.cleanup)
        self.repo = Path(self.working.name,'repo')
        subprocess.run(['git','clone','--local','--quiet',str(self.fixture),str(self.repo)],check=True,capture_output=True)
        self.git(self.repo,'checkout','--detach',self.completed)
        for key,value in [('user.email','test@example.com'),('user.name','Source admission case'),('core.autocrlf','false')]:
            self.git(self.repo,'config',key,value)
        self.entry = copy.deepcopy(PROOF.entry_at(str(self.repo),self.reservation,'OPS-017'))
        now = datetime.now(timezone.utc).replace(microsecond=0)
        utc = lambda value:value.isoformat().replace('+00:00','Z')
        self.entry.update(taskId='OPS-018',programTaskId='OPS-018',issue=2014,title='Fixture versioned compatibility repair',
            branch='chore/OPS-018-fixture-repair',baseSha=self.completed,dependsOn=['OPS-017'],
            handoffPath='evidence/OPS-018/handoff.md',exclusivePaths=sorted(PROOF.SOURCE_COMPATIBILITY.paths),integrationOrder=14,
            lease={'acquiredAt':utc(now-timedelta(minutes=1)),'expiresAt':utc(now+timedelta(days=1))})
        self.audit = PROOF.audit_session()
        self.audit.__enter__()
        self.addCleanup(self.audit.__exit__,None,None,None)

    def claims(self, *, base=None, entry=None, observed=None):
        return PROOF.prove_claims(str(self.repo),'OPS-018',entry or self.entry,base or self.completed,observed_ref=observed)

    def register(self):
        plan = yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
        plan['foundationTasks'].append(dict(taskId='OPS-018',title=self.entry['title'],status='reserved',completionRef='ISSUE-2014',mergeCommit=None))
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes());active['tasks'].append(self.entry)
        self.write(self.repo,PROOF.PLAN,plan);self.write(self.repo,PROOF.ACTIVE,active)
        front,body = Path(self.repo,'specs/tasks/OPS-017.md').read_text(encoding='utf-8')[4:].split('\n---\n',1)
        front = self.front_fields(front,dict(id='OPS-018',titleZh=self.entry['title'],status='reserved',issue=2014,
            agentRole='coordinator',baseSha=self.entry['baseSha'],workBranch=self.entry['branch'],
            evidencePath='evidence/OPS-018',programTaskId='OPS-018',dependsOn='OPS-017',
            handoffPath='evidence/OPS-018/handoff.md',integrationOrder=14,leaseExpiresAt=self.entry['lease']['expiresAt']))
        start = body.index('## 独占写范围\n');end = body.index('\n## ',start+4)
        body = body[:start]+'## 独占写范围\n\n'+''.join('- `'+p+'`\n' for p in sorted(PROOF.SOURCE_COMPATIBILITY.paths))+body[end:]
        self.write(self.repo,'specs/tasks/OPS-018.md','---\n'+front+'\n---\n'+body)
        self.write(self.repo,'evidence/OPS-018/handoff.md','# Synthetic fixture handoff only\n')
        return self.commit(self.repo,'OPS-018 fixture independent metadata reservation (#2014)')

    def test_real_new_authority_admits_exact_five_and_preserves_legacy_configuration(self):
        # Normal-edge reuse must survive a different outer protected endpoint,
        # while actual HEAD ancestry, live files and failed proofs stay fresh.
        history_module = PROOF.history_module()
        with PROOF.audit_session(), mock.patch.object(history_module,'validate_foundations',
                wraps=history_module.validate_foundations) as ordinary:
            self.assertEqual(self.claims(),PROOF.SOURCE_COMPATIBILITY.paths)
            calls = ordinary.call_count
            self.assertGreater(calls,0)
            PROOF.authority(str(self.repo),self.completed,successor='OPS-018')
            self.assertEqual(ordinary.call_count,calls)
            self.git(self.repo,'checkout','--detach',self.reservation)
            try:
                for _ in range(2):
                    with self.assertRaisesRegex(PROOF.AdmissionError,'is not reachable from HEAD'):
                        PROOF.authority(str(self.repo),self.completed,successor='OPS-018')
                self.assertGreater(ordinary.call_count,calls+1)
            finally:
                self.git(self.repo,'checkout','--detach',self.completed)
            # Force an outer miss but reuse the same Completion edge: its
            # current Handoff cannot be supplied by the cached edge proof.
            with PROOF.audit_session():
                PROOF.authority(str(self.repo),self.completed,successor='OPS-018')
                handoff = Path(self.repo,'evidence/OPS-017/handoff.md')
                raw = handoff.read_bytes()
                handoff.unlink()
                try:
                    with self.assertRaisesRegex(PROOF.AdmissionError,'Evidence/Handoff does not exist'):
                        PROOF.authority(str(self.repo),self.completed,protected_through=self.completed,successor='OPS-018')
                finally:
                    handoff.write_bytes(raw)
        with PROOF.audit_session(), mock.patch.object(history_module,'validate_foundations',
                wraps=history_module.validate_foundations) as fresh:
            self.assertEqual(self.claims(),PROOF.SOURCE_COMPATIBILITY.paths)
            self.assertGreater(fresh.call_count,0)
        self.assertEqual(self.claims(),PROOF.SOURCE_COMPATIBILITY.paths)
        self.assertEqual(PROOF.contract('OPS-014').paths,frozenset(PROOF.REPAIR_PATHS))
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-099',self.entry,self.completed),set())
        self.assertEqual(self.claims(),PROOF.SOURCE_COMPATIBILITY.paths)
        # An audit hit must recheck current files even with unchanged commits.
        handoff = Path(self.repo,'evidence/OPS-017/handoff.md')
        raw = handoff.read_bytes()
        handoff.unlink()
        try:
            with self.assertRaisesRegex(PROOF.AdmissionError,'Evidence/Handoff does not exist'):
                self.claims()
        finally:
            handoff.write_bytes(raw)
        self.assertEqual(self.claims(),PROOF.SOURCE_COMPATIBILITY.paths)
        expired = dict(self.entry,lease={'acquiredAt':'2020-01-01T00:00:00Z','expiresAt':'2020-01-02T00:00:00Z'})
        with self.assertRaisesRegex(PROOF.AdmissionError,'lease is invalid'):
            self.claims(entry=expired)
        # Returned mutable intent cannot poison a later hit.
        intent,_ = PROOF.authority(str(self.repo),self.completed,protected_through=self.completed,successor='OPS-018')
        intent['authorityTaskId'] = 'OPS-099'
        self.assertEqual(PROOF.authority(str(self.repo),self.completed,protected_through=self.completed,successor='OPS-018')[0]['authorityTaskId'],'OPS-017')
        # Shared object storage is not an immutable view for audit reuse.
        with tempfile.TemporaryDirectory(prefix='guize-alternate-view-') as temporary:
            borrowed = Path(temporary,'repo')
            subprocess.run(['git','clone','--shared','--quiet',str(self.repo),str(borrowed)],check=True,capture_output=True)
            PROOF.authority(str(borrowed),self.completed,protected_through=self.completed,successor='OPS-018')
            Path(borrowed,'.git/objects/info/alternates').unlink()
            with self.assertRaisesRegex(PROOF.AdmissionError,'Cannot read committed repair authority'):
                PROOF.authority(str(borrowed),self.completed,protected_through=self.completed,successor='OPS-018')

        history = PROOF.chain(str(self.repo),self.completed)
        expected = PROOF._introduction_sequential(str(self.repo),history,'OPS-017')
        run = subprocess.run
        for fault in ['transport','metadata-frame','content-frame']:
            with self.subTest(batchFault=fault):
                def faulty_batch(argv,*args,**kwargs):
                    if '--batch-check' in argv:
                        if fault == 'transport':
                            return subprocess.CompletedProcess(argv,1,b'',b'fixture batch unavailable')
                        if fault == 'metadata-frame':
                            return subprocess.CompletedProcess(argv,0,b'incomplete\n',b'')
                    if '--batch' in argv and fault == 'content-frame':
                        return subprocess.CompletedProcess(argv,0,b'incomplete\n',b'')
                    return run(argv,*args,**kwargs)
                with mock.patch.object(PROOF.subprocess,'run',side_effect=faulty_batch):
                    self.assertEqual(PROOF.introduction(str(self.repo),history,'OPS-017'),expected)

        with tempfile.TemporaryDirectory(prefix='guize-registry-order-') as temporary:
            root = Path(temporary)
            self.git(root,'init','--quiet')
            self.git(root,'config','user.email','test@example.com')
            self.git(root,'config','user.name','Registry reader test')
            self.write(root,PROOF.ACTIVE,'tasks: [\n')
            malformed = self.commit(root,'Fixture earlier malformed Registry')
            Path(root,PROOF.ACTIVE).unlink()
            self.write(root,PROOF.ACTIVE+'/nested.txt','Fixture later tree object\n')
            tree = self.commit(root,'Fixture later Registry path becomes a tree')
            for reader in [PROOF._introduction_sequential,PROOF.introduction]:
                with self.assertRaises(yaml.YAMLError):
                    reader(str(root),[malformed,tree],'OPS-099')

        for middle,message in [(None,'Registry disappeared'),({'tasks':[]},'Repair identity was reintroduced')]:
            with self.subTest(registryMiddle=middle),tempfile.TemporaryDirectory(prefix='guize-registry-return-') as temporary:
                root = Path(temporary)
                self.git(root,'init','--quiet')
                self.git(root,'config','user.email','test@example.com')
                self.git(root,'config','user.name','Registry reader test')
                value = {'tasks':[{'taskId':'OPS-099'}]}
                self.write(root,PROOF.ACTIVE,value)
                present = self.commit(root,'Fixture Registry identity appears')
                if middle is None:
                    Path(root,PROOF.ACTIVE).unlink()
                else:
                    self.write(root,PROOF.ACTIVE,middle)
                absent = self.commit(root,'Fixture Registry identity absent')
                self.write(root,PROOF.ACTIVE,value)
                restored = self.commit(root,'Fixture Registry identity returns with same blob')
                for reader in [PROOF._introduction_sequential,PROOF.introduction]:
                    with self.assertRaisesRegex(PROOF.AdmissionError,message):
                        reader(str(root),[present,absent,restored],'OPS-099')

    def test_original_uncompleted_or_side_completion_cannot_grant_new_scope(self):
        with self.assertRaisesRegex(PROOF.AdmissionError,'not normally completed'):
            self.claims(base=self.reservation,entry=dict(self.entry,baseSha=self.reservation))
        self.assertEqual(PROOF.authenticated_claims(None,'OPS-018',self.entry,self.completed),set())

    def test_flat_intent_requires_exact_paths_parent_kind_and_real_boolean_values(self):
        intent = yaml.safe_load(PROOF.blob(str(self.repo),self.reservation,PROOF.SOURCE_COMPATIBILITY.intent))
        original_parent = PROOF.parent(str(self.repo),self.reservation)
        for key,value in [('kind','one_poc_contract_repair_authorization_intent'),('reservationParent',self.completed),
                          ('repairPaths',sorted(PROOF.REPAIR_PATHS)),('oldIndexStrictRulePreserved','true'),
                          ('historicalExecutionRebindingAllowed',0)]:
            with self.subTest(field=key):
                altered = dict(intent,**{key:value})
                with self.assertRaises(PROOF.AdmissionError):
                    PROOF.approved_paths(str(self.repo),original_parent,altered,PROOF.SOURCE_COMPATIBILITY)

    def test_each_original_target_baseline_is_bound_before_admission(self):
        target = 'docs/18-testing-and-acceptance.md'
        with Path(self.repo,target).open('a',encoding='utf-8') as stream:stream.write('\nPremature fixture target change.\n')
        changed = self.commit(self.repo,'Fixture changed one of five original baseline targets')
        with self.assertRaisesRegex(PROOF.AdmissionError,'approved contract'):
            self.claims(base=changed,entry=dict(self.entry,baseSha=changed))

    def test_missing_cumulative_claim_or_metadata_only_code_reference_is_denied(self):
        self.git(self.repo,'checkout','--detach',self.activation)
        with Path(self.repo,'AGENTS.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture only one claim.\n')
        one = self.commit(self.repo,'OPS-017 fixture incomplete implementation (#2011)',timestamp=self.authority_timestamp(2))
        completed = self.complete_authority(self.repo,one)
        with self.assertRaisesRegex(PROOF.AdmissionError,'complete registered implementation'):
            self.claims(base=completed,entry=dict(self.entry,baseSha=completed))
        self.git(self.repo,'checkout','--detach',self.code)
        self.write(self.repo,'evidence/OPS-017/metadata-only-code-reference.txt','Not an implementation.\n')
        metadata = self.commit(self.repo,'OPS-017 fixture metadata-only claimed code reference (#2011)',timestamp=self.authority_timestamp(3))
        completed = self.complete_authority(self.repo,metadata)
        with self.assertRaisesRegex(PROOF.AdmissionError,'claimed implementation contains only lifecycle metadata or Evidence'):
            self.claims(base=completed,entry=dict(self.entry,baseSha=completed))

    def test_later_real_subset_rework_retains_cumulative_four_claim_coverage(self):
        self.git(self.repo,'checkout','--detach',self.code)
        with Path(self.repo,'AGENTS.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture later nonempty subset rework.\n')
        rework = self.commit(self.repo,'OPS-017 fixture real incremental implementation (#2011)',timestamp=self.authority_timestamp(3))
        completed = self.complete_authority(self.repo,rework)
        self.assertEqual(self.claims(base=completed,entry=dict(self.entry,baseSha=completed)),PROOF.SOURCE_COMPATIBILITY.paths)

    def test_direct_completion_without_independent_review_is_denied(self):
        self.git(self.repo,'checkout','--detach',self.code)
        completed = self.complete_authority(self.repo,self.code,review=False)
        with self.assertRaisesRegex(PROOF.AdmissionError,'independent Review'):
            self.claims(base=completed,entry=dict(self.entry,baseSha=completed))

    def test_new_intent_changed_then_restored_remains_denied(self):
        p = Path(self.repo,PROOF.SOURCE_COMPATIBILITY.intent);raw = p.read_bytes()
        p.write_bytes(raw+b'\n');self.commit(self.repo,'Fixture forbidden new intent edit')
        p.write_bytes(raw);restored = self.commit(self.repo,'Fixture restore cannot erase authorization history')
        with self.assertRaisesRegex(PROOF.AdmissionError,'intent changed'):
            self.claims(base=restored,entry=dict(self.entry,baseSha=restored))

    def test_successor_exact_claims_roles_lease_and_capacity_remain_mandatory(self):
        variants = [dict(self.entry,exclusivePaths=sorted(PROOF.REPAIR_PATHS)),
                    dict(self.entry,sharedPaths=['specs/poc/**']),dict(self.entry,dependsOn=['OPS-013']),
                    dict(self.entry,reviewer=self.entry['implementer']),
                    dict(self.entry,lease={'acquiredAt':'2020-01-01T00:00:00Z','expiresAt':'2020-01-02T00:00:00Z'})]
        for entry in variants:
            with self.subTest(entry=entry):
                with self.assertRaises(PROOF.AdmissionError):self.claims(entry=entry)
        active = yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        other = copy.deepcopy(self.entry);other.update(taskId='OPS-099',programTaskId='OPS-099',exclusivePaths=['scripts/unrelated.py'])
        active['tasks'].append(other);self.write(self.repo,PROOF.ACTIVE,active)
        occupied = self.commit(self.repo,'Fixture another high slot is occupied')
        with self.assertRaisesRegex(PROOF.AdmissionError,'capacity'):
            self.claims(base=occupied,entry=dict(self.entry,baseSha=occupied))

    def frozen_repair(self):
        registration = self.register()
        plan = yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
        plan.update(status='frozen',recovery=dict(taskId='OPS-018',reason='Fixture real completed contract recovery',
            affectedTasks=['GZ-021'],sourceCommit=registration,
            frozenAt=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z'),
            verificationPath='evidence/OPS-018/recovery-proof.json'))
        self.write(self.repo,PROOF.PLAN,plan);frozen = self.commit(self.repo,'OPS-018 fixture preceding metadata freeze')
        self.lifecycle(self.repo,'OPS-018','in_progress','implementer',frozen,self.entry['branch'])
        activation = self.commit(self.repo,'OPS-018 fixture separate metadata activation')
        return registration,frozen,activation

    def test_separate_real_freeze_admits_all_five_paths(self):
        _,_,activation = self.frozen_repair()
        with Path(self.repo,'docs/18-testing-and-acceptance.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture lawful bounded repair.\n')
        code = self.commit(self.repo,'OPS-018 fixture code after preceding freeze')
        errors=[];PROOF.validate_repair_changes(str(self.repo),activation,code,'OPS-018',{'docs/18-testing-and-acceptance.md'},errors)
        self.assertEqual(errors,[])

    def test_same_tip_intent_mutation_is_included_in_observed_protected_audit(self):
        _,_,activation = self.frozen_repair()
        with Path(self.repo,'docs/18-testing-and-acceptance.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture repair plus intent attack.\n')
        p=Path(self.repo,PROOF.SOURCE_COMPATIBILITY.intent);p.write_bytes(p.read_bytes()+b'\n')
        code=self.commit(self.repo,'OPS-018 fixture code and forbidden intent edit in same head')
        errors=[];PROOF.validate_repair_changes(str(self.repo),activation,code,'OPS-018',{'docs/18-testing-and-acceptance.md',PROOF.SOURCE_COMPATIBILITY.intent},errors)
        self.assertTrue(any('intent changed' in error for error in errors),errors)

    def test_actual_no_task_lifecycle_denies_contract_edit_without_preceding_freeze(self):
        registration = self.register()
        self.lifecycle(self.repo,'OPS-018','in_progress','implementer',registration,self.entry['branch'])
        self.commit(self.repo,'OPS-018 fixture working activation without freeze')
        with Path(self.repo,'docs/18-testing-and-acceptance.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture premature repair.\n')
        code=self.commit(self.repo,'OPS-018 fixture illegal active-state contract edit')
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'scripts/check-program-lifecycle-guards.py'),'--repo-root',str(self.repo),
            '--base-ref',registration,'--head-ref',code,'--branch-name',self.entry['branch']],capture_output=True,text=True,encoding='utf-8')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('preceding unchanged frozen recovery event',result.stdout+result.stderr)

    def test_actual_no_task_lifecycle_accepts_real_registered_frozen_repair(self):
        # The fast optional backend must preserve the legacy safe parser's
        # accepted values and rejection, including a pure-Python fallback.
        parser_spec = importlib.util.spec_from_file_location(
            'bound_repair_lifecycle_parser',ROOT/'scripts/check-program-lifecycle-guards.py')
        lifecycle = importlib.util.module_from_spec(parser_spec)
        parser_spec.loader.exec_module(lifecycle)
        metadata = [Path(ROOT,path).read_text(encoding='utf-8') for path in
                    (PROOF.PLAN,PROOF.ACTIVE,PROOF.LEDGER,'specs/designs/module-ownership.yaml')]
        fragments = ['', 'null\n', 'true\n', '[1, two, null]\n',
                     'a: 1\na: 2\n', 'a: &x [1, 2]\nb: *x\n',
                     'name: 归泽\nquoted: "with space"\n',
                     'date: 2026-10-30\n', 'tasks: [\n', 'x: !unknown value\n']
        with tempfile.TemporaryDirectory(prefix='guize-lifecycle-parser-') as parser_root:
            for backend in (lifecycle.SAFE_DOCUMENT_LOADER,yaml.SafeLoader):
                with mock.patch.object(lifecycle,'SAFE_DOCUMENT_LOADER',backend):
                    for index,text in enumerate(metadata+fragments):
                        filename=str(index)+'.yaml'
                        Path(parser_root,filename).write_text(text,encoding='utf-8')
                        try:
                            expected=yaml.safe_load(text)
                        except yaml.YAMLError:
                            self.assertIsNone(lifecycle.load_yaml_text(text))
                            with self.assertRaises(yaml.YAMLError):
                                lifecycle.load_current(parser_root,filename)
                            if index>=len(metadata):
                                self.assertEqual(lifecycle.parse_front('---\n'+text+'\n---\nBody'),{})
                        else:
                            self.assertEqual(lifecycle.load_yaml_text(text),expected)
                            self.assertEqual(lifecycle.load_current(parser_root,filename),expected)
                            if index>=len(metadata):
                                self.assertEqual(lifecycle.parse_front('---\n'+text+'\n---\nBody'),
                                                 expected if isinstance(expected,dict) else {})
                    for text in (None,'','no front matter','---\nunterminated'):
                        self.assertEqual(lifecycle.parse_front(text),{})
        _,frozen,_ = self.frozen_repair()
        with Path(self.repo,'docs/18-testing-and-acceptance.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture real bounded contract repair.\n')
        code=self.commit(self.repo,'OPS-018 fixture valid repair after real freeze')
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'scripts/check-program-lifecycle-guards.py'),
            '--repo-root',str(self.repo),'--base-ref',frozen,'--head-ref',code,'--branch-name',self.entry['branch']],
            capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_wrong_owner_producer_and_post_thaw_edits_remain_denied_for_new_scope(self):
        _,_,activation = self.frozen_repair()
        for mutation in ['owner','producer','thawed']:
            with self.subTest(mutation=mutation):
                self.git(self.repo,'checkout','--detach',activation)
                plan=yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
                if mutation=='owner':plan['recovery']['taskId']='OPS-014'
                elif mutation=='producer':plan['recovery']['affectedTasks']=['GZ-022']
                else:plan['status']='active'
                self.write(self.repo,PROOF.PLAN,plan)
                bad_base=self.commit(self.repo,'OPS-018 fixture wrong preceding recovery '+mutation)
                with Path(self.repo,'docs/18-testing-and-acceptance.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture impermissible recovery.\n')
                code=self.commit(self.repo,'OPS-018 fixture forbidden edit '+mutation)
                errors=[];PROOF.validate_repair_changes(str(self.repo),bad_base,code,'OPS-018',{'docs/18-testing-and-acceptance.md'},errors)
                self.assertTrue(errors,mutation)

    def test_original_new_successor_reservation_cannot_already_edit_frozen_contract(self):
        # Put the target change in the very first registered successor snapshot.
        with Path(self.repo,'docs/18-testing-and-acceptance.md').open('a',encoding='utf-8') as stream:stream.write('\nFixture premature same-reservation code.\n')
        registration=self.register()
        with self.assertRaisesRegex(PROOF.AdmissionError,'metadata-only'):
            self.claims(base=registration)

    def test_intermediate_new_successor_claim_expansion_cannot_be_erased(self):
        self.register()
        active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        own=next(x for x in active['tasks'] if x['taskId']=='OPS-018')
        original=copy.deepcopy(own)
        own['exclusivePaths'].append('specs/poc/policy.yaml')
        self.write(self.repo,PROOF.ACTIVE,active);self.commit(self.repo,'OPS-018 fixture forbidden intermediate expansion')
        own['exclusivePaths']=original['exclusivePaths']
        self.write(self.repo,PROOF.ACTIVE,active);restored=self.commit(self.repo,'OPS-018 fixture restored final claims')
        with self.assertRaisesRegex(PROOF.AdmissionError,'exact declared paths'):
            self.claims(base=restored)

    def test_actual_metadata_only_tip_and_net_empty_restore_audit_authority_intent(self):
        registration=self.register()
        p=Path(self.repo,PROOF.SOURCE_COMPATIBILITY.intent);original=p.read_bytes()
        p.write_bytes(original+b'\n')
        altered=self.commit(self.repo,'OPS-017 fixture forbidden metadata-only authorization correction')
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'scripts/check-program-lifecycle-guards.py'),
            '--repo-root',str(self.repo),'--base-ref',registration,'--head-ref',altered,'--branch-name','chore/OPS-017-fixture-evidence-correction'],
            capture_output=True,text=True,encoding='utf-8')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Authorization intent changed after registration',result.stdout+result.stderr)
        p.write_bytes(original)
        restored=self.commit(self.repo,'OPS-017 fixture restored bytes cannot erase metadata history')
        self.assertEqual(PROOF.changed(str(self.repo),registration,restored),set())
        errors=[];PROOF.validate_repair_changes(str(self.repo),registration,restored,'OPS-018',set(),errors)
        self.assertTrue(any('Authorization intent changed after registration' in error for error in errors),errors)

    def test_clean_peer_import_authenticates_the_admitted_successor_history(self):
        registration=self.register()
        self.git(self.repo,'checkout','--detach',self.activation)
        self.write(self.repo,'evidence/POC-003/peer-import-fixture.txt','Independent peer work before authority Completion.\n')
        self.commit(self.repo,'POC-003 fixture work before completed authority',timestamp=self.authority_timestamp(2))
        self.git(self.repo,'merge','--no-ff','--no-edit',registration)
        imported=self.git(self.repo,'rev-parse','HEAD')
        self.assertEqual(self.git(self.repo,'show','-s','--format=%P',imported).split()[1],registration)
        paths=PROOF.changed(str(self.repo),registration,imported)
        errors=[];PROOF.validate_repair_changes(str(self.repo),registration,imported,'OPS-018',paths,errors)
        self.assertEqual(errors,[])
        self.assertEqual(self.claims(base=registration,observed=imported),PROOF.SOURCE_COMPATIBILITY.paths)

    def test_peer_import_cannot_erase_a_local_authority_intent_attack(self):
        registration=self.register()
        self.git(self.repo,'checkout','--detach',self.activation)
        path=Path(self.repo,PROOF.SOURCE_COMPATIBILITY.intent);raw=path.read_bytes()
        path.write_bytes(raw+b'\n');self.commit(self.repo,'Fixture peer temporarily changes immutable authority',timestamp=self.authority_timestamp(2))
        path.write_bytes(raw);self.commit(self.repo,'Fixture peer restores authority before importing main',timestamp=self.authority_timestamp(3))
        self.git(self.repo,'merge','--no-ff','--no-edit',registration)
        imported=self.git(self.repo,'rev-parse','HEAD')
        errors=[];PROOF.validate_repair_changes(str(self.repo),registration,imported,'OPS-018',PROOF.changed(str(self.repo),registration,imported),errors)
        self.assertTrue(errors)
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-018',self.entry,registration,observed_ref=imported),set())

    def test_treesame_merge_cannot_hide_side_branch_intent_edit_and_restore(self):
        self.git(self.repo,'checkout','-b','fixture-hidden-intent-side',self.completed)
        path=Path(self.repo,PROOF.SOURCE_COMPATIBILITY.intent);raw=path.read_bytes()
        path.write_bytes(raw+b'\n');self.commit(self.repo,'Fixture side branch alters immutable intent')
        path.write_bytes(raw);restored=self.commit(self.repo,'Fixture side branch restores immutable intent')
        self.git(self.repo,'checkout','--detach',self.completed)
        self.write(self.repo,'evidence/POC-003/treesame-peer-fixture.txt','Unrelated first-parent progress.\n')
        first=self.commit(self.repo,'Fixture independent mainline progress')
        self.git(self.repo,'merge','--no-ff','--no-edit',restored)
        merged=self.git(self.repo,'rev-parse','HEAD')
        self.assertEqual(PROOF.blob(str(self.repo),merged,PROOF.SOURCE_COMPATIBILITY.intent),raw)
        self.assertNotIn(PROOF.SOURCE_COMPATIBILITY.intent,PROOF.changed(str(self.repo),first,merged))
        self.assertNotIn(PROOF.SOURCE_COMPATIBILITY.intent,PROOF.changed(str(self.repo),self.completed,merged))
        with self.assertRaisesRegex(PROOF.AdmissionError,'Authorization intent changed after registration'):
            PROOF.audit_source_authority_intent(str(self.repo),self.completed,merged)

    def test_peer_cannot_admit_a_successor_from_an_unadmitted_side_parent(self):
        registration=self.register()
        self.git(self.repo,'checkout','--detach',self.activation)
        self.write(self.repo,'evidence/POC-003/unadmitted-peer-fixture.txt','No admitted successor on comparison base.\n')
        self.commit(self.repo,'Fixture peer work before importing unadmitted side reservation',timestamp=self.authority_timestamp(2))
        self.git(self.repo,'merge','--no-ff','--no-edit',registration)
        imported=self.git(self.repo,'rev-parse','HEAD')
        errors=[];PROOF.validate_repair_changes(str(self.repo),self.reservation,imported,'OPS-018',PROOF.changed(str(self.repo),self.reservation,imported),errors)
        self.assertTrue(errors)

    def test_target_edit_restore_between_completion_and_successor_reservation_is_denied(self):
        path=Path(self.repo,'docs/18-testing-and-acceptance.md');raw=path.read_bytes()
        path.write_bytes(raw+b'\nPremature post-Completion target change.\n')
        self.commit(self.repo,'Fixture target changed after authority Completion')
        path.write_bytes(raw)
        restored=self.commit(self.repo,'Fixture target restored before successor admission')
        self.entry['baseSha']=restored
        registration=self.register()
        with self.assertRaisesRegex(PROOF.AdmissionError,'frozen repair target before admission'):
            self.claims(base=registration)

    def test_actual_pre_successor_intent_attack_is_rejected_when_submitted(self):
        path=Path(self.repo,PROOF.SOURCE_COMPATIBILITY.intent);raw=path.read_bytes()
        path.write_bytes(raw+b'\n')
        altered=self.commit(self.repo,'OPS-017 fixture intent attack before successor registration')
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'scripts/check-program-lifecycle-guards.py'),
            '--repo-root',str(self.repo),'--base-ref',self.completed,'--head-ref',altered,
            '--branch-name','chore/OPS-017-fixture-evidence-correction'],capture_output=True,text=True,encoding='utf-8')
        self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Authorization intent changed after registration',result.stdout+result.stderr)
        path.write_bytes(raw)
        restored=self.commit(self.repo,'OPS-017 fixture restoration before successor registration')
        result=subprocess.run([sys.executable,'-X','utf8','-B',str(ROOT/'scripts/check-program-lifecycle-guards.py'),
            '--repo-root',str(self.repo),'--base-ref',self.completed,'--head-ref',restored,
            '--branch-name','chore/OPS-017-fixture-evidence-correction'],capture_output=True,text=True,encoding='utf-8')
        self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Authorization intent changed after registration',result.stdout+result.stderr)


class TestSourceDependencyRepairAdmission(unittest.TestCase):
    registration = '1d4daa8b33f12b771946c9cafa6e13777314f696'

    def setUp(self):
        self.root = str(ROOT)
        self.original = PROOF.SOURCE_DEPENDENCY
        self.base = PROOF.parent(self.root,self.registration)
        raw = PROOF.blob(self.root,self.registration,self.original.intent)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),self.original.digest)
        self.intent = json.loads(raw)

    def test_exact_original_pins_are_distinct_from_the_two_write_claims(self):
        selected = PROOF.contract('OPS-036')
        records = PROOF.approved_paths(self.root,self.base,self.intent,selected)
        self.assertEqual(selected.paths,{'specs/poc/check_program.py','specs/poc/test_program.py'})
        self.assertEqual({item['path'] for item in records},PROOF.SOURCE_DEPENDENCY_PINS)
        self.assertEqual(len(records),5)
        self.assertEqual(PROOF.contract('OPS-018'),PROOF.SOURCE_COMPATIBILITY)
        self.assertEqual(PROOF.contract('OPS-027'),PROOF.PERFORMANCE)

    def test_exact_scope_and_release_obligations_are_required(self):
        for field, invalid, expected in (
            ('kind','one_equivalent_poc_validator_performance_repair_authorization_intent','parent-bound'),
            ('issue',351,'parent-bound'),
            ('repairPaths',sorted(PROOF.SOURCE_DEPENDENCY_PINS),'different exact paths'),
            ('historicalExecutionRebindingAllowed',True,'different release obligations'),
            ('repairRequiresIndependentReservation',1,'different release obligations'),
        ):
            with self.subTest(field=field):
                changed = dict(self.intent,**{field:invalid})
                with self.assertRaisesRegex(PROOF.AdmissionError,expected):
                    PROOF.approved_paths(self.root,self.base,changed,self.original)

    def test_recorded_qualification_preserves_pins_and_active_scope_intent(self):
        selected = PROOF.RECORDED_QUALIFICATION
        actual = PROOF.RECORDED_QUALIFICATION_REGISTRATION
        preceding = PROOF.parent(self.root, actual)
        intent = json.loads(PROOF.blob(self.root, actual, selected.intent))
        self.assertEqual(PROOF.contract('OPS-040'), selected)
        records = PROOF.approved_paths(self.root, preceding, intent, selected)
        self.assertEqual({item['path'] for item in records}, PROOF.SOURCE_DEPENDENCY_PINS)
        for field, invalid in (
            ('unrelatedWorkMayContinueUnderExistingCoordination', False),
            ('historicalExecutionRebindingAllowed', True),
            ('repairRequiresActualValidatedAuthorityCompletion', False),
        ):
            with self.subTest(field=field):
                altered = dict(intent, **{field: invalid})
                with self.assertRaisesRegex(PROOF.AdmissionError, 'different release obligations'):
                    PROOF.approved_paths(self.root, preceding, altered, selected)
        with self.assertRaisesRegex(PROOF.AdmissionError, 'not normally completed and released capacity'):
            PROOF.authority(self.root, actual, successor=selected.successor)

        guard = PROOF.history_module().RECOVERY
        errors = []
        guard.validate_bound_repair_changes(self.root, preceding, actual, selected.successor, selected.paths, errors)
        self.assertEqual(len(errors), 1)
        self.assertIn('no original canonical reservation', errors[0])

        active = {'status': 'active', 'tasks': [{'taskId': 'GZ-021', 'status': 'completed'}]}
        with self.assertRaisesRegex(PROOF.AdmissionError, 'stable active Program'):
            PROOF.validate_active_recorded_qualification_write(
                self.root, preceding, actual, active, dict(active, status='frozen'))
        with self.assertRaisesRegex(PROOF.AdmissionError, 'preserve the completed producer'):
            PROOF.validate_active_recorded_qualification_write(
                self.root, preceding, actual, active, dict(active, tasks=[]))
        work = {'taskId': selected.successor, 'status': 'in_progress'}
        with (mock.patch.object(PROOF, 'entry_at', return_value=work),
              mock.patch.object(PROOF, '_audit_original_target_history') as pinned,
              mock.patch.object(PROOF, 'prove_claims') as claims):
            PROOF.validate_active_recorded_qualification_write(
                self.root, preceding, actual, active, active)
        pinned.assert_called_once_with(
            self.root, preceding, actual, PROOF.SOURCE_DEPENDENCY_PINS - selected.paths,
            'Recorded qualification repair')
        claims.assert_called_once_with(
            self.root, selected.successor, work, preceding, observed_ref=actual)

        changed = PROOF.recorded_qualification_scope_changed
        self.assertTrue(changed(self.root, preceding, actual, selected.paths))
        with (mock.patch.object(PROOF, 'git', return_value=b''),
              mock.patch.object(PROOF, 'entry_at', return_value=work)):
            self.assertFalse(changed(self.root, preceding, actual, {'docs/peer.md'}))
        restored = 'a' * 40
        event_parent = 'b' * 40
        def history(*args):
            return (restored + '\n').encode() if args[-1] == PROOF.ACTIVE else b''
        def entry(root, node, task):
            return dict(work, status='review') if node == restored else work
        with (mock.patch.object(PROOF, 'git', side_effect=history),
              mock.patch.object(PROOF, 'entry_at', side_effect=entry),
              mock.patch.object(PROOF, 'parent', return_value=event_parent)):
            self.assertTrue(changed(self.root, preceding, actual, {'docs/peer.md'}))

        with self.subTest(authorization='local POC-004 storage range'):
            self.check_local_storage_range_admission()
        with self.subTest(authorization='retained POC-004 storage window'):
            self.check_local_storage_archive_admission()

    def check_local_storage_range_admission(self):
        selected = PROOF.LOCAL_STORAGE_RANGE
        actual = PROOF.LOCAL_STORAGE_RANGE_REGISTRATION
        preceding = PROOF.parent(self.root, actual)
        raw = PROOF.blob(self.root, actual, selected.intent)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), selected.digest)
        intent = json.loads(raw)
        self.assertEqual(PROOF.contract('OPS-048'), selected)
        records = PROOF.approved_paths(self.root, preceding, intent, selected)
        self.assertEqual({item['path'] for item in records}, PROOF.LOCAL_STORAGE_RANGE_PINS)
        self.assertEqual(PROOF.LOCAL_STORAGE_RANGE_PINS - selected.paths, {PROOF.LOCAL_STORAGE_RANGE_PLAN})
        for field, invalid, message in (
            ('reservationParent', '0' * 40, 'parent-bound'),
            ('repairPaths', sorted(PROOF.LOCAL_STORAGE_RANGE_PINS), 'different exact paths'),
            ('respectsActualSourceContentReadCount', False, 'different release obligations'),
            ('appliesOnlyToFixedQualifiedOpenListBuild', False, 'different release obligations'),
            ('historicalExecutionRebindingAllowed', True, 'different release obligations'),
            ('repairRequiresIndependentReservation', False, 'different release obligations'),
            ('frozenLocalMeasurements', intent['frozenLocalMeasurements'][:-1], '17 fixed local measurements'),
        ):
            with self.subTest(field=field):
                with self.assertRaisesRegex(PROOF.AdmissionError, message):
                    PROOF.approved_paths(self.root, preceding, dict(intent, **{field: invalid}), selected)
        changed = copy.deepcopy(intent)
        changed['targetParentBindings'][PROOF.LOCAL_STORAGE_RANGE_PLAN]['gitObject'] = '0' * 40
        with self.assertRaisesRegex(PROOF.AdmissionError, 'actual regular Git blob'):
            PROOF.approved_paths(self.root, preceding, changed, selected)
        changed = copy.deepcopy(intent)
        changed['targetParentBindings'][PROOF.LOCAL_STORAGE_RANGE_PLAN]['sha256'] = '0' * 64
        with self.assertRaisesRegex(PROOF.AdmissionError, 'original target digest differs'):
            PROOF.approved_paths(self.root, preceding, changed, selected)

        PROOF.audit_source_authority_intent(self.root, preceding, actual, selected=selected)
        with self.assertRaisesRegex(PROOF.AdmissionError, 'original actual main registration'):
            PROOF.authority(self.root, PROOF.resolve(self.root, f'{actual}^2'), successor=selected.successor)
        with self.assertRaisesRegex(PROOF.AdmissionError, 'not normally completed and released capacity'):
            PROOF.authority(self.root, actual, successor=selected.successor)
        errors = []
        PROOF.history_module().RECOVERY.validate_bound_repair_changes(
            self.root, preceding, actual, selected.successor, selected.paths, errors)
        self.assertEqual(len(errors), 1)
        self.assertIn('no original canonical reservation', errors[0])

        active = {'status': 'active', 'tasks': [{'taskId': 'GZ-021', 'status': 'completed'}]}
        for invalid, message in (
            (dict(active, status='frozen'), 'stable active Program'),
            (dict(active, tasks=[]), 'preserve the completed producer'),
        ):
            with self.assertRaisesRegex(PROOF.AdmissionError, message):
                PROOF.validate_active_recorded_qualification_write(
                    self.root, preceding, actual, active, invalid, selected=selected)
        work = {'taskId': selected.successor, 'status': 'in_progress'}
        with (mock.patch.object(PROOF, 'entry_at', return_value=work),
              mock.patch.object(PROOF, 'prove_claims') as claims):
            PROOF.validate_active_recorded_qualification_write(
                self.root, preceding, actual, active, active, selected=selected)
        claims.assert_called_once_with(self.root, selected.successor, work, preceding, observed_ref=actual)
        with (mock.patch.object(PROOF, 'git', return_value=b''),
              mock.patch.object(PROOF, 'entry_at', return_value=work)):
            self.assertFalse(PROOF.recorded_qualification_scope_changed(
                self.root, preceding, actual, {'docs/peer.md'}, selected=selected))
            self.assertTrue(PROOF.recorded_qualification_scope_changed(
                self.root, preceding, actual, {PROOF.LOCAL_STORAGE_RANGE_PLAN}, selected=selected))

    def check_local_storage_archive_admission(self):
        selected = PROOF.LOCAL_STORAGE_ARCHIVE
        actual = PROOF.LOCAL_STORAGE_ARCHIVE_REGISTRATION
        preceding = PROOF.parent(self.root, actual)
        raw = PROOF.blob(self.root, actual, selected.intent)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), selected.digest)
        intent = json.loads(raw)
        self.assertEqual(PROOF.contract('OPS-050'), selected)
        records = PROOF.approved_paths(self.root, preceding, intent, selected)
        self.assertEqual({record['path'] for record in records}, PROOF.LOCAL_STORAGE_RANGE_PINS)
        self.assertEqual(PROOF.STORAGE_REPAIR_PINS[selected] - selected.paths,
                         {PROOF.LOCAL_STORAGE_ARCHIVE_MODULE, PROOF.LOCAL_STORAGE_RANGE_PLAN,
                          'specs/poc/program.schema.yaml'})
        for field, invalid, message in (
            ('testedCommit', preceding, 'bound to its actual reservation and tested source'),
            ('testedModuleTree', '0' * 40, 'bound to its actual reservation and tested source'),
            ('repairPaths', sorted(PROOF.LOCAL_STORAGE_RANGE_PINS), 'different exact paths'),
            ('requireIndependentAuthorityCompletion', False, 'different release obligations'),
            ('credentialScannerUnchanged', False, 'different release obligations'),
            ('measurementCount', 16, '17 fixed local measurements'),
        ):
            with self.subTest(field=field):
                with self.assertRaisesRegex(PROOF.AdmissionError, message):
                    PROOF.approved_paths(self.root, preceding, dict(intent, **{field: invalid}), selected)
        altered = copy.deepcopy(intent)
        altered['targetParentBindings'][PROOF.LOCAL_STORAGE_RANGE_PLAN]['object'] = '0' * 40
        with self.assertRaisesRegex(PROOF.AdmissionError, 'actual regular Git blob'):
            PROOF.approved_paths(self.root, preceding, altered, selected)

        PROOF.audit_source_authority_intent(self.root, preceding, actual, selected=selected)
        with self.assertRaisesRegex(PROOF.AdmissionError, 'original actual main registration'):
            PROOF.authority(self.root, PROOF.resolve(self.root, f'{actual}^2'), successor=selected.successor)
        with self.assertRaisesRegex(PROOF.AdmissionError, 'not normally completed and released capacity'):
            PROOF.authority(self.root, actual, successor=selected.successor)
        errors = []
        PROOF.history_module().RECOVERY.validate_bound_repair_changes(
            self.root, preceding, actual, selected.successor, selected.paths, errors)
        self.assertEqual(len(errors), 1)
        self.assertIn('no original canonical reservation', errors[0])

    def test_pins_require_unchanged_and_unique_real_git_objects(self):
        for field, invalid, expected in (
            ('path','specs/poc/check_program.py','unique original target'),
            ('gitBlob','0' * 40,'actual regular Git blob'),
            ('sha256','0' * 64,'original target digest differs'),
        ):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.intent)
                changed['targetParentBindings'][-1][field] = invalid
                with self.assertRaisesRegex(PROOF.AdmissionError,expected):
                    PROOF.approved_paths(self.root,self.base,changed,self.original)

    def test_real_registration_protects_intent_without_authorizing_the_successor(self):
        PROOF.audit_source_authority_intent(self.root,self.base,self.registration,selected=self.original)
        reservation_source = PROOF.resolve(self.root,f'{self.registration}^2')
        PROOF.audit_source_authority_intent(self.root,self.base,reservation_source,selected=self.original)
        with self.assertRaisesRegex(PROOF.AdmissionError,'requires its original actual main registration'):
            PROOF.authority(self.root,reservation_source,successor='OPS-036')
        with self.assertRaisesRegex(PROOF.AdmissionError,'not normally completed and released capacity'):
            PROOF.authority(self.root,self.registration,successor='OPS-036')
        errors = []
        PROOF.validate_repair_changes(self.root,self.base,self.registration,'OPS-036',self.original.paths,errors)
        self.assertEqual(len(errors),1)
        self.assertIn('no original canonical reservation',errors[0])


class TestBrowserArtifactAdmission(unittest.TestCase):
    fixture = TestBoundPocContractRepair
    selected = PROOF.BROWSER_ARTIFACT
    scope = PROOF.BROWSER_ARTIFACT_SCOPE_MAIN

    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(mock.patch.dict(os.environ, GIT_LFS_SKIP_SMUDGE='1'))
        temp = tempfile.TemporaryDirectory(prefix='browser-admission-')
        cls.addClassCleanup(temp.cleanup)
        cls.repo = str(Path(temp.name, 'repo'))
        subprocess.run(['git', 'clone', '--shared', '--quiet', '--no-checkout', str(ROOT), cls.repo],
                       check=True, capture_output=True)
        cls.fixture.git(cls.repo, 'config', 'core.autocrlf', 'false')
        cls.fixture.git(cls.repo, 'sparse-checkout', 'set', '--no-cone',
                        *('/' + path for path in sorted(cls.selected.claims | cls.selected.paths)),
                        '/specs/coordination/', '/specs/tasks/OPS-051.md', '/evidence/OPS-051/')
        cls.fixture.git(cls.repo, 'config', 'user.name', 'Browser proof fixture')
        cls.fixture.git(cls.repo, 'config', 'user.email', 'test@example.com')
        cls.fixture.git(cls.repo, 'checkout', '--detach', cls.scope)
        cls.initial = PROOF.entry_at(cls.repo, cls.scope, cls.selected.authority)
        cls.started = datetime.fromtimestamp(
            int(cls.fixture.git(cls.repo, 'show', '-s', '--format=%ct', cls.scope)), timezone.utc)
        cls.fixture.lifecycle(cls.repo, cls.selected.authority, 'in_progress', 'implementer',
                              cls.scope, 'chore/OPS-051-fixture-impl')
        cls.activation = cls.commit('OPS-051 fixture activation', 1)
        for path in sorted(cls.selected.claims):
            with Path(cls.repo, path).open('ab') as stream:
                stream.write(b'\n# Browser admission fixture implementation\n')
        cls.implementation = cls.commit('OPS-051 fixture implementation (#2051)', 2)
        cls.fixture.lifecycle(cls.repo, cls.selected.authority, 'review', 'reviewer',
                              cls.implementation, 'chore/OPS-051-fixture-review')
        cls.review = cls.commit('OPS-051 fixture independent review', 3)
        cls.completed = cls.complete(cls.review)
        cls.no_review = cls.complete(cls.implementation)
        cls.fixture.git(cls.repo, 'checkout', '--detach', cls.completed)

    @classmethod
    def commit(cls, message, seconds):
        return cls.fixture.commit(cls.repo, message,
                                  timestamp=(cls.started + timedelta(seconds=seconds)).isoformat())

    @classmethod
    def complete(cls, previous):
        cls.fixture.git(cls.repo, 'checkout', '--detach', previous)
        task = cls.selected.authority
        cls.fixture.lifecycle(cls.repo, task, 'completed', 'integrator', previous,
                              'chore/OPS-051-fixture-completion')
        plan = yaml.safe_load(Path(cls.repo, PROOF.PLAN).read_bytes())
        PROOF.rows(plan['foundationTasks'])[task].update(
            completionRef='PR-2051', mergeCommit=cls.implementation)
        active = yaml.safe_load(Path(cls.repo, PROOF.ACTIVE).read_bytes())
        active['tasks'] = [entry for entry in active['tasks'] if entry['taskId'] != task]
        cls.fixture.write(cls.repo, PROOF.PLAN, plan)
        cls.fixture.write(cls.repo, PROOF.ACTIVE, active)
        return cls.commit('OPS-051 fixture Completion (#2052)', 4)

    def successor_entry(self, base):
        now = datetime.now(timezone.utc)
        return dict(self.initial, taskId='OPS-052', programTaskId='OPS-052', issue=2053,
                    baseSha=base, branch='chore/OPS-052-fixture', dependsOn=['OPS-051'],
                    exclusivePaths=sorted(self.selected.paths),
                    lease={'acquiredAt': (now - timedelta(minutes=1)).isoformat(),
                           'expiresAt': (now + timedelta(hours=1)).isoformat()})

    def test_completed_browser_authority_admits_only_two_paths(self):
        entry = self.successor_entry(self.completed)
        self.assertEqual(PROOF.prove_claims(self.repo, 'OPS-052', entry, self.completed),
                         self.selected.paths)
        entry['exclusivePaths'].append('specs/poc/program.schema.yaml')
        with self.assertRaisesRegex(PROOF.AdmissionError, 'exact declared paths'):
            PROOF.prove_claims(self.repo, 'OPS-052', entry, self.completed)

    def test_browser_authority_requires_canonical_scope_and_independent_completion(self):
        for base, reason in (
            (PROOF.resolve(self.repo, PROOF.BROWSER_ARTIFACT_REGISTRATION + '^2'), 'original actual main'),
            (PROOF.BROWSER_ARTIFACT_REGISTRATION, 'actual main integration'),
            (self.review, 'normally completed and released capacity'),
            (self.no_review, 'independent Review'),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(PROOF.AdmissionError, reason):
                PROOF.authority(self.repo, base, successor='OPS-052')

    def test_browser_authority_rejects_protected_git_edit_and_restore(self):
        for path in (self.selected.intent, PROOF.BROWSER_ARTIFACT_SCOPE, *sorted(self.selected.paths)):
            with self.subTest(path=path):
                self.fixture.git(self.repo, 'checkout', '--detach', self.completed)
                target = Path(self.repo, path)
                original = target.read_bytes()
                target.write_bytes(original + b'\n# fixture edit\n')
                self.commit('Fixture protected edit', 5)
                target.write_bytes(original)
                restored = self.commit('Fixture protected restore', 6)
                with self.assertRaisesRegex(PROOF.AdmissionError, 'changed in original admission history'):
                    PROOF.authority(self.repo, restored, successor='OPS-052')

    def test_browser_successor_rejects_overlapping_high_risk_capacity(self):
        self.fixture.git(self.repo, 'checkout', '--detach', self.completed)
        active = yaml.safe_load(Path(self.repo, PROOF.ACTIVE).read_bytes())
        active['tasks'].append(dict(self.initial, taskId='OPS-099'))
        self.fixture.write(self.repo, PROOF.ACTIVE, active)
        busy = self.commit('Fixture occupied high risk capacity', 5)
        with self.assertRaisesRegex(PROOF.AdmissionError, 'exceeds the existing active/high capacity'):
            PROOF.prove_claims(self.repo, 'OPS-052', self.successor_entry(busy), busy)


class TestPerformanceRepairAdmission(unittest.TestCase):
    """Real Git attack histories for the separate 026→027 grant, never POC evidence."""
    write = staticmethod(TestBoundPocContractRepair.write)
    commit = classmethod(TestBoundPocContractRepair.commit.__func__)
    front_fields = staticmethod(TestBoundPocContractRepair.front_fields)
    lifecycle = classmethod(TestBoundPocContractRepair.lifecycle.__func__)
    authority_timestamp = classmethod(TestBoundPocContractRepair.authority_timestamp.__func__)
    reservation = '13e73a99d4a60c2d573179dd1631fb94b095d056'

    @classmethod
    def git(cls, root, *args):
        # These graph fixtures require metadata, not unrelated historical media.
        return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.STDOUT,
            env=dict(os.environ,GIT_LFS_SKIP_SMUDGE='1')).decode().strip()

    @classmethod
    def clone(cls, source, target, checkout):
        subprocess.run(['git','clone','--local','--no-checkout','--quiet',str(source),str(target)],
            check=True,capture_output=True,env=dict(os.environ,GIT_LFS_SKIP_SMUDGE='1'))
        cls.git(target,'sparse-checkout','set','--no-cone','/*','!/evidence/POC-003/','!/evidence/POC-005/')
        cls.git(target,'checkout','--detach',checkout)
        for key,value in [('user.email','fixture@example.invalid'),('user.name','Performance admission fixture'),('core.autocrlf','false')]:
            cls.git(target,'config',key,value)

    @classmethod
    def complete_authority(cls, root, code, *, review=True):
        seconds=int(cls.git(root,'show','-s','--format=%ct',code))-int(cls.authority_registered_at.timestamp())
        previous=code
        if review:
            cls.lifecycle(root,'OPS-026','review','reviewer',code,'chore/OPS-026-fixture-review')
            previous=cls.commit(root,'OPS-026 fixture independent Review (#3032)',timestamp=cls.authority_timestamp(seconds+1))
        cls.lifecycle(root,'OPS-026','completed','integrator',previous,'chore/OPS-026-fixture-completion')
        plan=yaml.safe_load(Path(root,PROOF.PLAN).read_bytes())
        next(x for x in plan['foundationTasks'] if x['taskId']=='OPS-026').update(completionRef='PR-3031',mergeCommit=code)
        active=yaml.safe_load(Path(root,PROOF.ACTIVE).read_bytes())
        active['tasks']=[x for x in active['tasks'] if x['taskId']!='OPS-026']
        cls.write(root,PROOF.PLAN,plan);cls.write(root,PROOF.ACTIVE,active)
        return cls.commit(root,'OPS-026 fixture normal Completion (#3033)',timestamp=cls.authority_timestamp(seconds+(2 if review else 1)))

    @classmethod
    def setUpClass(cls):
        # Metadata fixtures also spawn historical clone/checkouts through PROOF.
        cls.enterClassContext(mock.patch.dict(os.environ,GIT_LFS_SKIP_SMUDGE='1'))
        cls.temporary=tempfile.TemporaryDirectory(prefix='guize-performance-admission-')
        cls.fixture=Path(cls.temporary.name,'fixture');cls.clone(ROOT,cls.fixture,cls.reservation)
        own=PROOF.entry_at(str(cls.fixture),cls.reservation,'OPS-026')
        cls.authority_registered_at=datetime.fromtimestamp(int(cls.git(cls.fixture,'show','-s','--format=%ct',cls.reservation)),timezone.utc)
        cls.authority_acquired_at=datetime.fromisoformat(own['lease']['acquiredAt'].replace('Z','+00:00'))
        cls.authority_expires_at=datetime.fromisoformat(own['lease']['expiresAt'].replace('Z','+00:00'))
        cls.lifecycle(cls.fixture,'OPS-026','in_progress','implementer',cls.reservation,'chore/OPS-026-fixture-code')
        cls.activation=cls.commit(cls.fixture,'OPS-026 fixture separate purpose activation',timestamp=cls.authority_timestamp(1))
        for name in sorted(PROOF.PERFORMANCE.claims):
            # The default CLI must run the actual grant implementation too.
            Path(cls.fixture,name).write_bytes((ROOT/name).read_bytes())
        cls.code=cls.commit(cls.fixture,'OPS-026 fixture complete four-claim code (#3031)',timestamp=cls.authority_timestamp(2))
        cls.completed=cls.complete_authority(cls.fixture,cls.code)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.working=tempfile.TemporaryDirectory(prefix='guize-performance-case-');self.addCleanup(self.working.cleanup)
        self.repo=Path(self.working.name,'repo');self.clone(self.fixture,self.repo,self.completed)
        own=PROOF.entry_at(str(self.repo),self.reservation,'OPS-026');now=datetime.now(timezone.utc).replace(microsecond=0)
        utc=lambda value:value.isoformat().replace('+00:00','Z')
        self.entry=copy.deepcopy(own)
        self.entry.update(taskId='OPS-027',programTaskId='OPS-027',issue=3034,title='Fixture equivalent validator repair',
            branch='chore/OPS-027-fixture-repair',baseSha=self.completed,dependsOn=['OPS-026'],integrationOrder=22,
            handoffPath='evidence/OPS-027/handoff.md',exclusivePaths=sorted(PROOF.PERFORMANCE.paths),
            lease=dict(acquiredAt=utc(now-timedelta(minutes=1)),expiresAt=utc(now+timedelta(days=1))))

    def claims(self, *, base=None, entry=None, observed=None):
        return PROOF.prove_claims(str(self.repo),'OPS-027',entry or self.entry,base or self.completed,observed_ref=observed)

    def register(self):
        plan=yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
        plan['foundationTasks'].append(dict(taskId='OPS-027',title=self.entry['title'],status='reserved',completionRef='ISSUE-3034',mergeCommit=None))
        active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes());active['tasks'].append(self.entry)
        self.write(self.repo,PROOF.PLAN,plan);self.write(self.repo,PROOF.ACTIVE,active)
        front,body=Path(self.repo,'specs/tasks/OPS-026.md').read_text(encoding='utf8')[4:].split('\n---\n',1)
        front=self.front_fields(front,dict(id='OPS-027',titleZh=self.entry['title'],status='reserved',issue=3034,
            agentRole='coordinator',baseSha=self.entry['baseSha'],workBranch=self.entry['branch'],evidencePath='evidence/OPS-027',
            programTaskId='OPS-027',dependsOn='OPS-026',handoffPath='evidence/OPS-027/handoff.md',integrationOrder=22,
            leaseExpiresAt=self.entry['lease']['expiresAt']))
        start=body.index('## 独占写范围\n');end=body.index('\n## ',start+4)
        body=body[:start]+'## 独占写范围\n\n'+''.join('- '+chr(96)+name+chr(96)+'\n' for name in sorted(PROOF.PERFORMANCE.paths))+body[end:]
        self.write(self.repo,'specs/tasks/OPS-027.md','---\n'+front+'\n---\n'+body)
        self.write(self.repo,'evidence/OPS-027/handoff.md','# Synthetic fixture handoff only\n')
        return self.commit(self.repo,'OPS-027 fixture independent reservation (#3034)')

    def test_complete_authority_admits_only_exact_two_and_keeps_old_routes(self):
        self.assertEqual(self.claims(),PROOF.PERFORMANCE.paths)
        registration=self.register();self.assertEqual(self.claims(base=registration),PROOF.PERFORMANCE.paths)
        self.assertEqual(PROOF.contract('OPS-014').paths,frozenset(PROOF.REPAIR_PATHS))
        self.assertEqual(len(PROOF.contract('OPS-018').paths),5)
        with self.assertRaises(PROOF.AdmissionError):PROOF.contract('OPS-028')

    def test_unregistered_unfinished_unreviewed_or_unreleased_authority_is_denied(self):
        for base in (PROOF.parent(str(self.repo),self.reservation),self.reservation,self.activation,self.code):
            with self.subTest(base=base),self.assertRaises(PROOF.AdmissionError):
                self.claims(base=base,entry=dict(self.entry,baseSha=base))
        self.git(self.repo,'checkout','--detach',self.code)
        bad=self.complete_authority(self.repo,self.code,review=False)
        with self.assertRaises(PROOF.AdmissionError):self.claims(base=bad,entry=dict(self.entry,baseSha=bad))
        self.git(self.repo,'checkout','--detach',self.completed)
        active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        active['tasks'].append(PROOF.entry_at(str(self.repo),self.reservation,'OPS-026'))
        self.write(self.repo,PROOF.ACTIVE,active);bad=self.commit(self.repo,'Fixture completed authority retains active capacity')
        with self.assertRaises(PROOF.AdmissionError):self.claims(base=bad,entry=dict(self.entry,baseSha=bad))

    def test_parent_target_bindings_require_real_oids_digests_and_unique_paths(self):
        preceding=PROOF.parent(str(self.repo),self.reservation)
        intent=json.loads(PROOF.blob(str(self.repo),self.reservation,PROOF.PERFORMANCE.intent))
        self.assertEqual(len(PROOF.approved_paths(str(self.repo),preceding,intent,PROOF.PERFORMANCE)),2)
        for kind in ('oid','digest','duplicate','path','parent','kind','issue','semantics','weakened_guard'):
            value=copy.deepcopy(intent)
            if kind=='oid':value['targetParentBindings'][0]['gitBlob']='0'*40
            elif kind=='digest':value['targetParentBindings'][0]['sha256']='0'*64
            elif kind=='duplicate':value['targetParentBindings'][1]=copy.deepcopy(value['targetParentBindings'][0])
            elif kind=='path':value['targetParentBindings'][0]['path']='AGENTS.md'
            elif kind=='parent':value['reservationParent']=self.reservation
            elif kind=='kind':value['kind']='one_versioned_poc_source_compatibility_repair_authorization_intent'
            elif kind=='issue':value['issue']=168
            elif kind=='semantics':value['requiredSemantics']='allow arbitrary checker changes'
            else:value['repairRequiresActualFreezeVerificationAndIndependentThaw']=False
            with self.subTest(kind=kind),self.assertRaises(PROOF.AdmissionError):
                PROOF.approved_paths(str(self.repo),preceding,value,PROOF.PERFORMANCE)

    def test_pre_successor_metadata_intent_edit_restore_fails_no_task_guard(self):
        path=Path(self.repo,PROOF.PERFORMANCE.intent);raw=path.read_bytes()
        path.write_bytes(raw+b'\n');self.commit(self.repo,'OPS-026 fixture original intent attack')
        path.write_bytes(raw);restored=self.commit(self.repo,'OPS-026 fixture restore does not erase attack')
        self.assertEqual(self.git(self.repo,'rev-parse',restored+'^{tree}'),self.git(self.repo,'rev-parse',self.completed+'^{tree}'))
        result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/check-program-lifecycle-guards.py'),
            '--repo-root',str(self.repo),'--base-ref',self.completed,'--head-ref',restored,'--branch-name','main'],
            capture_output=True,text=True,encoding='utf8')
        self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Authorization intent changed after registration',result.stdout+result.stderr)

    def test_target_edit_restore_before_successor_admission_is_rejected(self):
        path=Path(self.repo,'specs/poc/check_program.py');raw=path.read_bytes()
        path.write_bytes(raw+b'\n# Premature target change.\n');self.commit(self.repo,'Fixture target changed before admission')
        path.write_bytes(raw);restored=self.commit(self.repo,'Fixture target restored before admission')
        self.entry['baseSha']=restored;registration=self.register()
        with self.assertRaisesRegex(PROOF.AdmissionError,'frozen repair target before admission'):self.claims(base=registration)

    def test_successor_metadata_and_side_branch_net_empty_attacks_are_rejected(self):
        registration=self.register();raw=Path(self.repo,PROOF.PERFORMANCE.intent).read_bytes()
        for side in (False,True):
            self.git(self.repo,'checkout','--detach',registration)
            if side:self.git(self.repo,'switch','-c','fixture-intent-side')
            path=Path(self.repo,PROOF.PERFORMANCE.intent)
            path.write_bytes(raw+b'\n');self.commit(self.repo,'Fixture observed intent attack')
            path.write_bytes(raw);restored=self.commit(self.repo,'Fixture observed restoration')
            if side:
                self.git(self.repo,'checkout','--detach',registration)
                self.git(self.repo,'merge','--no-ff','--no-edit',restored);restored=self.git(self.repo,'rev-parse','HEAD')
            self.assertEqual(self.git(self.repo,'rev-parse',restored+'^{tree}'),self.git(self.repo,'rev-parse',registration+'^{tree}'))
            errors=[];PROOF.validate_repair_changes(str(self.repo),registration,restored,'OPS-027',set(),errors)
            self.assertTrue(errors,side)
            self.assertIn('intent',str(errors))

    def test_side_branch_target_edit_restore_before_admission_is_rejected(self):
        target='specs/poc/check_program.py'
        for kind in ('bytes','mode'):
            self.git(self.repo,'checkout','--detach',self.completed)
            self.git(self.repo,'switch','-c','fixture-target-side-'+kind)
            path=Path(self.repo,target);raw=path.read_bytes()
            if kind=='bytes':
                path.write_bytes(raw+b'\n# Unadmitted side target change.\n')
                self.commit(self.repo,'Fixture side target changed before successor admission')
                path.write_bytes(raw)
                restored=self.commit(self.repo,'Fixture side target restored before merge')
            else:
                mode=self.git(self.repo,'ls-tree',self.completed,'--',target).split()[0]
                self.git(self.repo,'update-index','--chmod='+('-x' if mode=='100755' else '+x'),target)
                self.git(self.repo,'commit','--quiet','-m','Fixture side target mode changed')
                self.git(self.repo,'update-index','--chmod='+('+x' if mode=='100755' else '-x'),target)
                self.git(self.repo,'commit','--quiet','-m','Fixture side target mode restored')
                restored=self.git(self.repo,'rev-parse','HEAD')
            self.git(self.repo,'checkout','--detach',self.completed)
            self.git(self.repo,'merge','--no-ff','--no-edit',restored)
            actual=self.git(self.repo,'rev-parse','HEAD')
            self.assertEqual(self.git(self.repo,'rev-parse',actual+'^{tree}'),
                             self.git(self.repo,'rev-parse',self.completed+'^{tree}'))
            self.entry['baseSha']=actual;registration=self.register()
            with self.subTest(kind=kind),self.assertRaises(PROOF.AdmissionError):
                self.claims(base=registration)

    def test_code_requires_preceding_correct_completed_producer_freeze(self):
        registration=self.register();path=Path(self.repo,'specs/poc/check_program.py')
        for mode in ('absent','wrong_owner','wrong_producer','valid'):
            self.git(self.repo,'checkout','--detach',registration)
            before=registration
            if mode!='absent':
                plan=yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
                plan.update(status='frozen',recovery=dict(taskId='OPS-026' if mode=='wrong_owner' else 'OPS-027',
                    reason='Synthetic exact performance contract repair',affectedTasks=['GZ-020'] if mode=='wrong_producer' else ['GZ-021'],
                    sourceCommit=self.completed,frozenAt=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat().replace('+00:00','Z'),
                    verificationPath='evidence/OPS-027/recovery-proof.json'))
                self.write(self.repo,PROOF.PLAN,plan);before=self.commit(self.repo,'OPS-027 fixture preceding metadata freeze')
            self.lifecycle(self.repo,'OPS-027','in_progress','implementer',before,self.entry['branch'])
            activation=self.commit(self.repo,'OPS-027 fixture separate activation')
            with path.open('ab') as stream:stream.write(b'\n# Synthetic contract code after activation.\n')
            code=self.commit(self.repo,'OPS-027 fixture target implementation (#3035)')
            errors=[];PROOF.validate_repair_changes(str(self.repo),activation,code,'OPS-027',{'specs/poc/check_program.py'},errors)
            with self.subTest(mode=mode):
                if mode=='valid':
                    self.assertEqual(errors,[])
                    self.git(self.repo,'checkout','--detach',before)
                    self.git(self.repo,'merge','--no-ff','-m','OPS-027 fixture actual main integration (#3035)',code)
                    actual=self.git(self.repo,'rev-parse','HEAD')
                    self.git(self.repo,'update-ref','refs/heads/main',actual)
                    self.git(self.repo,'update-ref','refs/remotes/origin/main',actual)
                    result=subprocess.run([sys.executable,'-B',str(self.repo/'scripts/check-program-lifecycle-guards.py'),
                        '--repo-root',str(self.repo),'--base-ref',before,'--head-ref',actual,'--branch-name','main'],
                        capture_output=True,text=True,encoding='utf8')
                    self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                else:self.assertTrue(errors)

    def test_current_actor_lease_scope_and_capacity_are_live(self):
        for kind in ('actor','lease','scope'):
            entry=copy.deepcopy(self.entry)
            if kind=='actor':entry['reviewer']=entry['implementer']
            elif kind=='lease':entry['lease']['expiresAt']=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat().replace('+00:00','Z')
            else:entry['exclusivePaths']=['AGENTS.md']
            with self.subTest(kind=kind),self.assertRaises(PROOF.AdmissionError):self.claims(entry=entry)
        active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        occupied=PROOF.entry_at(str(self.repo),self.reservation,'OPS-026');occupied.update(taskId='OPS-099',programTaskId='OPS-099')
        active['tasks'].append(occupied);self.write(self.repo,PROOF.ACTIVE,active)
        over=self.commit(self.repo,'Fixture foreign high-risk capacity still occupied')
        with self.assertRaises(PROOF.AdmissionError):self.claims(base=over,entry=dict(self.entry,baseSha=over))
        self.verify_single_ci_recovery_edge()

    def verify_single_ci_recovery_edge(self):
        root = Path(self.temporary.name, 'ci-bootstrap')
        root.mkdir()
        self.git(root, 'init', '--quiet')
        self.git(root, 'config', 'user.email', 'fixture@example.invalid')
        self.git(root, 'config', 'user.name', 'CI recovery fixture')
        self.git(root, 'config', 'core.autocrlf', 'false')
        branch = 'chore/OPS-027-ci-recovery-bootstrap'
        code = root / 'approved-ci.txt'
        code.write_bytes(b'approved CI bytes\n')
        approved_blob = self.git(root, 'hash-object', str(code))
        code.unlink()
        owner = dict(self.entry, status='in_progress', agentRole='implementer')
        registry = {'policy': {'maxActiveTasks': 3, 'maxHighRiskTasks': 1}, 'tasks': [owner]}
        self.write(root, PROOF.ACTIVE, registry)
        baseline = self.commit(root, 'Fixture frozen owner')
        intent = root / PROOF.CI_RECOVERY_INTENT
        intent.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps({
            'base': baseline, 'taskId': 'OPS-027', 'branch': branch,
            'metadataPaths': [PROOF.ACTIVE, PROOF.CI_RECOVERY_INTENT],
            'implementationPaths': [code.name],
            'ciFiles': [{'path': code.name, 'mode': '100644', 'gitBlob': approved_blob}],
        }).encode()
        intent.write_bytes(raw)
        working = dict(owner, branch=branch, baseSha=baseline, exclusivePaths=[code.name])
        self.write(root, PROOF.ACTIVE, dict(registry, tasks=[working]))
        registration = self.commit(root, 'Fixture exact CI metadata')
        with mock.patch.multiple(PROOF, CI_RECOVERY_BASE=baseline, CI_RECOVERY_SHA256=hashlib.sha256(raw).hexdigest()):
            code.write_bytes(b'unapproved CI bytes\n')
            wrong = self.commit(root, 'Fixture changed CI bytes')
            with self.assertRaisesRegex(PROOF.AdmissionError, 'approved CI candidate'):
                PROOF.audit_ci_recovery(str(root), wrong)
            self.git(root, 'checkout', '--detach', registration)
            code.write_bytes(b'approved CI bytes\n')
            implementation = self.commit(root, 'Fixture fixed CI implementation')
            self.assertEqual(PROOF.audit_ci_recovery(str(root), implementation),
                             ({registration, implementation}, {code.name}))
            self.git(root, 'checkout', '--detach', baseline)
            self.git(root, 'merge', '--no-ff', '--no-edit', implementation)
            integration = self.git(root, 'rev-parse', 'HEAD')
            self.assertEqual(PROOF.audit_ci_recovery(str(root), integration)[0],
                             {registration, implementation, integration})
            intent.write_bytes(raw + b'\n')
            tampered = self.commit(root, 'Fixture changed approval')
            with self.assertRaisesRegex(PROOF.AdmissionError, 'approval changed'):
                PROOF.audit_ci_recovery(str(root), tampered)
            intent.write_bytes(raw)
            reverted = self.commit(root, 'Fixture restored approval after editing it')
            self.git(root, 'update-ref', 'refs/remotes/origin/main', integration)
            with self.assertRaisesRegex(PROOF.AdmissionError, 'approval changed along its history'):
                PROOF.audit_ci_recovery(str(root), reverted)
            self.git(root, 'checkout', '--detach', integration)
            restored = dict(owner, baseSha=integration, branch='chore/OPS-027-ci-recovery-close')
            self.write(root, PROOF.ACTIVE, dict(registry, tasks=[restored]))
            close = self.commit(root, 'Fixture returned to the original POC scope')
            self.git(root, 'update-ref', 'refs/remotes/origin/main', baseline)
            with self.assertRaisesRegex(PROOF.AdmissionError, 'actual first-parent main'):
                PROOF.audit_ci_recovery(str(root), close)
            self.git(root, 'update-ref', 'refs/remotes/origin/main', integration)
            self.assertEqual(PROOF.audit_ci_recovery(str(root), close)[0],
                             {registration, implementation, integration})

    def test_released_successor_cannot_reacquire_scope(self):
        self.register();active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        active['tasks']=[x for x in active['tasks'] if x['taskId']!='OPS-027'];self.write(self.repo,PROOF.ACTIVE,active)
        released=self.commit(self.repo,'Fixture successor entry released')
        with self.assertRaisesRegex(PROOF.AdmissionError,'Released repair identity'):self.claims(base=released)

    def test_completion_binding_distinguishes_source_preview_and_actual_merge(self):
        root = Path(self.temporary.name, 'completion-binding')
        root.mkdir()
        self.git(root, 'init', '--quiet')
        self.git(root, 'config', 'user.email', 'fixture@example.invalid')
        self.git(root, 'config', 'user.name', 'Completion binding fixture')
        self.git(root, 'config', 'core.autocrlf', 'false')
        task = PROOF.PERFORMANCE.successor
        owner = dict(self.entry, status='review', agentRole='reviewer')
        registry = {'policy': {'maxActiveTasks': 3, 'maxHighRiskTasks': 1}, 'tasks': [owner]}
        self.write(root, PROOF.ACTIVE, registry)
        protected = root / 'poc-original.txt'
        protected.write_text('original', encoding='utf8')
        base = self.commit(root, 'Fixture approved review base')
        branch = 'chore/OPS-027-completion-binding'
        close_branch = branch + '-close'
        code = root / 'history-fix.txt'
        decision = root / PROOF.COMPLETION_BINDING_INTENT
        decision.parent.mkdir(parents=True, exist_ok=True)
        definition = dict(base=base, taskId=task, branch=branch, scopeRestorationBranch=close_branch,
                          metadataPaths=[PROOF.ACTIVE, PROOF.COMPLETION_BINDING_INTENT],
                          implementationPaths=[code.name], protectedPaths=[protected.name])
        raw = json.dumps(definition).encode()
        decision.write_bytes(raw)
        working = dict(owner, status='integration', agentRole='integrator', branch=branch, baseSha=base,
                       exclusivePaths=[code.name])
        self.write(root, PROOF.ACTIVE, dict(registry, tasks=[working]))
        registration = self.commit(root, 'Fixture exact completion binding registration')
        with mock.patch.multiple(PROOF, COMPLETION_BINDING_BASE=base, COMPLETION_BINDING_REGISTRATION=registration,
                                 COMPLETION_BINDING_DIGEST=hashlib.sha256(raw).hexdigest()):
            code.write_text('exact new history logic', encoding='utf8')
            protected.write_text('unapproved edit', encoding='utf8')
            wrong = self.commit(root, 'Fixture excess protected file change')
            with self.assertRaisesRegex(PROOF.AdmissionError, 'exact code scope'):
                PROOF.audit_completion_binding(str(root), wrong)
            protected.write_text('original', encoding='utf8')
            reverted = self.commit(root, 'Fixture restored protected bytes after introducing code')
            with self.assertRaisesRegex(PROOF.AdmissionError, 'exact code scope'):
                PROOF.audit_completion_binding(str(root), reverted)
            self.git(root, 'checkout', '--detach', registration)
            code.write_text('exact new history logic', encoding='utf8')
            implementation = self.commit(root, 'Fixture exact separately registered code')
            self.assertEqual(PROOF.audit_completion_binding(str(root), implementation),
                             ({registration, implementation}, {code.name}))
            self.git(root, 'checkout', '--detach', base)
            self.git(root, 'merge', '--no-ff', '--no-edit', implementation)
            merge = self.git(root, 'rev-parse', 'HEAD')
            self.git(root, 'update-ref', 'refs/remotes/origin/main', base)
            self.assertEqual(PROOF.audit_completion_binding(str(root), 'HEAD'),
                             ({registration, implementation, merge}, {code.name}))
            self.assertEqual(PROOF.registered_merge_parent(str(root), task, 'HEAD', candidate_base='origin/main'),
                             base)
            self.assertEqual(PROOF.registered_merge_parent(str(root), task, merge, candidate_base=base), base)
            self.assertIsNone(PROOF.registered_merge_parent(str(root), task, merge))
            self.git(root, 'update-ref', 'refs/remotes/origin/main', merge)
            self.assertEqual(PROOF.registered_merge_parent(str(root), task, merge), base)
            self.assertEqual(PROOF.registered_merge_parent(str(root), task, 'HEAD'), base)
            self.assertIsNone(PROOF.registered_merge_parent(str(root), 'OPS-028', merge))
            self.assertIsNone(PROOF.registered_merge_parent(str(root), task, implementation))
            self.git(root, 'checkout', '--detach', base)
            self.git(root, 'merge', '--no-ff', '-m', 'Another merge with the same tree', implementation)
            unrelated_merge = self.git(root, 'rev-parse', 'HEAD')
            self.assertEqual(self.git(root, 'rev-parse', merge + '^{tree}'),
                             self.git(root, 'rev-parse', unrelated_merge + '^{tree}'))
            self.assertIsNone(PROOF.registered_merge_parent(str(root), task, unrelated_merge))
            code.write_text('unreviewed final merge resolution', encoding='utf8')
            self.git(root, 'add', '--', code.name)
            self.git(root, 'commit', '--amend', '--no-edit')
            tampered_merge = self.git(root, 'rev-parse', 'HEAD')
            self.assertIsNone(PROOF.registered_merge_parent(str(root), task, tampered_merge, candidate_base=base))
            self.git(root, 'checkout', '--detach', merge)
            restored = dict(owner, status='integration', agentRole='integrator', branch=close_branch, baseSha=merge)
            self.write(root, PROOF.ACTIVE, dict(registry, tasks=[restored]))
            for name in ('specs/tasks/OPS-027.md', 'evidence/OPS-027/handoff.md'):
                item = root / name
                item.parent.mkdir(parents=True, exist_ok=True)
                item.write_text('Fixture scope restoration', encoding='utf8')
            closed = self.commit(root, 'Fixture metadata scope restoration')
            self.git(root, 'update-ref', 'refs/remotes/origin/main', base)
            with self.assertRaisesRegex(PROOF.AdmissionError, 'actual canonical first-parent'):
                PROOF.audit_completion_binding(str(root), closed)
            self.git(root, 'update-ref', 'refs/remotes/origin/main', merge)
            self.assertEqual(PROOF.audit_completion_binding(str(root), closed)[0],
                             {registration, implementation, merge})
            self.write(root, PROOF.ACTIVE, dict(registry, tasks=[working]))
            reopened = self.commit(root, 'Fixture tries to reopen finished maintenance')
            with self.assertRaisesRegex(PROOF.AdmissionError, 'cannot be extended or reopened'):
                PROOF.audit_completion_binding(str(root), reopened)

    def test_metadata_only_activation_is_not_complete_authority_code(self):
        plan=yaml.safe_load(Path(self.repo,PROOF.PLAN).read_bytes())
        next(x for x in plan['foundationTasks'] if x['taskId']=='OPS-026')['mergeCommit']=self.activation
        self.write(self.repo,PROOF.PLAN,plan);bad=self.commit(self.repo,'Fixture metadata activation cannot be code identity')
        with self.assertRaises(PROOF.AdmissionError):self.claims(base=bad,entry=dict(self.entry,baseSha=bad))


class _PerformanceGovernanceFixture:
    """Real histories rooted at the accepted A; no fake approval or anchor override."""
    git=classmethod(TestPerformanceRepairAdmission.git.__func__)
    clone=classmethod(TestPerformanceRepairAdmission.clone.__func__)
    write=staticmethod(TestBoundPocContractRepair.write)
    commit=classmethod(TestBoundPocContractRepair.commit.__func__)
    front_fields=staticmethod(TestBoundPocContractRepair.front_fields)
    lifecycle=classmethod(TestBoundPocContractRepair.lifecycle.__func__)

    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(mock.patch.dict(os.environ,GIT_LFS_SKIP_SMUDGE='1'))
        cls.temporary=tempfile.TemporaryDirectory(prefix='guize-gov-prelude-')
        cls.fixture=Path(cls.temporary.name,'fixture')
        cls.clone(ROOT,cls.fixture,PROOF.GOVERNANCE_SCOPE_MAIN)
        for ref in ('refs/heads/main','refs/remotes/origin/main'):
            cls.git(cls.fixture,'update-ref',ref,PROOF.GOVERNANCE_SCOPE_MAIN)
        active=yaml.safe_load(Path(cls.fixture,PROOF.ACTIVE).read_bytes())
        own=next(x for x in active['tasks'] if x['taskId']=='OPS-027')
        now=datetime.now(timezone.utc).replace(microsecond=0)
        utc=lambda x:x.isoformat().replace('+00:00','Z')
        own['lease']=dict(acquiredAt=utc(now-timedelta(minutes=1)),expiresAt=utc(now+timedelta(days=1)))
        cls.write(cls.fixture,PROOF.ACTIVE,active)
        cls.lifecycle(cls.fixture,'OPS-027','in_progress','implementer',PROOF.GOVERNANCE_SCOPE_MAIN,'chore/OPS-027-fixture-gov')
        cls.working=cls.commit(cls.fixture,'OPS-027 fixture normal Gov activation')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.temporary_case=tempfile.TemporaryDirectory(prefix='guize-gov-case-')
        self.addCleanup(self.temporary_case.cleanup)
        self.repo=Path(self.temporary_case.name,'repo')
        self.clone(self.fixture,self.repo,self.working)

    def audit(self,head,base=None):
        return PROOF.audit_performance_governance_phase(str(self.repo),base or PROOF.GOVERNANCE_SCOPE_MAIN,head)

    def code(self,*,integrated=True,activation=True):
        if not activation:self.git(self.repo,'checkout','--detach',PROOF.GOVERNANCE_SCOPE_MAIN)
        for path in sorted(PROOF.GOVERNANCE_PATHS):
            Path(self.repo,path).write_bytes((ROOT/path).read_bytes())
        source=self.commit(self.repo,'OPS-027 fixture four-path Gov code (#3090)')
        if not integrated:return source
        self.git(self.repo,'checkout','--detach',PROOF.GOVERNANCE_SCOPE_MAIN)
        self.git(self.repo,'merge','--no-ff','-m','OPS-027 fixture actual Gov main (#3090)',source)
        main=self.git(self.repo,'rev-parse','HEAD')
        for ref in ('refs/heads/main','refs/remotes/origin/main'):self.git(self.repo,'update-ref',ref,main)
        return main

    def restore(self,base):
        self.lifecycle(self.repo,'OPS-027','in_progress','implementer',base,'chore/OPS-027-fixture-performance')
        active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        own=next(x for x in active['tasks'] if x['taskId']=='OPS-027')
        own['exclusivePaths']=sorted(PROOF.PERFORMANCE.paths);self.write(self.repo,PROOF.ACTIVE,active)
        path=Path(self.repo,'specs/tasks/OPS-027.md');text=path.read_text(encoding='utf8')
        start=text.index('## 独占写范围\n');end=text.index('\n## ',start+4)
        text=text[:start]+'## 独占写范围\n\n'+''.join('- `'+p+'`\n' for p in sorted(PROOF.PERFORMANCE.paths))+text[end:]
        self.write(self.repo,'specs/tasks/OPS-027.md',text)
        return self.commit(self.repo,'OPS-027 fixture separate metadata P scope restoration')

    def mutate_restore(self,path):
        original=Path(self.repo,path).read_bytes()
        Path(self.repo,path).write_bytes(original+b'\n# Synthetic forbidden intermediate change\n')
        self.commit(self.repo,'OPS-027 fixture intermediate attack')
        Path(self.repo,path).write_bytes(original)
        return self.commit(self.repo,'OPS-027 fixture restore cannot erase attack')



class TestPerformanceGovernancePrelude(_PerformanceGovernanceFixture,unittest.TestCase):
    def test_real_gov_history_does_not_grant_current_p_claims(self):
        source=self.code(integrated=False)
        self.assertIn(source,self.audit(source))
        entry=PROOF.entry_at(str(self.repo),source,'OPS-027')
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-027',entry,PROOF.GOVERNANCE_SCOPE_MAIN,observed_ref=source),set())
        forged=dict(entry,exclusivePaths=sorted(PROOF.PERFORMANCE.paths))
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-027',forged,PROOF.GOVERNANCE_SCOPE_MAIN,observed_ref=source),set())
        old=PROOF.entry_at(str(self.repo),PROOF.GOVERNANCE_SCOPE_PARENT,'OPS-027')
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-027',old,PROOF.GOVERNANCE_SCOPE_PARENT,observed_ref=source),set())
        self.assertEqual(PROOF.authenticated_claims(str(self.repo),'OPS-027',old,PROOF.GOVERNANCE_SCOPE_PARENT),set())
        self.git(self.repo,'rm','--cached',PROOF.GOVERNANCE_MANIFEST)
        tree=self.git(self.repo,'write-tree')
        self.git(self.repo,'restore','--source=HEAD','--staged','--',PROOF.GOVERNANCE_MANIFEST)
        absent=self.git(self.repo,'commit-tree',tree,'-p',PROOF.GOVERNANCE_SCOPE_PARENT,'-m','OPS-027 fixture Gov without manifest')
        with self.assertRaises(PROOF.AdmissionError):self.audit(absent,PROOF.GOVERNANCE_SCOPE_PARENT)
        original_tree=self.git(self.repo,'rev-parse',PROOF.GOVERNANCE_SCOPE_PARENT+'^{tree}')
        restored=self.git(self.repo,'commit-tree',original_tree,'-p',absent,'-m','OPS-027 fixture erase unregistered Gov scope')
        with self.assertRaises(PROOF.AdmissionError):self.audit(restored,PROOF.GOVERNANCE_SCOPE_PARENT)

    def test_manifest_and_each_frozen_target_edit_restore_are_visible(self):
        for path in [PROOF.GOVERNANCE_MANIFEST,*sorted(PROOF.SOURCE_COMPATIBILITY.paths)]:
            with self.subTest(path=path):
                self.git(self.repo,'checkout','--detach',self.working)
                bad=self.mutate_restore(path)
                with self.assertRaises(PROOF.AdmissionError):self.audit(bad)

    def test_frozen_mode_edit_restore_is_visible(self):
        path='specs/poc/check_program.py'
        self.git(self.repo,'update-index','--chmod=+x',path)
        self.git(self.repo,'commit','--quiet','-m','OPS-027 fixture forbidden mode change')
        self.git(self.repo,'update-index','--chmod=-x',path)
        self.git(self.repo,'commit','--quiet','-m','OPS-027 fixture restore mode')
        with self.assertRaises(PROOF.AdmissionError):self.audit(self.git(self.repo,'rev-parse','HEAD'))

    def test_code_before_activation_and_restore_before_actual_main_are_denied(self):
        with self.assertRaises(PROOF.AdmissionError):self.audit(self.code(activation=False))
        self.git(self.repo,'checkout','--detach',self.working)
        source=self.code(integrated=False)
        for ref in ('refs/heads/main','refs/remotes/origin/main'):self.git(self.repo,'update-ref',ref,PROOF.GOVERNANCE_SCOPE_MAIN)
        with self.assertRaises(PROOF.AdmissionError):self.audit(self.restore(source))

    def test_treesame_side_import_and_missing_actual_anchor_are_denied(self):
        for path in (PROOF.GOVERNANCE_MANIFEST,'specs/poc/check_program.py'):
            self.git(self.repo,'checkout','--detach',self.working)
            bad=self.mutate_restore(path)
            self.git(self.repo,'checkout','--detach',self.working)
            self.git(self.repo,'merge','--no-ff','-s','ours','-m','OPS-027 fixture treesame side import',bad)
            with self.subTest(path=path),self.assertRaises(PROOF.AdmissionError):self.audit(self.git(self.repo,'rev-parse','HEAD'))
        counterfeit=self.git(self.repo,'commit-tree',PROOF.GOVERNANCE_SCOPE_TREE,'-p',PROOF.GOVERNANCE_SCOPE_PARENT,
            '-m','OPS-027 fixture same tree without real A')
        with self.assertRaises(PROOF.AdmissionError):self.audit(counterfeit)
        early_tree=self.git(self.repo,'rev-parse',self.working+'^{tree}')
        early=self.git(self.repo,'commit-tree',early_tree,'-p',PROOF.GOVERNANCE_SCOPE_SOURCE,
            '-m','OPS-027 fixture activation before actual A')
        self.git(self.repo,'checkout','--detach',PROOF.GOVERNANCE_SCOPE_MAIN)
        self.git(self.repo,'merge','--no-ff','-m','OPS-027 fixture import premature activation',early)
        with self.assertRaises(PROOF.AdmissionError):self.audit(self.git(self.repo,'rev-parse','HEAD'))
        self.git(self.repo,'checkout','--detach',self.working)
        self.code()
        with Path(self.repo,'AGENTS.md').open('a',encoding='utf8') as stream:stream.write('\nSynthetic extra merge resolution.\n')
        self.git(self.repo,'add','AGENTS.md');self.git(self.repo,'commit','--amend','--no-edit','--quiet')
        with self.assertRaises(PROOF.AdmissionError):self.audit(self.git(self.repo,'rev-parse','HEAD'))
        self.git(self.repo,'update-ref','refs/remotes/origin/main',PROOF.GOVERNANCE_SCOPE_PARENT)
        self.git(self.repo,'update-ref','refs/heads/main',PROOF.GOVERNANCE_SCOPE_PARENT)
        with self.assertRaises(PROOF.AdmissionError):self.audit(self.working)

    def test_reentry_and_metadata_only_manifest_attack_are_denied(self):
        main=self.code();restored=self.restore(main)
        active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
        next(x for x in active['tasks'] if x['taskId']=='OPS-027')['exclusivePaths']=sorted(PROOF.GOVERNANCE_PATHS)
        self.write(self.repo,PROOF.ACTIVE,active)
        reentry=self.commit(self.repo,'OPS-027 fixture forbidden Gov reentry')
        with self.assertRaises(PROOF.AdmissionError):self.audit(reentry,main)
        for path in sorted(PROOF.GOVERNANCE_PATHS):
            self.git(self.repo,'checkout','--detach',restored)
            bad=self.mutate_restore(path)
            with self.subTest(path=path),self.assertRaises(PROOF.AdmissionError):self.audit(bad,main)
            self.git(self.repo,'checkout','--detach',restored)
            self.git(self.repo,'merge','--no-ff','-s','ours','-m','OPS-027 fixture post-restoration side attack',bad)
            with self.assertRaises(PROOF.AdmissionError):self.audit(self.git(self.repo,'rev-parse','HEAD'),main)
        for kind in ('lease','capacity','task'):
            self.git(self.repo,'checkout','--detach',restored)
            active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
            own=next(x for x in active['tasks'] if x['taskId']=='OPS-027')
            if kind=='lease':own['lease']['expiresAt']=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat().replace('+00:00','Z')
            elif kind=='capacity':active['tasks'].append(dict(own,taskId='OPS-099',programTaskId='OPS-099'))
            else:
                path=Path(self.repo,'specs/tasks/OPS-027.md')
                path.write_text(path.read_text().replace('workBranch: chore/OPS-027-fixture-performance','workBranch: chore/OPS-027-false-task'),encoding='utf8')
            self.write(self.repo,PROOF.ACTIVE,active)
            self.git(self.repo,'add','.');self.git(self.repo,'commit','--amend','--no-edit','--quiet')
            with self.subTest(kind=kind),self.assertRaises(PROOF.AdmissionError):self.audit(self.git(self.repo,'rev-parse','HEAD'),main)
        self.git(self.repo,'checkout','--detach',self.working)
        bad=self.mutate_restore(PROOF.GOVERNANCE_MANIFEST)
        errors=[];PROOF.validate_repair_changes(str(self.repo),self.working,bad,'OPS-027',set(),errors)
        self.assertTrue(any('Gov manifest' in error for error in errors),errors)

    def test_live_identity_lease_and_capacity_are_not_cached(self):
        for kind in ('role','lease','capacity','policy'):
            self.git(self.repo,'checkout','--detach',self.working)
            active=yaml.safe_load(Path(self.repo,PROOF.ACTIVE).read_bytes())
            own=next(x for x in active['tasks'] if x['taskId']=='OPS-027')
            if kind=='role':own['reviewer']=own['implementer']
            elif kind=='lease':own['lease']['expiresAt']=(datetime.now(timezone.utc)-timedelta(seconds=2)).isoformat().replace('+00:00','Z')
            elif kind=='capacity':active['tasks'].append(dict(own,taskId='OPS-099',programTaskId='OPS-099'))
            else:active['policy'].update(maxActiveTasks=4,maxHighRiskTasks=2)
            self.write(self.repo,PROOF.ACTIVE,active)
            bad=self.commit(self.repo,'OPS-027 fixture live '+kind+' attack')
            with self.subTest(kind=kind),self.assertRaises(PROOF.AdmissionError):self.audit(bad)
