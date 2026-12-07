#!/usr/bin/env python3
"""Build the public learning bundle from the 20-chapter development book."""
from pathlib import Path
import argparse,copy,hashlib,json,re,subprocess,tempfile,os

def safe_path(root, relative):
 path=Path(relative)
 if path.is_absolute() or '..' in path.parts or not path.parts:raise ValueError('Unsafe relative path')
 candidate=root/path
 for part in [candidate,*candidate.parents]:
  if part == root:break
  if part.is_symlink():raise ValueError('Symlink input/output is not allowed')
 if not candidate.resolve().is_relative_to(root.resolve()):raise ValueError('Path escaped root')
 return candidate

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')
def strict(path):
 raw=path.read_bytes()
 if raw.startswith(b'\xef\xbb\xbf') or b'\r' in raw:raise ValueError(f'Noncanonical UTF8/LF input: {path.name}')
 return raw.decode('utf-8',errors='strict')
def read(path):return json.loads(strict(path))
def prompts(text,kind="prompt"):
 if kind != "prompt":
  text=re.sub(r"(?m)^([~`]{3,})prompt[ \t]*$",r"\1ignored-prompt",text)
  text=re.sub(r"(?m)^([~`]{3,})"+re.escape(kind)+r"[ \t]*$",r"\1prompt",text)
 blocks=[]
 lines=text.splitlines(keepends=True);i=0
 while i<len(lines):
  m=re.fullmatch(r'(\s*)(~{3,}|`{3,})prompt[^\n]*\n?',lines[i])
  if not m:i+=1;continue
  fence=m.group(2);i+=1;body=[]
  while i<len(lines) and not re.fullmatch(r'\s*'+re.escape(fence[0])+r'{'+str(len(fence))+r',}\s*\n?',lines[i]):body.append(lines[i]);i+=1
  if i==len(lines):raise ValueError('Unclosed prompt fence')
  value=''.join(body)
  if value.endswith('\n'):value=value[:-1]
  blocks.append(value);i+=1
 return blocks

def automatic_steps(chapter, manuscript, entries, settings):
 """Order steps by published anchors and insert the reader tasks between them."""
 # Guides can group Code prompts and browser questions differently from the book.
 by_id={entry['id']:entry for entry in entries}
 anchors=re.findall(r'https://www\.studyailab\.com/dev/'+chapter+r'#([A-Z0-9-]+)\)',manuscript)
 ordered=[item for item in anchors if item in by_id]
 if len(ordered)!=len(by_id) or set(ordered)!=set(by_id):
  raise ValueError(f'{chapter}: automatic steps must have unique manuscript anchors')
 if not ordered or by_id[ordered[0]]['kind']!='tutor':
  raise ValueError(f'{chapter}: missing chapter start')
 remaining=ordered[1:]
 before=settings.get('before',{})
 instructions=settings.get('instructions',{})
 conditional=set(settings.get('conditional',[]))
 close=settings.get('close')
 if close is None and remaining and by_id[remaining[-1]]['kind']=='tutor':
  close=remaining[-1]
 if not (set(before)|set(instructions)|conditional)<=set(remaining):
  raise ValueError(f'{chapter}: unknown automatic step reference')
 if close is not None and (not remaining or close!=remaining[-1] or close in conditional):
  raise ValueError(f'{chapter}: close must be the final required step')
 result=[]
 review=settings.get('result_review')
 if review is not None and (not isinstance(review,str) or not review.strip()):
  raise ValueError(f'{chapter}: invalid result review')
 for prompt_id in remaining:
  for step_id,instruction in before.get(prompt_id,[]):
   if not re.fullmatch(r'R'+chapter+r'-[0-9]{2}',step_id) or not isinstance(instruction,str) or not instruction.strip():
    raise ValueError(f'{chapter}: invalid reader step')
   result.append({'id':step_id,'kind':'reader','instruction':instruction})
  entry=by_id[prompt_id]
  if prompt_id==close:kind='close'
  elif prompt_id in conditional or entry['kind']=='conditional':kind='conditional'
  elif entry['target']!='coding-assistant':kind='reader'
  elif entry['kind']=='main':kind='prompt'
  else:raise ValueError(f'{chapter}: unexpected intermediate tutor step {prompt_id}')
  step={'id':prompt_id,'kind':kind}
  instruction=instructions.get(prompt_id)
  if instruction is not None:
   if not isinstance(instruction,str) or not instruction.strip():
    raise ValueError(f'{chapter}: invalid automatic step instruction')
   step['instruction']=instruction
  elif kind=='reader':
   step['instruction']=entry['when']
  result.append(step)
 if close is None:result.append({'id':f'END-{chapter}','kind':'close'})
 if review:
  final=result[-1]
  final['instruction']=' '.join(filter(None,(final.get('instruction'),review)))
 if len({step['id'] for step in result})!=len(result):
  raise ValueError(f'{chapter}: duplicate automatic step ID')
 return result

