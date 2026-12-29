// Node 22+. Only the signed catalogue is fetched automatically.
import {createHash, randomUUID, verify} from 'node:crypto';
import * as fs from 'node:fs';
import {homedir} from 'node:os';
import {join, dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const key = `-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAW/oymiQG3bZuwOJQyqJU1gS/t9y0FpGUFPpPOXRosMQ=
-----END PUBLIC KEY-----`;
const base = 'https://www.studyailab.com/downloads/studyailab/';
const books = {develop:'개발책', invest:'투자책'};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const requireValid = (condition, error='자료 검증 실패') => { if (!condition) throw new Error(error); };
const mkdir = dir => fs.mkdirSync(dir,{recursive:true,mode:0o700});
const read = (p, fallback) => fs.existsSync(p) ? JSON.parse(fs.readFileSync(p,'utf8')) : fallback;
function atomic(p, data) {
  mkdir(dirname(p));
  const tmp=p+'.'+randomUUID();
  try {
    fs.writeFileSync(tmp, data, {flag:'wx',mode:0o600});
    fs.renameSync(tmp,p);
  } finally { fs.rmSync(tmp,{force:true}); }
}
async function download(name, limit) {
  const response=await fetch(base+name,{redirect:'error',signal:AbortSignal.timeout(limit<=65536?4500:45000)});
  requireValid(response.ok && response.body,'연결 실패');
  const chunks=[];
  let size=0;
  for await (const chunk of response.body) {
    size+=chunk.length;
    requireValid(size<=limit,'파일 크기 초과');
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}

export function validate(bytes, publicKey, now, previous) {
  const {payload, signature}=JSON.parse(bytes);
  requireValid(verify(null,Buffer.from(payload),publicKey,Buffer.from(signature,'base64')),'목록 서명 오류');
  const list=JSON.parse(payload);
  requireValid(Number.isSafeInteger(list.serial) && list.serial>0 && list.issued<=now+300000 &&
    list.schema===2 && !Object.hasOwn(list,'expires') && Number.isSafeInteger(list.issued) && list.issued>0,'목록 기간 오류');
  const id=sha(payload);
  if (previous) requireValid(list.serial>previous.serial ||
    (list.serial===previous.serial && id===previous.id),'이전 목록 또는 판본 충돌');
  for (const book of Object.keys(books)) {
    const r=list.books[book];
    requireValid(/^[a-f0-9]{64}$/.test(r.sha256) && Number.isSafeInteger(r.size) &&
      r.size>0 && r.size<=32000000 && typeof r.notes==='string' && r.notes.length<=500);
  }
  return {serial:list.serial,id,books:list.books};
}

const hookCommand = `node -e "import(require('node:url').pathToFileURL(require('node:path').join(require('node:os').homedir(),'.claude','skills','studyailab-update','update.mjs')).href).then(m=>m.daily()).catch(()=>{})"`;
const group = {hooks:[{type:'command',command:hookCommand,timeout:10}]};
const skill=`---
name: studyailab-update
description: Study AI Lab 자료의 새 판본을 확인하고 독자가 선택한 자료를 받거나 복구한다.
disable-model-invocation: true
---

사용자 홈의 .claude/skills/studyailab-update/update.mjs를 절대 경로로 찾아 Node.js로 실행한다.
기본 동작은 check다. check가 보여 준 책 이름, 변경 내역, 파일 크기와 저장 위치를 알리고 승인을 기다린다.
승인받은 경우에만 apply <64자리 SHA-256>을 실행한다. 판본이 달라졌으면 다시 확인한다.
status로 현재 ZIP 경로를 안내한다. 복구 요청에는 rollback, 알림 해제에는 disable을 승인 후 사용한다.
압축 해제, 설치 파일 실행, 프로젝트 덮어쓰기, 진도 변경은 하지 않는다. 서버에 있는 MCP 자료는 별도다.
`;

function setup(home,book,remove) {
  const config=join(home,'.claude'), folder=join(config,'skills','studyailab-update');
  const settings=join(config,'settings.json'), backup=join(home,'.studyailab','updates');
  requireValid(!process.env.CLAUDE_CONFIG_DIR || resolve(process.env.CLAUDE_CONFIG_DIR)===resolve(config),
    '사용자 지정 설정 경로에서는 수동 확인을 이용하세요.');
  if(fs.existsSync(settings)) requireValid(fs.lstatSync(settings).isFile(),'일반 설정 파일만 지원합니다.');
  const original=fs.existsSync(settings)?fs.readFileSync(settings,'utf8'):null;
  const opts=original===null?{}:JSON.parse(original);
  requireValid(opts && typeof opts==='object' && !Array.isArray(opts),'설정 형식 확인 필요');
  opts.hooks ??= {};
  requireValid(typeof opts.hooks==='object' && !Array.isArray(opts.hooks));
  const entries=opts.hooks.SessionStart ?? [];
  requireValid(Array.isArray(entries));
  const other=entries.filter(e=>JSON.stringify(e)!==JSON.stringify(group));
  if (remove && entries.length===other.length) return '이미 해제됨';
  if (!remove) {
    requireValid(Object.hasOwn(books,book),'develop 또는 invest를 선택하세요.');
    requireValid(!opts.disableAllHooks,'기존 설정에서 훅이 비활성화되어 있습니다.');
    const dir=join(backup,book);
    mkdir(dir);
    const files=[['SKILL.md',skill],['update.mjs',fs.readFileSync(fileURLToPath(import.meta.url),'utf8')]];
    for (const [name,content] of files) {
      const p=join(folder,name);
      if (!fs.existsSync(p)) continue;
      requireValid(fs.lstatSync(p).isFile(),'스킬 파일 경로를 확인하세요.');
      const installed=fs.readFileSync(p);
      // Only replace the unmodified, previously published v1 during an explicit install.
      const prior=name==='update.mjs' && sha(installed)==='d99cad6f128ea25d23d203fda3234307fdc80fd37b2546360a0016dcc8baeef5';
      requireValid(prior||installed.toString('utf8')===content,'기존 스킬이 다릅니다. 별도 확인이 필요합니다.');
    }
    for (const [name,content] of files) atomic(join(folder,name),content);
    atomic(join(backup,'book.json'),JSON.stringify(book));
    other.push(group);
  }
  opts.hooks.SessionStart=other;
  requireValid(original===(fs.existsSync(settings)?fs.readFileSync(settings,'utf8'):null),'설정이 변경되었습니다. 다시 확인하세요.');
  atomic(settings,JSON.stringify(opts,null,2)+'\n');
  return remove?'알림 해제. 기존 자료와 수동 확인 기능은 유지됩니다.':books[book]+' 알림 등록. Code를 다시 열고 /studyailab-update 로 확인하세요.';
}

export async function run([cmd,arg], {home=homedir(), get=download, publicKey=key, now=new Date()}={}) {
  if (cmd==='install'||cmd==='disable') return setup(home,arg,cmd==='disable');
  const root=join(home,'.studyailab','updates');
  const book=read(join(root,'book.json'));
  requireValid(Object.hasOwn(books,book),'알림을 먼저 설치하세요.');
  const dir=join(root,book), stateFile=join(dir,'current.json'), last=join(dir,'catalog.json');
  const pathFor=id=>{
    requireValid(/^[a-f0-9]{64}$/.test(id));
    return join(dir,id+'.zip');
  };
  const state=read(stateFile,{});
  if (cmd==='status') return state.current?pathFor(state.current):'아직 받은 자료가 없습니다.';
  if (cmd==='rollback') {
    requireValid(state.previous && sha(fs.readFileSync(pathFor(state.previous)))===state.previous,'복구 가능한 이전 자료가 없습니다.');
    atomic(stateFile,JSON.stringify({current:state.previous,previous:state.current}));
    return pathFor(state.previous);
  }
  requireValid(['daily','check','apply'].includes(cmd),'install develop|invest, check, apply SHA256, status, rollback, disable');
  if (cmd==='daily') {
    const day=[now.getFullYear(),now.getMonth()+1,now.getDate()].join('-');
    for(const f of fs.readdirSync(dir)) {
      if(/^checked-\d{4}-\d{1,2}-\d{1,2}$/.test(f) && f!=='checked-'+day) fs.rmSync(join(dir,f),{force:true});
    }
    try { fs.writeFileSync(join(dir,'checked-'+day),'',{flag:'wx'}); }
    catch(e) { if(e.code==='EEXIST') return ''; throw e; }
  }
  const bytes=await get('catalog-v2.json',65536);
  const list=validate(bytes,publicKey,now.getTime(),read(last));
  atomic(last,JSON.stringify({serial:list.serial,id:list.id}));
  const r=list.books[book], out=pathFor(r.sha256);
  if (cmd==='apply') requireValid(arg===r.sha256,'승인한 판본과 다릅니다. 다시 확인하세요.');
  if (state.current===r.sha256 && fs.existsSync(out) && sha(fs.readFileSync(out))===r.sha256)
    return cmd==='daily'?'':'최신 자료 '+out;
  if (cmd!=='apply') return books[book]+' · '+r.notes+' ('+r.size+' bytes)'+
    (cmd==='daily'?' · /studyailab-update 로 확인하세요.':'\n'+out+'\nSHA-256 '+r.sha256);
  const data=await get(book==='develop'?'studyailab-develop-support.zip':'invest-prompts.zip',r.size);
  requireValid(data.length===r.size && sha(data)===r.sha256,'압축 파일 검증 실패');
  atomic(out,data);
  atomic(stateFile,JSON.stringify({current:r.sha256,previous:state.current===r.sha256?state.previous:state.current}));
  return out;
}

export async function daily() {
  try {
    const systemMessage=await run(['daily']);
    if(systemMessage) console.log(JSON.stringify({systemMessage}));
  } catch { /* Offline or unverifiable: leave the session and prior version alone. */ }
}
if (process.argv[1] && fs.existsSync(process.argv[1]) && fs.realpathSync(process.argv[1])===fileURLToPath(import.meta.url)) {
  try { console.log(await run(process.argv.slice(2))); }
  catch(e) { console.error(e.message); process.exitCode=1; }
}
