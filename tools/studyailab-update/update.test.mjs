import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as fs from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {generateKeyPairSync,sign,createHash} from 'node:crypto';
import {run} from './update.mjs';

const hash=b=>createHash('sha256').update(b).digest('hex');
function fixture(t) {
  const home=fs.mkdtempSync(join(tmpdir(),'책 update '));
  t.after(()=>fs.rmSync(home,{recursive:true,force:true}));
  const {publicKey,privateKey}=generateKeyPairSync('ed25519');
  const settings=join(home,'.claude','settings.json');
  fs.mkdirSync(join(home,'.claude'));
  const old={permissions:{allow:[]},hooks:{SessionStart:[{hooks:[]}]}};
  fs.writeFileSync(settings,JSON.stringify(old));
  const x={home,settings,old,now:new Date(),serial:1,body:'one',calls:[],publicKey};
  x.get=async name=>{
    x.calls.push(name);
    if(x.offline) throw Error('offline');
    if(name.endsWith('.zip')) return Buffer.from(x.badZip?'bad':x.body);
    const issued=x.issued ?? x.now.getTime();
    const r={notes:'변경',sha256:hash(x.body),size:x.body.length};
    const payload=JSON.stringify({schema:2,serial:x.serial,issued,books:{develop:r,invest:r}});
    const signature=sign(null,Buffer.from(payload),privateKey).toString('base64');
    return JSON.stringify({payload:x.tamper?payload+' ':payload,signature});
  };
  x.call=(...args)=>run(args,x);
  return x;
}
test('등록 반복과 해제 시 기존 설정 및 훅 보존',async t=>{
  const x=fixture(t);
  await x.call('install','develop'); await x.call('install','develop');
  assert.equal(JSON.parse(fs.readFileSync(x.settings)).hooks.SessionStart.length,2);
  await x.call('disable');
  assert.deepEqual(JSON.parse(fs.readFileSync(x.settings)),x.old);
});
test('잘못된 설정은 덮어쓰지 않는다',async t=>{
  const x=fixture(t); fs.writeFileSync(x.settings,'{');
  await assert.rejects(x.call('install','develop'));
  assert.equal(fs.readFileSync(x.settings,'utf8'),'{');
});
test('하루 한 번 확인, 승인 전 ZIP 요청 없음, 같은 판본은 조용히 유지',async t=>{
  const x=fixture(t); await x.call('install','develop');
  assert.match(await x.call('daily'),/개발책/);
  assert.equal(await x.call('daily'),'');
  assert.equal(x.calls.length,1);
  await assert.rejects(x.call('apply',hash('other')),/승인/);
  assert.ok(x.calls.every(n=>n.endsWith('.json')));
  await x.call('apply',hash(x.body));
  x.now.setDate(x.now.getDate()+1); x.serial++;
  assert.equal(await x.call('daily'),'');
  assert.equal(x.calls.filter(n=>n.endsWith('.zip')).length,1);
});
test('서명·발행 시각·일련번호와 승인 대상 검증',async t=>{
  const x=fixture(t); await x.call('install','invest');
  x.serial=3; await x.call('check');
  x.tamper=true; await assert.rejects(x.call('check'),/서명/);
  x.tamper=false;x.issued=x.now.getTime()+600000;await assert.rejects(x.call('check'),/기간/);
  x.issued=undefined;x.serial--;await assert.rejects(x.call('check'),/이전/);
  x.serial++;x.body='two';await assert.rejects(x.call('check'),/충돌/);
  x.serial++;await assert.rejects(x.call('apply',hash('one')),/승인/);
});
test('손상·오프라인은 현재판 유지, 두 번째 정상판 후 오프라인 복구',async t=>{
  const x=fixture(t);await x.call('install','invest');
  const first=await x.call('apply',hash('one'));
  assert.equal(x.calls.at(-1),'invest-prompts.zip');
  x.body='two';x.serial++;x.badZip=true;
  await assert.rejects(x.call('apply',hash('two')),/검증/);
  assert.equal(await x.call('status'),first);
  x.badZip=false;const second=await x.call('apply',hash('two'));
  x.offline=true;await assert.rejects(x.call('check'),/offline/);
  assert.equal(await x.call('status'),second);
  assert.equal(await x.call('rollback'),first);
  fs.writeFileSync(second,'broken');
  await assert.rejects(x.call('rollback'),/복구/);
});
test('설치된 스킬과 공개 원본이 일치하고 기존 파일 충돌을 보존한다',async t=>{
  const x=fixture(t);await x.call('install','develop');
  const skill=join(x.home,'.claude/skills/studyailab-update/SKILL.md');
  assert.deepEqual(fs.readFileSync(skill),fs.readFileSync(new URL('./SKILL.md',import.meta.url)));
  fs.writeFileSync(skill,'other');
  await assert.rejects(x.call('install','invest'),/기존 스킬/);
  assert.equal(fs.readFileSync(skill,'utf8'),'other');
});
test('별칭 경로로 설치한 뒤에도 하위 명령을 실행한다',async t=>{
  const x=fixture(t);
  const alias=x.home+'-alias';
  fs.symlinkSync(x.home,alias,'junction');
  t.after(()=>fs.rmSync(alias,{force:true}));
  await x.call('install','develop');
  const {execFileSync}=await import('node:child_process');
  const out=execFileSync(process.execPath,[join(alias,'.claude/skills/studyailab-update/update.mjs'),'status'],
    {encoding:'utf8',env:{...process.env,HOME:alias,USERPROFILE:alias}});
  assert.match(out,/아직 받은 자료/);
});

test('10년 전 서명한 동일 자료를 두 책 모두 다시 받을 수 있다',async t=>{
  const x=fixture(t);
  x.issued=x.now.getTime();
  for(const book of ['develop','invest']){
    await x.call('install',book);
    await x.call('check');
    x.now.setFullYear(x.now.getFullYear()+10);
    const file=await x.call('apply',hash(x.body));
    assert.equal(fs.readFileSync(file,'utf8'),x.body);
    assert(x.calls.includes('catalog-v2.json'));
  }
});