def build(public,manuscript,output,include_support=False,legacy_revision=None):
 legacy_revision=legacy_revision or read(safe_path(public,"current/migration-manifest.json"))["unchanged_chapters_01_12"]["fixed_revision"]
 if not re.fullmatch(r"[0-9a-f]{40}",legacy_revision):raise ValueError("A fixed legacy Git commit is required")
 def legacy(relative):return subprocess.check_output(["git","show",f"{legacy_revision}:{relative}"],cwd=public)
 # Never replace a previous release or follow a symlink at the output boundary.
 if output.is_symlink():raise ValueError('Symlink output is not allowed')
 # Resolve the caller-selected parent (macOS /var and /tmp are OS aliases).
 output=output.parent.resolve()/output.name
 if output.exists() and (not output.is_dir() or any(output.iterdir())):raise ValueError('Output must be new or empty')
 payload={};chapters=[];inputs=[];count=0;goals=0;service_ids=set()
 def add(path,raw,role,media='application/json'):
  if path in payload:raise ValueError('Duplicate path')
  payload[path]=(raw,role,media)
 def source(path,base,label):
  path=safe_path(base,path.relative_to(base))
  raw=path.read_bytes();inputs.append({'repository':label,'path':path.relative_to(base).as_posix(),'byte_sha256':sha(raw),'byte_length':len(raw)})
 starts_path=safe_path(public,"current/tutor/chapter-starts.json")
 starts=read(starts_path)
 if set(starts)!={f'{n:02}' for n in range(1,21)} or any(
  not isinstance(intro,str) or not intro.strip() or '\n' in intro for intro in starts.values()
 ):raise ValueError('Each chapter needs a one-line start introduction')
 source(starts_path,public,'reader-materials')
 automatic_path=safe_path(public,'current/tutor/automatic-steps.json')
 automatic=read(automatic_path)
 if not isinstance(automatic,dict) or set(automatic)!=set(starts):
  raise ValueError('Every chapter needs automatic step settings')
 source(automatic_path,public,'reader-materials')
 for n in range(1,21):
  cid=f'{n:02}';folder=safe_path(public,(f'tutor/chapters/ch{cid}' if n <= 12 else f'current/tutor/chapters/ch{cid}'))
  if n <= 12:
   original=json.loads(legacy(f'tutor/chapters/ch{cid}/chapter.json'));guide=json.loads(legacy(f'tutor/chapters/ch{cid}/prompt-guide.json'))
   blocks=prompts(legacy(f'tutor/chapters/ch{cid}/prompts.md').decode('utf-8'));service_blocks=[];ms=None
  else:
   original=read(safe_path(folder,'chapter.json'));guide=read(safe_path(folder,'prompt-guide.json'))
   ms=safe_path(manuscript,original['manuscript']);blocks=prompts(strict(ms));public_blocks=prompts(strict(safe_path(folder,'prompts.md')))
   service_blocks=prompts(strict(ms),'chat') or prompts(strict(ms),'text')
   if sha(ms.read_bytes())!=original['manuscript_sha256'] or guide['manuscript_sha256']!=original['manuscript_sha256']:raise ValueError(f'{cid}: manuscript revision mismatch')
   if blocks!=public_blocks:raise ValueError(f'{cid}: prompt coverage mismatch')
   service_entries=[e for e in guide['entries'] if e.get('source')=='service-questions.md']
   if service_entries:
    if service_blocks!=prompts(strict(safe_path(folder,'service-questions.md')),'chat'):raise ValueError(f'{cid}: service question mismatch')
   elif service_blocks:raise ValueError(f'{cid}: unclassified service blocks')
  expected=sum(e.get('source')=='prompts.md' for e in guide['entries'])
  if len(blocks)!=expected or len(service_blocks)!=sum(e.get('source')=='service-questions.md' for e in guide['entries']):raise ValueError(f'{cid}: guide coverage mismatch')
  prefix=f'chapters/{cid}';contract=copy.deepcopy(original);contract['book_id']='develop';contract['chapter_id']=cid;contract.pop('edition_id',None);contract.pop('book_edition',None);contract['prompt_guide']=copy.deepcopy(guide)
  chapter_source=safe_path(manuscript,original['manuscript'])
  contract['automatic_steps']=automatic_steps(cid,strict(chapter_source),guide['entries'],automatic[cid])
  add(f'{prefix}/automatic-steps.json',canonical({'chapter_id':cid,'project':original['project'],'automatic_steps':contract['automatic_steps']})+b'\n','learning-guidance')
  for filename in ('chapter.json','prompt-guide.json','prompts.md','hints.md','verification.md','tutor.md'):
   if n <= 12:
    raw=legacy(f'tutor/chapters/ch{cid}/{filename}');inputs.append({'repository':'reader-materials-fixed-legacy','fixed_revision':legacy_revision,'path':f'tutor/chapters/ch{cid}/{filename}','byte_sha256':sha(raw),'byte_length':len(raw)})
   else:source(folder/filename,public,'reader-materials')
  contract['start_intro']=starts[cid]
  contract['learning_guidance']=[]
  for filename in ('tutor.md','hints.md','verification.md'):
   raw=legacy(f'tutor/chapters/ch{cid}/{filename}') if n <= 12 else strict(safe_path(folder,filename)).encode('utf-8');path=f'{prefix}/guidance/{filename}'
   add(path,raw,'learning-guidance','text/markdown; charset=utf-8')
   contract['learning_guidance'].append({'path':path,'byte_sha256':sha(raw),'byte_length':len(raw)})
  service_ids.update(original['required_services'])
  contract['service_cards']=[{'service_id':sid,'path':f'services/{sid}.json'} for sid in original['required_services']]
  contract['reference_registry']='source-registry.json'
  source(chapter_source,manuscript,'manuscript')
  if ms is None:contract['legacy_manuscript_provenance']={'sha256':original['manuscript_sha256'],'current_manuscript_revalidated':False,'execution_evidence_inherited':False}
  # Retain source contract in full. Host-facing contract references each hint step.
  add(f'{prefix}/source-contract.json',canonical(original)+b'\n','source-contract')
  for topic in contract['hint_topics']:
   tid=topic['id']
   if not re.fullmatch(r'[A-Za-z0-9_-]+',tid):raise ValueError('Unsafe hint ID')
   refs=[]
   for level,text in enumerate([*topic['levels'],topic['solution']],1):
    raw=text.encode('utf-8');path=f'{prefix}/hints/{tid}/{level}.txt'
    add(path,raw,'hint','text/plain; charset=utf-8');refs.append({'level':level,'path':path,'byte_sha256':sha(raw),'byte_length':len(raw)})
   topic.pop('levels');topic.pop('solution');topic['steps']=refs
  ids=set();objids={o['id'] for o in original['objectives']}
  if not objids or len(objids)!=len(original['objectives']):raise ValueError('Empty or duplicate objectives')
  visiting=set();visited=set()
  objectives={o['id']:o for o in original['objectives']}
  def visit(oid):
   if oid in visiting:raise ValueError('Cyclic objective dependency')
   if oid in visited:return
   if oid not in objectives:raise ValueError('Unknown dependency')
   visiting.add(oid)
   for dep in objectives[oid]['depends_on']:visit(dep)
   visiting.remove(oid);visited.add(oid)
  for oid in objids:visit(oid)
  for entry in contract['prompt_guide']['entries']:
   collection=service_blocks if entry.get('source')=='service-questions.md' else blocks
   body=collection[entry['block_index']-1]
   pid=entry['id'];raw=body.encode('utf-8')
   if not re.fullmatch(r'[A-Za-z0-9_-]+',pid) or pid in ids:raise ValueError('Unsafe/duplicate prompt ID')
   ids.add(pid)
   if sha(raw)!=entry['sha256']:raise ValueError(f'{pid}: prompt hash mismatch')
   if any(oid not in objids for oid in entry['objective_ids']):raise ValueError('Unknown prompt objective')
   path=f'{prefix}/prompts/{pid}.txt';add(path,raw,'prompt','text/plain; charset=utf-8')
   entry['path']=path;entry['byte_sha256']=sha(raw);entry['byte_length']=len(raw)
   count+=1
  add(f'{prefix}/contract.json',canonical(contract)+b'\n','chapter-contract')
  chapters.append(cid);goals+=len(original['objectives'])
 part_path=safe_path(public,f'current/part-sources.json')
 part_map=read(part_path)
 if [p['part'] for p in part_map['parts']]!=list(range(1,6)):raise ValueError('PART source mapping mismatch')
 if [chapter for part in part_map['parts'] for chapter in part['chapters']]!=list(range(1,21)):
  raise ValueError('PART chapters must cover the book in order')
 for part in part_map['parts']:
  pm=safe_path(manuscript,part['manuscript'])
  if sha(pm.read_bytes())!=part['manuscript_sha256']:raise ValueError('PART manuscript revision mismatch')
  source(pm,manuscript,'manuscript')
 source(part_path,public,'reader-materials')
 add('part-sources.json',strict(part_path).encode('utf-8'),'source-mapping')
 for name in ('TUTOR.md','automatic-run.md','automatic-environment.md','automatic-results.md','local-key-entry.md'):
  tutor_path=safe_path(public,'current/tutor/'+name)
  source(tutor_path,public,'reader-materials')
  add('guidance/'+name,strict(tutor_path).encode('utf-8'),'learning-guidance','text/markdown; charset=utf-8')
 environment_prompts=safe_path(public,'current/tutor/automatic-environment-prompts.json')
 boot=read(environment_prompts)
 if not isinstance(boot,dict) or set(boot)!={'prepare','book'} or any(
  not isinstance(body,str) or not body.strip() or len(body.encode('utf-8'))>8192 for body in boot.values()
 ):
  raise ValueError('Environment prompts must each fit one public response')
 source(environment_prompts,public,'reader-materials')
 for mode,body in sorted(boot.items()):
  add(f'preparation/automatic-environment/{mode}.txt',body.encode('utf-8'),'supplementary-prompt','text/plain; charset=utf-8')
 prep_registry=safe_path(manuscript,'design/prompt-identifiers.json')
 prep_records={item['id']:item for item in read(prep_registry)['entries'] if item.get('book')=='develop' and item['id'].startswith('P-PREP-')}
 for public_path, manuscript_path, identifiers in (
  ('chapters/getting-started/prompts.md','book/03-getting-started.md',('P-PREP-01','P-PREP-02','P-PREP-03','P-PREP-04','P-PREP-05','P-PREP-09')),
  ('chapters/ch01/local-check.md','book/04-chapter-01.md',('P-PREP-08',)),
 ):
  public_file=safe_path(public,public_path)
  manuscript_file=safe_path(manuscript,manuscript_path)
  canonical_blocks=prompts(strict(manuscript_file))
  public_blocks=prompts(strict(public_file))
  if len(public_blocks)!=len(identifiers):raise ValueError(f'{public_path}: preparation prompt coverage mismatch')
  for identifier,body in zip(identifiers,public_blocks):
   record=prep_records.get(identifier,{})
   raw=body.encode('utf-8')
   if body not in canonical_blocks or record.get('text')!=body or record.get('sha256')!=sha(raw):raise ValueError(f'{identifier}: preparation prompt mismatch')
   add(f'preparation/prompts/{identifier}.txt',raw,'supplementary-prompt','text/plain; charset=utf-8')
  source(public_file,public,'reader-materials')
  source(manuscript_file,manuscript,'manuscript')
 source(prep_registry,manuscript,'manuscript')
 preparation_path=safe_path(public,'current/tutor/automatic-preparation.json')
 preparation=read(preparation_path)
 seen=set()
 for item in preparation:
  chapter=item['chapter']
  contract=json.loads(payload[f'chapters/{chapter}/contract.json'][0])
  if set(item)!={'chapter','step','title','url','action','check'} or not all(isinstance(v,str) and v.strip() for v in item.values()):
   raise ValueError('Invalid automatic preparation item')
  if not any(row['id']==item['step'] and row['kind']=='reader' for row in contract['automatic_steps']):
   raise ValueError('Automatic preparation must reference a reader step')
  key=(chapter,item['step'],item['title'])
  if key in seen or not re.fullmatch(r'https://[A-Za-z0-9.-]+/[^?#]*',item['url']):
   raise ValueError('Invalid automatic preparation link or identity')
  seen.add(key)
 source(preparation_path,public,'reader-materials')
 add('guidance/automatic-preparation.json',canonical(preparation)+b'\n','learning-guidance')
 finale=safe_path(public,f'current/chapters/part-05-finale')
 fg=read(finale/'prompt-guide.json');fm=safe_path(manuscript,fg['manuscript'])
 if sha(fm.read_bytes())!=fg['manuscript_sha256']:raise ValueError('Finale manuscript revision mismatch')
 fb=prompts(strict(fm))
 if fb!=prompts(strict(finale/'prompts.md')) or len(fb)!=len(fg['entries']):raise ValueError('Finale prompt mismatch')
 for entry,body in zip(fg['entries'],fb):
  raw=body.encode('utf-8')
  if sha(raw)!=entry['sha256']:raise ValueError('Finale prompt digest mismatch')
  add(f"book-finale/prompts/{entry['id']}.txt",raw,'supplementary-prompt','text/plain; charset=utf-8')
 for filename in ('prompt-guide.json','guidance.md'):
  source(finale/filename,public,'reader-materials');add('book-finale/'+filename,strict(finale/filename).encode('utf-8'),'learning-guidance','application/json' if filename.endswith('.json') else 'text/markdown; charset=utf-8')
 source(fm,manuscript,'manuscript')
 for sid in sorted(service_ids):
  if not re.fullmatch(r'[A-Za-z0-9_-]+',sid):raise ValueError('Unsafe service ID')
  current_card=safe_path(public,f'current/tutor/services/{sid}.json')
  service_folder='current/tutor/services' if current_card.is_file() else 'tutor/services'
  for suffix in ('.json','.md'):
   path=safe_path(public,f'{service_folder}/{sid}{suffix}')
   if not path.exists():
    if suffix=='.json':raise ValueError('Required service card missing')
    continue
   raw=strict(path).encode('utf-8');source(path,public,'reader-materials')
   add(f'services/{sid}{suffix}',raw,'service-card','application/json' if suffix=='.json' else 'text/markdown; charset=utf-8')
 registry_path=safe_path(public,f'current/tutor/source-registry.json');source(registry_path,public,'reader-materials')
 add('source-registry.json',strict(registry_path).encode('utf-8'),'reference-registry')
 if include_support:
  support=safe_path(public,'support')
  required={'studyailab.py','host-instructions.md','local-key-entry.py','studyailab_core/__init__.py','studyailab_core/core.py','studyailab_core/automatic.py'}
  for name in sorted(required):
   path=safe_path(support,name);raw=strict(path).encode('utf-8');source(path,public,'reader-materials')
   add('support/'+name,raw,'support-code','text/x-python; charset=utf-8' if name.endswith('.py') else 'text/markdown; charset=utf-8')
 # Revision derives from bytes, independent of timestamps and output path.
 files=[{'path':p,'byte_length':len(v[0]),'byte_sha256':sha(v[0]),'role':v[1],'media_type':v[2]} for p,v in sorted(payload.items())]
 manifest={'schema_version':1,'book_id':'develop','supported_engine_schema':[1],'required_support_version':'1.0.0','chapter_ids':chapters,'capabilities':['materials','chapter-contract','hints','local-evidence-support','automatic-run'],'legacy_reader_materials_fixed_revision':legacy_revision,'execution_evidence_inherited':False,'source_git_revisions':{},'fingerprint_policy':{'id':'explicit-file-list-v1','method':'explicit-inspected-inputs','excluded_directories':['.studyailab','.git','node_modules','.venv','venv','__pycache__'],'forbidden_names':['.env','.env.local','.env.production','.env.production.local'],'require_nonempty':True},'provenance':sorted(inputs,key=lambda x:(x['repository'],x['path'])),'files':files,'counts':{'chapters':len(chapters),'prompts':count,'objectives':goals}}
 for label,root in [('reader-materials',public),('manuscript',manuscript)]:
  manifest['source_git_revisions'][label]=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
 manifest['source_worktree_dirty']={label:bool(subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip()) for label,root in [('reader-materials',public),('manuscript',manuscript)]}
 if include_support:manifest['capabilities'].append('local-key-entry')
 manifest['support_files_included']=include_support
 manifest['bundle_sha256']=sha(canonical(manifest))
 output.parent.mkdir(parents=True,exist_ok=True)
 staging=Path(tempfile.mkdtemp(prefix='.learning-bundle-',dir=output.parent))
 destination=staging/'books'/'develop'
 destination.mkdir(parents=True)
 for path,(raw,_,__) in payload.items():
  target=destination/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 (destination/'manifest.json').write_bytes(canonical(manifest)+b'\n')
 registry={'schema_version':1,'books':[{'book_id':'develop','title':'프로처럼 AI로 코딩 없이 개발하기','bundle_sha256':manifest['bundle_sha256'],'manifest':'develop/manifest.json','capabilities':manifest['capabilities']}]}
 (staging/'books'/'registry.json').write_bytes(canonical(registry)+b'\n')
 if output.exists():output.rmdir()
 os.replace(staging,output)
 return manifest
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--public-root',type=Path,required=True);parser.add_argument('--manuscript-root',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--include-support',action='store_true');parser.add_argument('--legacy-revision');args=parser.parse_args()
 manifest=build(args.public_root.resolve(),args.manuscript_root.resolve(),args.output.absolute(),args.include_support,args.legacy_revision)
 print(json.dumps({'status':'candidate-built-not-runtime-verified','bundle_sha256':manifest['bundle_sha256'],'counts':manifest['counts']},ensure_ascii=False))
