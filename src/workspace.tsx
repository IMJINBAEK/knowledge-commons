import {useState} from 'react'
import {ArrowRight,ClipboardCheck,ExternalLink,FileJson,RefreshCw} from 'lucide-react'
import {api,useData,labels,actions,modeName,RecordLine,Notice,CopyButton} from './shared'
import type {Home,Study,Draft} from './shared'
import {parseResult} from './importResult'

export function Workspace({home,id,refresh}:{home:Home;id:string;refresh:()=>void}){
 const {data,err}=useData<Study>('research/'+id)
 return data?<StudyView home={home} initial={data} refresh={refresh}/>:<Notice text={err}/>
}
function StudyView({home,initial,refresh}:{home:Home;initial:Study;refresh:()=>void}){
 const [s,set]=useState(initial),[draft,preview]=useState<Draft|undefined>(s.draft)
 const [input,write]=useState(s.draft?JSON.stringify(s.draft,null,2):''),[msg,error]=useState(''),[busy,work]=useState(false)
 const [consent,agree]=useState(false),[manual,toggle]=useState(false)
 const r=s.request
 const safeTarget=s.settings.root&&r.mode!=='independent'?s.settings.root:undefined
 const [kind,choose]=useState(safeTarget?'assessment':'question'),[title,name]=useState(''),[body,text]=useState('')
 function edit(v:string){write(v);preview(undefined);agree(false);error('')}
 async function act(action:()=>Promise<void>){
  work(true);error('')
  try{await action()}catch(e){error((e as Error).message)}finally{work(false)}
 }
 function check(){
  act(async()=>{
   let data
   if(manual){
    const item={key:'+a',kind,title,body,target:safeTarget}
    data={run:s.run,schema_version:1,method:'직접 작성',additions:[item]}
   }else{
    data=parseResult(input)
   }
   if(!data?.run)throw Error('연구 ID(run)가 빠졌어요. 개별 항목이 아닌 JSON 전체를 복사해 주세요.')
   if(data?.run!==s.run)throw Error('이 연구의 결과가 아닙니다. 프롬프트의 연구 ID를 확인하세요.')
   const staged=await api<Draft>('draft',data)
   write(JSON.stringify(staged,null,2));preview(staged);agree(false);toggle(false)
  })
 }
 function commit(){
  if(!draft)return
  act(async()=>{
   if(draft.more){
    set(await api<Study>('research/'+s.run+'/expand',draft.more));edit('');window.scrollTo(0,0)
   }else{
    await api('publish',draft);refresh()
   }
  })
 }
 function remove(key:string){
  if(!draft)return
  edit(JSON.stringify({...draft,additions:draft.additions.filter(x=>x.key!==key)},null,2))
 }
 return <>
 <div className="bar"><span className="tag">{modeName(r.mode)}</span><span>{actions[r.action]}</span><small>{s.published?'공동 지식에 반영됨':'비공개 연구'}</small></div>
 <h1 className="question">{r.question||r.objects[0]?.title||'연구 기록'}</h1>
 {s.settings.root&&<a href={'#object/'+s.settings.root}>원래 자료와 내 연구 비교 <ExternalLink size={14}/></a>}
 {s.impacts.map(x=><div className="notice" key={x.cause}>{x.state==='stale'?'연구에 쓰인 자료가 수정되었어요.':'새 근거가 있어요. 결과를 재검토하세요.'} <a href={'#object/'+x.cause}>변경 확인</a></div>)}
 {s.published?<><h2>기여한 지식</h2><div className="panel rows">{s.outputs.map(i=><RecordLine key={i.ref} row={i}/>)}</div><p>새 기록은 미검토 상태로 공개돼요. 각 기록을 열어 다른 자료를 연결하거나 반론을 이어갈 수 있어요.</p></>:<>
 <section className="panel pad step">
 <div className="between"><h3><span className="number">1</span>{r.part===1?'내 AI에 질문하기':'같은 대화에 추가 자료 보내기'}</h3><CopyButton value={s.prompt} label="프롬프트 복사"/></div>
 <p>{r.mode==='independent'?'기존 결론을 제외했어요. 새 대화에 붙여넣어 조사하세요.':'내용을 확인한 후 ChatGPT, Claude, Gemini 등 사용 중인 AI에 붙여넣으세요.'}</p>
 <div className="meta">이번에 전달할 기록 {r.objects.length}개 · 누적 예산 {s.used.toLocaleString()} / {s.settings.budget.toLocaleString()} <small>UTF-8 바이트 기준</small></div>
 {r.omitted.length>0&&<p className="reason">{r.omitted.join(' · ')}</p>}
 <details><summary>전달할 자료와 프롬프트 확인</summary>
 {r.objects.map(i=><RecordLine key={i.ref} row={i}/>)}<pre>{s.prompt}</pre>
 {s.previous.map((p,n)=><details key={n}><summary>이전 요청 {n+1}</summary><pre>{p}</pre></details>)}</details>
 </section>
 <section className="panel pad step">
 <div className="between"><h3><span className="number">2</span>연구 결과 가져오기</h3><button className="plain" onClick={()=>{toggle(!manual);preview(undefined);error('')}}>{manual?'JSON 가져오기':'직접 작성'}</button></div>
 {manual?<div className="manual"><select value={kind} onChange={e=>choose(e.target.value)}>{(safeTarget?['assessment','objection','need','proposal']:['question','claim','summary']).map(k=><option value={k} key={k}>{labels[k]}</option>)}</select>
 <input placeholder={kind==='proposal'?'변경 후 제목':'제목'} value={title} onChange={e=>name(e.target.value)}/><textarea value={body} placeholder={kind==='proposal'?'변경 후 본문':'근거와 한계, 확인할 내용을 적어 주세요.'} onChange={e=>text(e.target.value)}/></div>:
 <textarea className="json" aria-label="JSON 결과" placeholder="AI가 반환한 JSON을 붙여넣으세요." value={input} onChange={e=>edit(e.target.value)}/>}
 <div className="between"><button className="plain" onClick={refresh}><RefreshCw/>MCP 초안 불러오기</button><button onClick={check} disabled={busy||(!manual&&!input.trim())}><FileJson/>형식 검사와 미리보기</button></div>
 </section>
 {draft&&<section className="panel pad step">
 <h3><span className="number">3</span>{draft.more?'추가 자료 요청 확인':'공유할 내용 확인'}</h3>
 <p>{draft.method} {draft.ai&&' · '+draft.ai+' (직접 입력)'}</p>
 {draft.more?<><p>출발점 {draft.more.ref} · {draft.more.direction} · 깊이 {draft.more.depth} · {draft.more.links.map(l=>labels[l]).join(', ')||'모든 관계'}</p>
 <button className="primary" disabled={busy} onClick={commit}>다음 프롬프트 만들기 <ArrowRight/></button></>:<>
 {draft.additions.map(x=><div className="preview" key={x.key}><div className="between"><strong>{labels[x.kind]} · {x.title}</strong><button className="plain" onClick={()=>remove(x.key)}>제외</button></div><p className="copy">{x.body}</p><small>{[x.key,x.url,x.locator,x.source,x.subject,labels[x.link],x.target].filter(Boolean).join(' · ')}</small></div>)}
 <p>형식과 참조만 검사했어요. 사실과 인용을 직접 확인하세요. 제외하거나 수정하면 다시 검사해야 합니다.</p>
 {!home.account&&<p className="reason">로그인 후 공개할 수 있어요. 로그인할 때 비회원 연구 옮기기를 선택하면 이 초안을 이어갈 수 있습니다.</p>}
 <label className="agree"><input type="checkbox" checked={consent} onChange={e=>agree(e.target.checked)}/>위 내용, 연구 방법, AI 정보, 전달·인용한 기록 ID를 공동 DB에 공유합니다.</label>
 <button disabled={!home.account||!consent||busy} className="primary" onClick={commit}><ClipboardCheck/>미검토 기록으로 공개</button></>}
 </section>}
 <Notice text={msg}/>
 </>}
 </>
}
