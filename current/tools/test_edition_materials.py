"""Static reader-edition checks; do not claim product/API execution."""
import hashlib,importlib.util,json,unittest
from pathlib import Path
EDITION=Path(__file__).resolve().parents[1]
PUBLIC=EDITION.parents[1]
spec=importlib.util.spec_from_file_location('edition_builder',Path(__file__).with_name('build_learning_bundle.py'))
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
class EditionTests(unittest.TestCase):
 def test_automatic_steps_follow_book_order_and_keep_a_reader_gate(self):
  entries=[
   {'id':'P22-01','kind':'tutor','target':'coding-assistant'},
   {'id':'P22-02','kind':'main','target':'coding-assistant'},
   {'id':'P22-09','kind':'tutor','target':'coding-assistant'},
   {'id':'C22-01','kind':'main','target':'service-chat','when':'실제 대화창에서 확인'},
  ]
  book_order='\n'.join(f'[요청](https://www.studyailab.com/dev/14#{step})'
                       for step in ('P22-01','P22-02','C22-01','P22-09'))
  settings={'before':{'P22-02':[['R14-01','필요한 결과를 확인합니다.']]},
            'instructions':{'P22-09':'완료 기준을 확인합니다.'},'result_review':'챗봇 화면과 확인 결과를 보여줍니다.'}
  result=builder.automatic_steps('14',book_order,entries,settings)
  self.assertEqual([(step['id'],step['kind']) for step in result],
                   [('R14-01','reader'),('P22-02','prompt'),('C22-01','reader'),('P22-09','close')])
  self.assertEqual(result[2]['instruction'],'실제 대화창에서 확인')
  self.assertEqual(result[-1]['instruction'],'완료 기준을 확인합니다. 챗봇 화면과 확인 결과를 보여줍니다.')
  with self.assertRaisesRegex(ValueError,'unique manuscript anchors'):
   builder.automatic_steps('14',book_order.replace('#C22-01','#P22-02'),entries,settings)

 def test_automatic_steps_keep_permission_and_repair_optional(self):
  settings=json.loads((EDITION/'tutor/automatic-steps.json').read_text(encoding='utf-8'))
  self.assertEqual(set(settings),{f'{chapter:02d}' for chapter in range(1,21)})
  for chapter in settings.values():
   self.assertTrue(chapter['result_review'].strip())
  step_id,instruction=settings['01']['before']['P01-05'][0]
  self.assertEqual(step_id,'R01-01')
  self.assertIn('movie-report-2024.xlsx',instruction)
  self.assertLess(instruction.index('직접 엽니다'),instruction.index('확인받습니다'))

  self.assertIn('P02-05',settings['02']['conditional'])
  self.assertIn('C17-04',settings['19']['conditional'])
  self.assertEqual(settings['20']['close'],'P18-11')
  self.assertIn('R20-07',[step[0] for step in settings['20']['before']['P18-11']])

 def test_automatic_environment_copy_is_self_contained_for_each_scope(self):
  prompts=json.loads((EDITION/'tutor/automatic-environment-prompts.json').read_text(encoding='utf-8'))
  self.assertEqual(set(prompts),{'prepare','book'})
  fields=('MCP나 Python 없이','Windows 기본 셸','WSL 셸','macOS 셸',
          'movie-report','apartment-explorer','ai-stock-briefing','ai-shorts-maker',
          '.studyailab/environment.json','P01-01','https://mcp.studyailab.com',
          'https://www.studyailab.com/dev/01#P01-01')
  for mode,body in prompts.items():
   self.assertLessEqual(len(body.encode('utf-8')),8192)
   self.assertIn(f'모드는 {mode}',body)
   self.assertTrue(all(field in body for field in fields))
  self.assertIn('1장 실습이나 Python 설치를 시작하지 마',prompts['prepare'])
  self.assertIn('책 끝까지 자동 실행해줘',prompts['book'])
  self.assertIn('마지막 실습인 20장',prompts['book'])
  for name in ('TUTOR.md','automatic-run.md','automatic-environment.md'):
   self.assertLessEqual((EDITION/'tutor'/name).stat().st_size,8192,name)

 def test_mapping_is_bijective_and_excludes_old_comment_lessons(self):
  m=json.loads((EDITION/'migration-manifest.json').read_text());rows=m['chapter_rows']
  self.assertEqual([(r['legacy_chapter'],r['display_chapter']) for r in rows],[(21,13),(22,14),(13,15),(14,16),(15,17),(16,18),(17,19),(18,20)])
  self.assertEqual(m['excluded_legacy_chapters'],[19,20])
  self.assertFalse(m['unchanged_chapters_01_12']['worktree_dirty_changes_included'])
 def test_exact_prompt_and_service_copies_match_guide_hashes(self):
  for n in range(13,21):
   d=EDITION/f'tutor/chapters/ch{n}';g=json.loads((d/'prompt-guide.json').read_text())
   self.assertEqual((d/'prompts.md').read_bytes(),(EDITION/f'chapters/ch{n}/prompts.md').read_bytes())
   for e in g['entries']:
    kind='chat' if e['source']=='service-questions.md' else 'prompt'
    body=builder.prompts((d/e['source']).read_text(),kind)[e['block_index']-1]
    self.assertEqual(hashlib.sha256(body.encode()).hexdigest(),e['sha256'])
 def test_objectives_and_dependencies_are_namespaced(self):
  for n in range(13,21):
   d=EDITION/f'tutor/chapters/ch{n}';c=json.loads((d/'chapter.json').read_text());g=json.loads((d/'prompt-guide.json').read_text());ids={x['id'] for x in c['objectives']}
   self.assertTrue(all(i.startswith('develop-') for i in ids))
   self.assertTrue(all(set(o['depends_on'])<=ids for o in c['objectives']))
   self.assertTrue(all(set(e['objective_ids'])<=ids for e in g['entries']))
 def test_stable_prompt_ids_do_not_follow_display_numbers(self):
  for n,pid in [(13,'P21-01'),(14,'C22-01'),(15,'P13-01'),(19,'C17-01'),(20,'P18-01')]:
   g=json.loads((EDITION/f'tutor/chapters/ch{n}/prompt-guide.json').read_text());self.assertIn(pid,[e['id'] for e in g['entries']])
  settings=json.loads((EDITION/'tutor/chapters/ch19/prompt-guide.json').read_text())
  env=next(e for e in settings['entries'] if e['id']=='C17-01')
  self.assertEqual((env['source'],env['target']),('prompts.md','coding-assistant'))
 def test_production_scope_has_no_registration_or_comment_automation(self):
  d=EDITION/'tutor/chapters/ch20';c=json.loads((d/'chapter.json').read_text());g=json.loads((d/'prompt-guide.json').read_text())
  self.assertNotIn('P-FINISH-COMMENT-01',[e['id'] for e in g['entries']])
  self.assertFalse(any('first-comment' in o['id'] for o in c['objectives']))
  self.assertFalse((EDITION/'tools/first_comment.py').exists())
  self.assertNotIn('19장의 댓글 도구',c['handoff'])
 def test_explicit_part_sources_and_selection_prompt_are_preserved(self):
  parts=json.loads((EDITION/'part-sources.json').read_text())
  self.assertEqual([p['manuscript'] for p in parts['parts']],[f'book/part-{n:02d}.md' for n in range(1,6)])
  self.assertEqual([n for p in parts['parts'] for n in p['chapters']],list(range(1,21)))
  self.assertEqual(parts['parts'][0]['chapters'],[1,2,3,4,5])
  self.assertEqual(parts['parts'][1]['chapters'],[6,7,8])
  g=json.loads((EDITION/'tutor/chapters/ch18/prompt-guide.json').read_text())
  self.assertEqual([e['id'] for e in g['entries']],['P16-01','P16-02','P16-03','P16-SELECT-01','P16-04','P16-05','P16-ADOPT-01','P16-06'])
 def test_sources_are_not_copied_or_execution_inherited(self):
  registry=json.loads((EDITION/'tutor/source-registry.json').read_text());self.assertEqual(len(registry['chapters']),20)
  for n in range(13,21):
   self.assertFalse((EDITION/f'chapters/ch{n}/source').exists());self.assertFalse(registry['chapters'][f'ch{n}']['execution_verified'])
 def test_web_only_chatbot_and_design_path_are_current(self):
  for n in range(13,21):
   d=EDITION/f'tutor/chapters/ch{n}'
   for f in d.iterdir():
    if f.is_file():self.assertNotIn('docs/ch21-chat-design.md',f.read_text())
  for n in [15,16,17]:
   c=json.loads((EDITION/f'tutor/chapters/ch{n}/chapter.json').read_text());self.assertIn('web only',c['native_chatbot_scope'])
 def test_finale_has_one_prompt_and_no_old_comment_handoff(self):
  d=EDITION/'chapters/part-05-finale';self.assertEqual(len(builder.prompts((d/'prompts.md').read_text())),1)
  self.assertNotIn('댓글 조회와 답글 초안',(d/'guidance.md').read_text())
if __name__=='__main__':unittest.main()
