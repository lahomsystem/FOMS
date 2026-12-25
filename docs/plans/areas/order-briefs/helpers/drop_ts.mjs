// 내보내는 밑줄 이름에서 밑줄을 뗀다. node drop_ts.mjs [--write]
import ts from 'typescript';
import fs from 'node:fs'; import path from 'node:path';
const root='/home/user/FOMS', write=process.argv.includes('--write');
const cfg=ts.parseJsonConfigFileContent(ts.readConfigFile(root+'/tsconfig.json',ts.sys.readFile).config,ts.sys,root);
const files=new Set(cfg.fileNames);
const walk=d=>fs.readdirSync(d,{withFileTypes:true}).forEach(e=>{const p=path.join(d,e.name); e.isDirectory()?walk(p):/\.ts$/.test(p)&&files.add(p)});
walk(root+'/frontend'); walk(root+'/tests/frontend');
const text=new Map(),ver=new Map(); const read=f=>{ if(!text.has(f)&&fs.existsSync(f)) {text.set(f,fs.readFileSync(f,'utf8'));ver.set(f,0)} return text.get(f)};
const ls=ts.createLanguageService({getScriptFileNames:()=>[...files],getScriptVersion:f=>String(ver.get(f)??0),getScriptSnapshot:f=>{const t=read(f);return t===undefined?undefined:ts.ScriptSnapshot.fromString(t)},getCurrentDirectory:()=>root,getCompilationSettings:()=>cfg.options,getDefaultLibFileName:o=>ts.getDefaultLibFilePath(o),fileExists:ts.sys.fileExists,readFile:ts.sys.readFile,readDirectory:ts.sys.readDirectory,directoryExists:ts.sys.directoryExists,getDirectories:ts.sys.getDirectories});
const jobs=[]; for(const f of files){ if(!/frontend\/order_/.test(f)||/tests\/|order_stage/.test(f))continue; for(const m of read(f).matchAll(/^export (?:async )?(?:function|const|let) (_+\w+)/gm)) jobs.push([f,m[1]]);}
const taken=n=>[...files].filter(f=>/frontend\/order_/.test(f)&&new RegExp('\\b(function|const|let|var|class)\\s+'+n+'\\b|[(,]\\s*'+n+'\\s*[,):]').test(read(f)));
const done={};
for(const [f,old] of jobs){ const neu=old.replace(/^_+/,'');
  const pos=read(f).search(new RegExp('^export (?:async )?(?:function|const|let) '+old.replace('$','\\$')+'\\b','m')); const at=read(f).indexOf(old,pos);
  const clash=taken(neu); const locs=ls.findRenameLocations(f,at,false,false,{providePrefixAndSuffixTextForRename:true})||[];
  if(clash.length){ const used=new Set(locs.map(l=>l.fileName)); const c=clash.filter(x=>used.has(x)); if(c.length){console.log('겹침',old,neu,c.map(x=>path.relative(root,x)).join(' ')); continue;} }
  const by={}; locs.forEach(l=>(by[l.fileName]??=[]).push(l));
  for(const [g,ll] of Object.entries(by)){ let t=read(g); ll.sort((a,b)=>b.textSpan.start-a.textSpan.start).forEach(l=>{ let pre=l.prefixText||'',suf=l.suffixText||''; const line=t.slice(t.lastIndexOf('\n',l.textSpan.start)+1,l.textSpan.start); if(pre.includes(' as ')||suf.includes(' as ')){pre='';suf=''} if(pre||suf) console.log('짧은 칸',path.relative(root,g),old,line.trim()); t=t.slice(0,l.textSpan.start)+pre+neu+suf+t.slice(l.textSpan.start+l.textSpan.length)}); text.set(g,t); ver.set(g,(ver.get(g)??0)+1); }
  done[old]=neu; console.log('뗌',old,neu,locs.length);
}
if(write){ for(const [f,t] of text) if(ver.get(f)>0) fs.writeFileSync(f,t); }
fs.writeFileSync(process.env.OUT,JSON.stringify(done,null,1));
