"use strict";
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const app=fs.readFileSync('app.js','utf8');
const code=app.slice(0,app.lastIndexOf('$$("[data-route]").forEach('));
class Element{
 constructor(){this.children=[];this.textContent='';this.style={};}
 append(...children){this.children.push(...children)}
 replaceChildren(...children){this.children=children}
 setAttribute(){}
}
function environment(fetch){
 const elements=new Map();
 const context=vm.createContext({fetch,console,URL,Map,location:{hash:'#home'},window:{},
   document:{createElement:()=>new Element(),querySelector:key=>{
    if(!elements.has(key))elements.set(key,new Element());return elements.get(key)
   }}});
 vm.runInContext(code+'\nthis.state=S;this.events=[];renderIssue=()=>events.push("edition");route=()=>events.push("route");home=()=>{};renderBacklog=()=>{};renderPerspectives=()=>{};showLibrary=()=>{};',context);
 return {context,elements};
}
(async()=>{
 const index='data/reader/indexes/'+'a'.repeat(64)+'.json';
 const manifest={schema_version:1,edition_id:'2026-11-07',issue:{edition_date:'2026-11-07',sources:[{id:'frozen'}]},index_url:index,collection:{date:'2026-11-11'}};
 let rejectIndex;const requests=[];
 const {context,elements}=environment(async(path,options)=>{
  requests.push({path,options});
  if(path==='data/reader-manifest.json')return {ok:true,json:async()=>manifest};
  if(path===index)return new Promise((_resolve,reject)=>{rejectIndex=reject});
  throw Error('Unexpected request '+path);
 });
 const started=vm.runInContext('init()',context);
 for(let n=0;n<10&&!rejectIndex;n++)await new Promise(resolve=>setImmediate(resolve));
 assert(context.events.includes('edition'),'Edition must render before archive completes');
 rejectIndex(Error('Archive offline'));await started;
 assert.equal(context.state.issue.edition_date,'2026-11-07');
 assert(elements.get('#issue-meta').textContent.includes('still available'));
 assert.equal(requests.length,2);
 assert.equal(requests[0].options.cache,'no-cache');
 assert.equal(requests[1].options.cache,'force-cache');
 assert(!app.includes('Date.now()'),'Do not defeat versioned caching');
 assert(!app.includes('data/runs.json'),'Operational logs are not reader data');
 assert.equal(vm.runInContext('matchesSearch({search_text:"a study of critical thinking and learning"},"critical thinking")',context),true);
 assert.equal(vm.runInContext('matchesSearch({search_text:"critical learning study thinking"},"critical thinking")',context),false);
 // The source cards must continue to use edition snapshots after a new index.
 vm.runInContext('renderEditionCards()',context);
 const cards=elements.get('#feature-grid').children;
 assert.equal(cards.length,1);
 // A source's direct identity takes priority over aliases, including when
 // a paper and its linked news report are loaded from different payloads.
 const researchId='10.1234/paper',storyId='https://example.org/news';
 const oldPaper='https://example.org/old-paper',oldStory='https://example.org/old-story';
 const parent={doi:researchId,title:'Research paper',reading:{level:'abstract'},legacy_urls:[storyId,oldPaper]};
 const story={url:storyId,title:'News report',companion_to:researchId,reading:{level:'curated'},legacy_urls:[oldStory]};
 for(const immutable of [true,false]){
  const sourceRows=[parent,story],assets=new Map(),calls=[];
  const cards=sourceRows.map((row,n)=>{
   const path='data/reader/articles/'+String(n+1).repeat(64)+'.json';
   assets.set(path,row);return {...row,article_payload:path};
  });
  const requestsForRoute=new Map(immutable?[[index,cards],...assets]:[['data/public-library.json',sourceRows]]);
  const env=environment(async path=>{
   assert(requestsForRoute.has(path),'Unexpected article request: '+path);
   calls.push(path);return {ok:true,json:async()=>requestsForRoute.get(path)};
  });
  if(immutable)env.context.state.manifest=manifest;
  vm.runInContext('extendTopicChoices=()=>{};showPaper=row=>{this.shown=row};',env.context);
  for(const [key,wanted] of [[storyId,story],[oldPaper,parent],[oldStory,story],[researchId,parent]]){
   env.context.key=key;
   await vm.runInContext('openPaper(key)',env.context);
   assert.equal(env.context.shown.title,wanted.title,key);
  }
  assert.equal(env.context.state.records.length,1);
  assert.equal(env.context.state.companions.length,1);
  assert.deepEqual(calls,immutable?[index,cards[1].article_payload,cards[0].article_payload]:['data/public-library.json']);
 }
 // An open tab may hold an old index after a new Pages deployment removes its
 // hashed article. The reader must recover from the current safe public file.
 const staleAsset='data/reader/articles/'+'f'.repeat(64)+'.json',rolloverCalls=[];
 const rollover=environment(async path=>{
  rolloverCalls.push(path);
  if(path===index)return {ok:true,json:async()=>[{...parent,article_payload:staleAsset}]};
  if(path===staleAsset)return {ok:false,status:404,json:async()=>({})};
  if(path==='data/public-library.json')return {ok:true,json:async()=>[parent]};
  throw Error('Unexpected rollover request: '+path);
 });
 rollover.context.state.manifest=manifest;
 vm.runInContext('extendTopicChoices=()=>{};showPaper=row=>{this.shown=row};',rollover.context);
 rollover.context.key=oldPaper;
 await vm.runInContext('openPaper(key)',rollover.context);
 assert.equal(rollover.context.shown.title,parent.title);
 assert.deepEqual(rolloverCalls,[index,staleAsset,'data/public-library.json']);
 console.log('Reader loading: edition survives failed archive; immutable assets, rollover recovery and edition sources verified.');
})().catch(error=>{console.error(error);process.exitCode=1});
