import json, os, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
CLI=Path(__file__).resolve().parents[1]/'skills'/'taskboard'/'scripts'/'taskboard'
HARNESS_VARS=('CODEX_THREAD_ID','CLAUDE_CODE_SESSION_ID','OPENCODE_SESSION_ID','DSH_SESSION_ID','PI_SESSION_ID','ANTIGRAVITY_SESSION_ID','GEMINI_SESSION_ID','HERMES_SESSION_ID','GOOSE_SESSION_ID','OPENCLAW_SESSION_ID','OPENCLAW_SESSION_KEY','QODER_SESSION_ID','CURSOR_SESSION_ID','CURSOR_TRACE_ID','KIRO_SESSION_ID','TASKBOARD_SID','TASKBOARD_HARNESS')
class TaskTest(unittest.TestCase):
 def runcli(self,cwd,*args,env=None,ok=True):
  e=os.environ.copy()
  for k in HARNESS_VARS:e.pop(k,None)
  if env:e.update(env)
  p=subprocess.run([sys.executable,str(CLI),*args],cwd=cwd,env=e,text=True,capture_output=True)
  if ok and p.returncode:self.fail(p.stderr+p.stdout)
  if not ok and not p.returncode:self.fail('unexpected success')
  return p
 def test_task_flow_and_actor_history_without_session_lifecycle(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init');env={'CODEX_THREAD_ID':'real-thread-1'}
   a=self.runcli(d,'add','Build parser').stdout.strip();b=self.runcli(d,'add','Write tests').stdout.strip()
   self.runcli(d,'dep','add',b,'--needs',a)
   self.runcli(d,'doing',a,env=env)
   self.assertIn('IN_PROGRESS',self.runcli(d,'show',a).stdout);self.assertIn('WAITING',self.runcli(d,'show',b).stdout)
   self.runcli(d,'done',a,env=env);self.assertIn('READY',self.runcli(d,'show',b).stdout)
   self.runcli(d,'doing',b,env=env);self.runcli(d,'done',b,env=env)
   self.assertIn('real-thread-1',self.runcli(d,'show',a).stdout)
   self.assertFalse((Path(d)/'.taskboard'/'sessions').exists())
   self.assertIn('task_done', (Path(d)/'.taskboard'/'events.jsonl').read_text())
 def test_add_start_and_initial_note_in_one_command(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   env={'OPENCODE_SESSION_ID':'oc-combined'}
   tid=self.runcli(d,'add','Implement combined workflow','--desc','Scope','--start','--note','Initial progress',env=env).stdout.strip()
   shown=self.runcli(d,'show',tid).stdout
   self.assertIn('IN_PROGRESS',shown)
   self.assertIn('opencode:oc-combined',shown)
   self.assertIn('Initial progress',shown)
   events=[json.loads(line) for line in (Path(d)/'.taskboard'/'events.jsonl').read_text().splitlines()]
   types=[e['type'] for e in events if e.get('task')==tid]
   self.assertEqual(types,['task_created','task_assigned','task_started','task_noted'])
   self.runcli(d,'add','Invalid note','--note','Cannot do this',ok=False)

 def test_handoff_returns_task_to_ready(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init');a=self.runcli(d,'add','A').stdout.strip()
   self.runcli(d,'doing',a,env={'CODEX_THREAD_ID':'sender'})
   self.runcli(d,'handoff',a,'--to','receiver',env={'CODEX_THREAD_ID':'sender'})
   self.assertIn('READY',self.runcli(d,'show',a).stdout)
   self.runcli(d,'doing',a,env={'CODEX_THREAD_ID':'receiver'})
   self.assertIn('IN_PROGRESS',self.runcli(d,'show',a).stdout)
   self.assertIn('receiver',self.runcli(d,'show',a).stdout)
 def test_cycle_and_missing_sid(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init');a=self.runcli(d,'add','A').stdout.strip();b=self.runcli(d,'add','B').stdout.strip()
   self.runcli(d,'dep','add',a,'--needs',b);self.runcli(d,'dep','add',b,'--needs',a,ok=False);self.runcli(d,'doing',a,ok=False)
 def test_sync_preserves_user_content_and_lists_in_progress(self):
  with tempfile.TemporaryDirectory() as d:
   static=Path(d)/'AGENTS.md';static.write_text('# Static project instructions\n')
   self.runcli(d,'init');a=self.runcli(d,'add','A').stdout.strip();self.runcli(d,'doing',a,env={'CODEX_THREAD_ID':'s1'})
   p=Path(d)/'TASKS.md';p.write_text('# My rules\n\nKeep this.\n');self.runcli(d,'sync')
   txt=p.read_text();self.assertIn('Keep this.',txt);self.assertIn('IN_PROGRESS',txt);self.assertIn('Always use the `taskboard` skill to track substantive tasks',txt);self.assertIn(a,txt);self.assertEqual(static.read_text(),'# Static project instructions\n')
 def test_custom_harness_identity(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init');p=Path(d)/'.taskboard/config.json';c=json.loads(p.read_text());c['harness_env']['my-harness']=['MY_SID'];p.write_text(json.dumps(c))
   a=self.runcli(d,'add','A').stdout.strip();self.runcli(d,'doing',a,env={'MY_SID':'actual-session'})
   self.assertIn('actual-session',self.runcli(d,'search','actual-session').stdout)
 def test_new_harness_identities(self):
  cases=[
   ('opencode',{'OPENCODE_SESSION_ID':'ses_oc_1'},'ses_oc_1'),
   ('deepseek-harness',{'DSH_SESSION_ID':'dsh_1'},'dsh_1'),
   ('pi',{'PI_SESSION_ID':'pi_1'},'pi_1'),
   ('antigravity',{'ANTIGRAVITY_SESSION_ID':'agy_1'},'agy_1'),
   ('antigravity',{'GEMINI_SESSION_ID':'gem_1'},'gem_1'),
   ('hermes',{'HERMES_SESSION_ID':'hermes_1'},'hermes_1'),
   ('goose',{'GOOSE_SESSION_ID':'goose_1'},'goose_1'),
   ('openclaw',{'OPENCLAW_SESSION_ID':'claw_1'},'claw_1'),
   ('openclaw',{'OPENCLAW_SESSION_KEY':'claw_key_1'},'claw_key_1'),
   ('qoder',{'QODER_SESSION_ID':'qoder_1'},'qoder_1'),
   ('cursor',{'CURSOR_SESSION_ID':'cur_1'},'cur_1'),
   ('cursor',{'CURSOR_TRACE_ID':'cur_tr_1'},'cur_tr_1'),
   ('kiro',{'KIRO_SESSION_ID':'kiro_1'},'kiro_1'),
  ]
  for harness,env,sid in cases:
   with tempfile.TemporaryDirectory() as d:
    self.runcli(d,'init');a=self.runcli(d,'add','A').stdout.strip()
    self.runcli(d,'doing',a,env=env)
    out=self.runcli(d,'show',a).stdout
    self.assertIn(f'{harness}:{sid}',out)
 def test_watch_and_dep_add_wait(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   a=self.runcli(d,'add','Prereq A').stdout.strip()
   b=self.runcli(d,'add','Child B').stdout.strip()
   def finish_a():
    time.sleep(0.15)
    self.runcli(d,'done',a,env={'OPENCODE_SESSION_ID':'oc-1'})
   th=threading.Thread(target=finish_a)
   th.start()
   p=self.runcli(d,'dep','add',b,'--needs',a,'--wait','--timeout','3')
   th.join()
   self.assertIn('Dependency added',p.stdout)
   self.assertIn('DONE: '+a,p.stdout)
   self.assertIn('READY',self.runcli(d,'show',b).stdout)
 def test_watch_ready_and_blocked_and_timeout(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   a=self.runcli(d,'add','Prereq A').stdout.strip()
   b=self.runcli(d,'add','Child B').stdout.strip()
   self.runcli(d,'dep','add',b,'--needs',a)
   p_to=self.runcli(d,'wait',b,'--until','ready','--timeout','0.15',ok=False)
   self.assertIn('timed out',p_to.stderr)
   def finish_a():
    time.sleep(0.15)
    self.runcli(d,'done',a,env={'PI_SESSION_ID':'pi-1'})
   th=threading.Thread(target=finish_a)
   th.start()
   p_ready=self.runcli(d,'wait',b,'--until','ready','--timeout','3')
   th.join()
   self.assertIn('READY: '+b,p_ready.stdout)
   c=self.runcli(d,'add','Task C').stdout.strip()
   self.runcli(d,'block',c,'--reason','missing token',env={'DSH_SESSION_ID':'dsh-1'})
   p_blk=self.runcli(d,'wait',c,'--until','done','--timeout','1',ok=False)
   self.assertIn('blocked: missing token',p_blk.stderr)
 def test_search_bm25f_filters_cjk_fuzzy_and_json(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   a=self.runcli(d,'add','Fix OAuth login pageKey bug').stdout.strip()
   b=self.runcli(d,'add','修复用户登录鉴权问题').stdout.strip()
   c=self.runcli(d,'add','Legacy OAuth cleanup').stdout.strip()
   # Add Markdown body note to task b
   bp=Path(d)/'.taskboard'/'tasks'/(b+'.md')
   bp.write_text(bp.read_text()+'\n需要检查回调地址白名单\n')
   self.runcli(d,'doing',a,env={'OPENCODE_SESSION_ID':'oc-9'})
   self.runcli(d,'block',c,'--reason','waiting vendor key',env={'PI_SESSION_ID':'pi-9'})
   # Multi-word AND + negation
   out=self.runcli(d,'search','oauth','login','-legacy','--tasks-only').stdout
   self.assertIn(a,out);self.assertNotIn(c,out)
   # camelCase split
   self.assertIn(a,self.runcli(d,'search','page','key','--tasks-only').stdout)
   # CJK bigram & Markdown body search
   self.assertIn(b,self.runcli(d,'search','登录','--tasks-only').stdout)
   self.assertIn(b,self.runcli(d,'search','白名单','--tasks-only').stdout)
   # Structured filters without free-text query
   f_out=self.runcli(d,'search','status:BLOCKED','harness:pi').stdout
   self.assertIn(c,f_out);self.assertNotIn(a,f_out)
   # Event JSON keys should not false-match
   self.assertIn('No matches',self.runcli(d,'search','--events-only','--exact','from_sid').stdout)
   # Fuzzy fallback catches typo, --exact rejects it
   self.assertIn(a,self.runcli(d,'search','logni','--tasks-only').stdout)
   self.assertIn('No matches',self.runcli(d,'search','logni','--tasks-only','--exact').stdout)
   # JSON output
   j=json.loads(self.runcli(d,'search','oauth','--json','--limit','2').stdout)
   self.assertEqual(len(j['results']),2)
   self.assertIn('score',j['results'][0])
 def test_auto_sync_on_state_change_and_config_override(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   agents=Path(d)/'TASKS.md'
   self.assertTrue(agents.exists())
   self.assertFalse((Path(d)/'AGENTS.md').exists())
   self.assertIn('Always use the `taskboard` skill',agents.read_text())
   a=self.runcli(d,'add','Auto sync task').stdout.strip()
   self.assertTrue(a.startswith('t-'))
   self.assertNotIn('\n',a)
   agents=Path(d)/'TASKS.md'
   self.assertTrue(agents.exists())
   self.assertIn('READY —',agents.read_text())
   self.assertIn(a,agents.read_text())
   self.runcli(d,'doing',a,env={'OPENCODE_SESSION_ID':'oc-auto'})
   self.assertIn('IN_PROGRESS —',agents.read_text())
   cfg_p=Path(d)/'.taskboard'/'config.json'
   c=json.loads(cfg_p.read_text());c['context_file']=['TASKS.md','CLAUDE.md'];cfg_p.write_text(json.dumps(c))
   self.runcli(d,'done',a,env={'OPENCODE_SESSION_ID':'oc-auto'})
   claude=Path(d)/'CLAUDE.md'
   self.assertTrue(claude.exists())
   self.assertIn('completed',claude.read_text())
   self.assertIn('completed',agents.read_text())
 def test_global_and_project_config_precedence(self):
  gcfg=CLI.parent/'config.json'
  original=gcfg.read_bytes() if gcfg.exists() else None
  try:
   gcfg.write_text(json.dumps({'context_file':['GLOBAL.md'],'harness_env':{'global-h':['GLOBAL_SID']}}))
   with tempfile.TemporaryDirectory() as d:
    self.runcli(d,'init')
    a=self.runcli(d,'add','Global cfg task').stdout.strip()
    self.runcli(d,'doing',a,env={'GLOBAL_SID':'g-1'})
    self.assertIn('global-h:g-1',self.runcli(d,'show',a).stdout)
    self.assertTrue((Path(d)/'GLOBAL.md').exists())
    # Project config overrides global context_file while preserving global harness_env
    pcfg=Path(d)/'.taskboard'/'config.json'
    c=json.loads(pcfg.read_text());c['context_file']=['LOCAL.md'];pcfg.write_text(json.dumps(c))
    self.runcli(d,'done',a,env={'GLOBAL_SID':'g-1'})
    self.assertTrue((Path(d)/'LOCAL.md').exists())
  finally:
   if original is None: gcfg.unlink(missing_ok=True)
   else: gcfg.write_bytes(original)
 def test_note_and_show_and_done_handoff_notes(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   a=self.runcli(d,'add','Implement auth','--desc','Support JWT and refresh tokens').stdout.strip()
   self.runcli(d,'doing',a,env={'OPENCODE_SESSION_ID':'oc-1'})
   self.runcli(d,'note',a,'Added JWT middleware',env={'OPENCODE_SESSION_ID':'oc-1'})
   self.runcli(d,'handoff',a,'--to','pi-2','--to-harness','pi','--note','Need refresh token tests',env={'OPENCODE_SESSION_ID':'oc-1'})
   self.runcli(d,'doing',a,env={'PI_SESSION_ID':'pi-2'})
   self.runcli(d,'done',a,'--note','All tests passing',env={'PI_SESSION_ID':'pi-2'})
   shown=self.runcli(d,'show',a).stdout
   self.assertIn('Description:',shown)
   self.assertIn('Support JWT and refresh tokens',shown)
   self.assertIn('Added JWT middleware',shown)
   self.assertIn('Need refresh token tests',shown)
   self.assertIn('All tests passing',shown)
   self.assertIn(a,self.runcli(d,'search','JWT','middleware').stdout)
 def test_bin_wrapper_unblock_list_status_and_guardrails(self):
  bin_cli=Path(__file__).resolve().parents[1]/'bin'/'taskboard'
  with tempfile.TemporaryDirectory() as d:
   e=os.environ.copy()
   for k in HARNESS_VARS:e.pop(k,None)
   p=subprocess.run([sys.executable,str(bin_cli),'--version'],cwd=d,env=e,text=True,capture_output=True)
   self.assertEqual(p.returncode,0);self.assertIn('0.1.7',p.stdout)
   self.runcli(d,'init')
   a=self.runcli(d,'add','Task A').stdout.strip()
   b=self.runcli(d,'add','Task B').stdout.strip()
   self.runcli(d,'dep','add',b,'--needs',a)
   # Ambiguous harness fails without --harness, succeeds with --harness
   amb={'CODEX_THREAD_ID':'c1','OPENCODE_SESSION_ID':'o1'}
   self.assertIn('Ambiguous',self.runcli(d,'doing',a,env=amb,ok=False).stderr)
   self.runcli(d,'doing',a,env=amb,ok=False)
   self.runcli(d,'doing',a,'--harness','opencode',env=amb)
   # Cannot claim WAITING task
   self.runcli(d,'doing',b,env={'PI_SESSION_ID':'p1'},ok=False)
   # Block & unblock task B -> returns to WAITING since A is not DONE
   self.runcli(d,'block',b,'--reason','hold',env={'PI_SESSION_ID':'p1'})
   self.assertIn('BLOCKED',self.runcli(d,'show',b).stdout)
   self.runcli(d,'unblock',b)
   self.assertIn('WAITING',self.runcli(d,'show',b).stdout)
   # Complete A -> B becomes READY; list hides DONE unless --all
   self.runcli(d,'done',a,env={'OPENCODE_SESSION_ID':'o1'})
   self.assertNotIn(a,self.runcli(d,'list').stdout)
   self.assertIn(a,self.runcli(d,'list','--all').stdout)
   self.assertIn('DONE',self.runcli(d,'status').stdout)
   # Cannot claim DONE task
   self.runcli(d,'doing',a,env={'OPENCODE_SESSION_ID':'o1'},ok=False)
   # TASKBOARD_HARNESS + TASKBOARD_SID explicit override
   self.runcli(d,'doing',b,env={'TASKBOARD_HARNESS':'custom-ci','TASKBOARD_SID':'ci-99'},ok=False)
   self.runcli(d,'assign',b,'--to','ci-99','--to-harness','custom-ci','--force',env={'TASKBOARD_HARNESS':'coordinator','TASKBOARD_SID':'coord-1'})
   self.runcli(d,'doing',b,env={'TASKBOARD_HARNESS':'custom-ci','TASKBOARD_SID':'ci-99'})
   self.assertIn('custom-ci:ci-99',self.runcli(d,'show',b).stdout)
   # Path traversal in context_file rejected
   pcfg=Path(d)/'.taskboard'/'config.json'
   c=json.loads(pcfg.read_text());c['context_file']=['../escape.md'];pcfg.write_text(json.dumps(c))
   self.assertIn('inside project root',self.runcli(d,'sync',ok=False).stderr)
 def test_wait_task_ready_blocked_and_already_done(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   a=self.runcli(d,'add','Prerequisite').stdout.strip()
   b=self.runcli(d,'add','Dependent').stdout.strip()
   self.runcli(d,'dep','add',b,'--needs',a)
   self.runcli(d,'done',a,env={'PI_SESSION_ID':'p1'})
   self.assertIn('DONE: '+a,self.runcli(d,'wait',a,'--timeout','1').stdout)
   self.assertIn('READY: '+b,self.runcli(d,'wait',b,'--until','ready','--timeout','1').stdout)
   c=self.runcli(d,'add','Blocked prerequisite').stdout.strip()
   d_task=self.runcli(d,'add','Blocked dependent').stdout.strip()
   self.runcli(d,'dep','add',d_task,'--needs',c)
   self.runcli(d,'block',c,'--reason','upstream broken',env={'PI_SESSION_ID':'p1'})
   err=self.runcli(d,'wait',d_task,'--until','ready','--timeout','1',ok=False).stderr
   self.assertIn('upstream broken',err)

 def test_search_or_phrases_limit_and_auto_sync_disable(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   pcfg=Path(d)/'.taskboard'/'config.json'
   c=json.loads(pcfg.read_text());c['auto_sync']=False;pcfg.write_text(json.dumps(c));(Path(d)/'TASKS.md').unlink(missing_ok=True)
   a=self.runcli(d,'add','Fix OAuth login flow').stdout.strip()
   b=self.runcli(d,'add','Setup Redis cache').stdout.strip()
   d2=self.runcli(d,'add','Login via OAuth callback').stdout.strip()
   # auto_sync: false does not create TASKS.md, but context/dry-run still prints preview
   self.assertFalse((Path(d)/'TASKS.md').exists())
   self.assertIn('## Taskboard',self.runcli(d,'context').stdout)
   self.assertFalse((Path(d)/'TASKS.md').exists())
   # OR query
   or_out=self.runcli(d,'search','redis','OR','flow','--tasks-only').stdout
   self.assertIn(a,or_out);self.assertIn(b,or_out)
   # Exact quoted phrase
   ph_out=self.runcli(d,'search','"OAuth login"','--tasks-only').stdout
   self.assertIn(a,ph_out);self.assertNotIn(d2,ph_out)
   # Limit truncation & --limit 0
   lim_out=self.runcli(d,'search','oauth','--tasks-only','--limit','1').stdout
   self.assertIn('more matches',lim_out)
   all_out=self.runcli(d,'search','oauth','--tasks-only','--limit','0').stdout
   self.assertNotIn('more matches',all_out);self.assertIn(a,all_out);self.assertIn(d2,all_out)
 def test_multiple_boards_and_default_board(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   default_task=self.runcli(d,'add','Default task').stdout.strip()
   self.runcli(d,'board','create','frontend')
   front_task=self.runcli(d,'--board','frontend','add','Frontend task').stdout.strip()
   self.assertIn(default_task,self.runcli(d,'list').stdout)
   self.assertNotIn(front_task,self.runcli(d,'list').stdout)
   self.assertIn(front_task,self.runcli(d,'--board','frontend','list').stdout)
   self.assertIn(f'`default:{default_task}` READY', (Path(d)/'TASKS.md').read_text())
   self.assertIn(f'`frontend:{front_task}` READY', (Path(d)/'TASKS.md').read_text())
   self.runcli(d,'--board','frontend','dep','add',front_task,'--needs',default_task,ok=False)
   self.runcli(d,'board','use','frontend')
   self.assertIn(front_task,self.runcli(d,'list').stdout)
   self.assertIn(default_task,self.runcli(d,'--board','default','list').stdout)
   self.assertIn('frontend',self.runcli(d,'board','list').stdout)
   self.runcli(d,'board','delete','frontend',ok=False)
   self.runcli(d,'board','use','default')
   self.runcli(d,'board','delete','frontend','--force')
   self.runcli(d,'board','list')
 def test_sync_aggregates_all_boards_and_enriches_recent_activity(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   default_id=self.runcli(d,'add','Default implementation').stdout.strip()
   self.runcli(d,'doing',default_id,env={'PI_SESSION_ID':'pi-default'})
   self.runcli(d,'board','create','frontend')
   front_id=self.runcli(d,'--board','frontend','add','Frontend redesign').stdout.strip()
   self.runcli(d,'--board','frontend','doing',front_id,env={'OPENCODE_SESSION_ID':'oc-front'})
   self.runcli(d,'--board','frontend','sync')
   content=(Path(d)/'TASKS.md').read_text()
   self.assertIn(f'`default:{default_id}` IN_PROGRESS — Default implementation',content)
   self.assertIn(f'`frontend:{front_id}` IN_PROGRESS — Frontend redesign',content)
   self.assertIn('### Active tasks (2)',content)
   self.assertIn('### Recent Activity',content)
   self.assertRegex(content,r'- `\d{2}-\d{2} \d{2}:\d{2}`')
   recent=content.split('### Recent Activity',1)[1]
   self.assertIn('Frontend redesign',recent)
   self.assertIn('Default implementation',recent)
   self.assertIn('pi:-default',content)
   self.assertIn('opencode:oc-front',content)
   self.assertEqual(content.count('## Taskboard'),1)

 def test_recent_activity_groups_notes_and_session_refs(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   creator={'CODEX_THREAD_ID':'creator-12345678'}
   worker={'PI_SESSION_ID':'worker-abcdefgh'}
   receiver={'OPENCODE_SESSION_ID':'receiver-87654321'}
   tid=self.runcli(d,'add','Grouped work','--to','worker-abcdefgh','--to-harness','pi',env=creator).stdout.strip()
   self.runcli(d,'doing',tid,env=worker)
   self.runcli(d,'note',tid,'Progress note '+('x'*100),env=worker)
   self.runcli(d,'handoff',tid,'--to','receiver-87654321','--to-harness','opencode','--note','Please verify',env=worker)
   self.runcli(d,'doing',tid,env=receiver)
   self.runcli(d,'done',tid,'--note','Verified',env=receiver)
   path=Path(d)/'.taskboard'/'events.jsonl'
   events=[json.loads(line) for line in path.read_text().splitlines()]
   # Make the timeline deterministic, including a 30-second inclusive boundary.
   for i,e in enumerate(events):
    e['at']='2026-01-01T00:00:'+('00' if i==0 else '30')+'+00:00'
   path.write_text(''.join(json.dumps(e)+'\n' for e in events))
   self.runcli(d,'sync')
   recent=(Path(d)/'TASKS.md').read_text().split('### Recent Activity',1)[1]
   lines=[l for l in recent.splitlines() if l.startswith('- ')]
   self.assertEqual(len(lines),1)
   self.assertIn('created (codex:12345678)',lines[0])
   self.assertIn('assigned (codex:12345678 → pi:abcdefgh)',lines[0])
   self.assertIn('started (pi:abcdefgh)',lines[0])
   self.assertIn('note (pi:abcdefgh): Progress note',lines[0])
   self.assertNotIn('x'*100,lines[0])
   self.assertIn('handed off (pi:abcdefgh → opencode:87654321): Please verify',lines[0])
   self.assertIn('completed (opencode:87654321): Verified',lines[0])
   self.assertNotIn('creator-12345678',lines[0])
   self.assertNotIn(':…',lines[0])
   # Another task may interleave, without preventing coalescing for this task.
   other=self.runcli(d,'add','Independent').stdout.strip()
   events=[json.loads(line) for line in path.read_text().splitlines()]
   events[-1]['at']='2026-01-01T00:00:15+00:00'
   events[0]['at']='2025-12-31T23:59:59+00:00'
   path.write_text(''.join(json.dumps(e)+'\n' for e in events))
   self.runcli(d,'sync')
   recent=(Path(d)/'TASKS.md').read_text().split('### Recent Activity',1)[1]
   lines=[l for l in recent.splitlines() if l.startswith('- ')]
   self.assertEqual(len(lines),3)
   self.assertIn(tid,lines[0]);self.assertIn(other,lines[1]);self.assertIn(tid,lines[2])
   self.assertIn('created',lines[2]);self.assertNotIn('created',lines[0])

 def test_compact_context_global_limits_and_details(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   path=Path(d)/'TASKS.md'
   self.assertNotIn('### Active tasks',path.read_text())
   self.assertNotIn('### Recent Activity',path.read_text())
   self.runcli(d,'board','create','frontend')
   ids=[self.runcli(d,'add',f'Task {i}').stdout.strip() for i in range(6)]
   other=[self.runcli(d,'--board','frontend','add',f'Frontend {i}').stdout.strip() for i in range(6)]
   self.runcli(d,'doing',ids[-1],env={'PI_SESSION_ID':'secret-session'})
   self.runcli(d,'--board','frontend','block',other[-1],'--reason','Detailed blocker',env={'PI_SESSION_ID':'secret-session'})
   content=path.read_text()
   active,recent=content.split('### Recent Activity',1)
   self.assertIn('### Active tasks (12)',active)
   self.assertEqual(sum(line.startswith('- `') for line in active.splitlines()),10)
   self.assertEqual(sum(line.startswith('- `') for line in recent.splitlines()),5)
   self.assertIn('+ 2 more tasks',active)
   self.assertIn(f'`default:{ids[-1]}` IN_PROGRESS',active)
   self.assertNotIn('secret-session',content);self.assertIn('pi:-session',content)
   self.assertNotIn('Detailed blocker',content)
   self.assertIn('Detailed blocker',self.runcli(d,'--board','frontend','show',other[-1]).stdout)
   cfg=Path(d)/'.taskboard/config.json'
   c=json.loads(cfg.read_text());c.update(max_context_tasks=3,max_recent_events=2);cfg.write_text(json.dumps(c))
   self.runcli(d,'sync')
   active,recent=path.read_text().split('### Recent Activity',1)
   self.assertEqual(sum(line.startswith('- `') for line in active.splitlines()),3)
   self.assertEqual(sum(line.startswith('- `') for line in recent.splitlines()),2)
   self.runcli(d,'board','use','frontend')
   self.runcli(d,'sync')
   self.assertIn(f'`default:{ids[-1]}` IN_PROGRESS',path.read_text())

 def test_edit_task_title_and_description_preserves_notes(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   tid=self.runcli(d,'add','Old title','--desc','Old description').stdout.strip()
   self.runcli(d,'note',tid,'A progress note',env={'PI_SESSION_ID':'editor'})
   self.runcli(d,'edit',tid,'--title','New title','--desc','New description')
   shown=self.runcli(d,'show',tid).stdout
   self.assertIn('New title',shown)
   self.assertIn('Description:\nNew description',shown)
   self.assertIn('A progress note',shown)
   self.assertNotIn('Old description',shown)
   update_event=next(json.loads(line) for line in (Path(d)/'.taskboard'/'events.jsonl').read_text().splitlines() if json.loads(line).get('type')=='task_updated')
   self.assertEqual(update_event['previous'],{'title':'Old title','desc':'Old description'})
   self.assertIn('New title',(Path(d)/'TASKS.md').read_text())
   self.assertIn(tid,self.runcli(d,'search','New description','--tasks-only').stdout)
   self.runcli(d,'edit',tid,'--desc','')
   self.assertNotIn('New description',self.runcli(d,'show',tid).stdout)
   self.runcli(d,'edit',tid,ok=False)
   self.runcli(d,'edit',tid,'--title','   ',ok=False)

 def test_edit_migrates_legacy_description_without_losing_notes(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   tid=self.runcli(d,'add','Legacy task','--desc','Original legacy description').stdout.strip()
   task_path=Path(d)/'.taskboard'/'tasks'/(tid+'.md')
   raw=task_path.read_text(encoding='utf-8')
   raw=raw.replace('description: \"Original legacy description\"\n','')
   raw=raw.replace('\n---\n\n','\n---\n\nOriginal legacy description\n')
   task_path.write_text(raw,encoding='utf-8')
   self.runcli(d,'note',tid,'Keep this note',env={'PI_SESSION_ID':'legacy-editor'})
   self.runcli(d,'edit',tid,'--desc','Updated description')
   shown=self.runcli(d,'show',tid).stdout
   self.assertIn('Description:\nUpdated description',shown)
   self.assertIn('Keep this note',shown)
   self.assertNotIn('Original legacy description',shown)

 def test_board_rename_preserves_data_and_updates_default(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   self.runcli(d,'board','create','old-board')
   tid=self.runcli(d,'--board','old-board','add','Keep me').stdout.strip()
   events_path=Path(d)/'.taskboard'/'boards'/'old-board'/'events.jsonl'
   before_events=events_path.read_text()
   self.runcli(d,'board','use','old-board')
   self.runcli(d,'board','rename','old-board','new-board')
   self.assertFalse((Path(d)/'.taskboard'/'boards'/'old-board').exists())
   self.assertIn(tid,self.runcli(d,'list').stdout)
   self.assertIn(tid,self.runcli(d,'--board','new-board','list').stdout)
   config=json.loads((Path(d)/'.taskboard'/'config.json').read_text())
   self.assertEqual(config['default_board'],'new-board')
   self.assertIn('`new-board:', (Path(d)/'TASKS.md').read_text())
   moved_events=(Path(d)/'.taskboard'/'boards'/'new-board'/'events.jsonl').read_text()
   self.assertTrue(moved_events.startswith(before_events))
   self.assertIn('board_renamed',moved_events)
   self.runcli(d,'board','rename','default','x',ok=False)
   self.runcli(d,'board','rename','new-board','default',ok=False)
   self.runcli(d,'board','create','other')
   self.runcli(d,'board','rename','new-board','other',ok=False)
   self.runcli(d,'board','rename','new-board','renamed')

 def test_watch_event_and_cursor(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   self.runcli(d,'watch-next','unexpected-task-id',ok=False)
   tid=self.runcli(d,'add','Watch target').stdout.strip()
   def add_note():
    time.sleep(0.2)
    self.runcli(d,'note',tid,'new event',env={'PI_SESSION_ID':'watcher'})
   th=threading.Thread(target=add_note);th.start()
   result=json.loads(self.runcli(d,'watch-next','--event','task.noted','--timeout','3','--json').stdout)
   th.join()
   self.assertEqual(result['event']['type'],'task_noted')
   self.assertEqual(result['event']['task'],tid)
   cursor=result['cursor']
   self.assertGreater(cursor,0)
   # A cursor points just after the matched event and can resume without replaying it.
   def add_task():
    time.sleep(0.2)
    self.runcli(d,'add','Next event')
   th=threading.Thread(target=add_task);th.start()
   board_event=json.loads(self.runcli(d,'watch-next','--event','task.created','--since',str(cursor),'--timeout','3','--json').stdout)
   th.join()
   self.assertEqual(board_event['event']['type'],'task_created')
   self.assertIn('DONE:',self.runcli(d,'done',tid,'--harness','pi','--sid','watcher').stdout.replace('Completed','DONE:'))
 def test_watch_specific_task_updates(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   target=self.runcli(d,'add','Target task').stdout.strip()
   other=self.runcli(d,'add','Unrelated task').stdout.strip()
   self.runcli(d,'watch-next','--task','missing-task',ok=False)
   def make_changes():
    time.sleep(0.2)
    self.runcli(d,'note',other,'unrelated change',env={'PI_SESSION_ID':'watcher'})
    time.sleep(0.2)
    self.runcli(d,'edit',target,'--desc','Target description changed')
   th=threading.Thread(target=make_changes); th.start()
   result=json.loads(self.runcli(d,'watch-next','--task',target,'--event','task.updated','--timeout','3','--json').stdout)
   th.join()
   self.assertEqual(result['event']['type'],'task_updated')
   self.assertEqual(result['event']['task'],target)
   self.assertEqual(result['event']['desc'],'Target description changed')
   self.assertEqual(result['event']['previous']['desc'],'')

 def test_assignment_self_add_doing_handoff_and_reassignment(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init')
   a=self.runcli(d,'add','Assigned at creation','--self',env={'OPENCODE_SESSION_ID':'worker-a'}).stdout.strip()
   self.assertIn('Assignee: opencode:worker-a',self.runcli(d,'show',a).stdout)
   self.runcli(d,'doing',a,env={'OPENCODE_SESSION_ID':'worker-a'})
   self.runcli(d,'note',a,'progress',env={'OPENCODE_SESSION_ID':'worker-b'},ok=False)
   self.runcli(d,'done',a,env={'OPENCODE_SESSION_ID':'worker-b'},ok=False)
   self.runcli(d,'assign',a,'--to','worker-b','--to-harness','opencode','--force',env={'OPENCODE_SESSION_ID':'coordinator'})
   self.runcli(d,'done',a,env={'OPENCODE_SESSION_ID':'worker-a'},ok=False)
   self.runcli(d,'doing',a,env={'OPENCODE_SESSION_ID':'worker-b'})
   self.runcli(d,'done',a,env={'OPENCODE_SESSION_ID':'worker-b'})
   self.assertIn('Assignee: opencode:worker-b',self.runcli(d,'show',a).stdout)
   self.assertIn('task_assigned',(Path(d)/'.taskboard'/'events.jsonl').read_text())
 def test_doing_implicitly_assigns_and_is_exclusive(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init'); tid=self.runcli(d,'add','Shared work').stdout.strip()
   self.runcli(d,'doing',tid,env={'PI_SESSION_ID':'worker-a'})
   shown=self.runcli(d,'show',tid).stdout
   self.assertIn('Assignee: pi:worker-a',shown)
   self.runcli(d,'doing',tid,env={'PI_SESSION_ID':'worker-b'},ok=False)

 def test_assignment_is_atomic_for_competing_workers(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init'); tid=self.runcli(d,'add','Race').stdout.strip()
   results=[]
   def assign(sid):
    env=os.environ.copy()
    for key in HARNESS_VARS: env.pop(key,None)
    env['PI_SESSION_ID']=sid
    results.append(subprocess.run([sys.executable,str(CLI),'assign',tid,'--self'],cwd=d,env=env,text=True,capture_output=True))
   a=threading.Thread(target=assign,args=('worker-a',)); b=threading.Thread(target=assign,args=('worker-b',))
   a.start(); b.start(); a.join(); b.join()
   self.assertEqual(sum(x.returncode==0 for x in results),1)
   self.assertEqual(sum(x.returncode!=0 for x in results),1)
   shown=self.runcli(d,'show',tid).stdout
   self.assertTrue('pi:worker-a' in shown or 'pi:worker-b' in shown)
 def test_unassign_releases_in_progress_task(self):
  with tempfile.TemporaryDirectory() as d:
   self.runcli(d,'init'); tid=self.runcli(d,'add','Release').stdout.strip()
   self.runcli(d,'doing',tid,env={'PI_SESSION_ID':'worker-a'})
   self.runcli(d,'unassign',tid,'--force',env={'PI_SESSION_ID':'coordinator'})
   shown=self.runcli(d,'show',tid).stdout
   self.assertIn('READY',shown); self.assertIn('Assignee: unassigned',shown)
 def test_version_and_no_lifecycle_commands(self):
  with tempfile.TemporaryDirectory() as d:
   self.assertIn('0.1.7',self.runcli(d,'--version').stdout)
   self.runcli(d,'init')
   for cmd in ('start','stop','start-session','conclude-session'):
    self.runcli(d,cmd,ok=False)
if __name__=='__main__':unittest.main()
