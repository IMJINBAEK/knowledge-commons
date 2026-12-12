import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {Plus,History,Library,Plug,ArrowRight,ArrowUpRight,SlidersHorizontal,Search,ChevronRight,Database,FileText,Landmark,BriefcaseBusiness,TrainFront,PanelLeft} from 'lucide-react'
import {labels,actions,modes,api,go,useData,RecordLine,Runs,Notice,CopyButton,modeName} from './shared'
import type {Home,Row,Study,Detail} from './shared'
import {Workspace} from './workspace'
import {Account,Community,Moderation} from './community'
import {Status} from './shared'
import './style.css'

const examples=[
 ['기술과 일자리','기술 발전은 어떤 조건에서 일자리를 늘릴까?',BriefcaseBusiness],
 ['도시와 교통','대중교통 요금을 낮추면 차량 이용이 줄어들까?',TrainFront],
 ['경제와 제도','최저임금 인상의 효과가 지역마다 다른 이유는?',Landmark]
] as const
const pages=[['new','새 연구',Plus],['library','공동 지식',Library],['history','내 연구 기록',History],['connect','AI 연결',Plug]] as const
function Mark(){
 return <svg viewBox="0 0 40 40" width="39" height="39" fill="none" aria-hidden><g transform="rotate(-38 20 20)" stroke="currentColor" strokeWidth="4.4"><rect x="3" y="9" width="23" height="16" rx="8"/><rect x="14" y="15" width="23" height="16" rx="8"/></g></svg>
}
function NetworkArt(){
 const points=[[8,87],[55,68],[87,103],[116,34],[152,76],[196,17],[216,91],[266,43],[304,95],[177,120],[296,10],[341,48],[64,10],[244,129],[320,134]]
 return <svg className="art" viewBox="0 0 350 145" aria-hidden>
 <defs><pattern id="dot" width="14" height="14" patternUnits="userSpaceOnUse"><circle cx="7" cy="7" r="0.9" fill="#ceded9"/></pattern></defs>
 <rect width="350" height="145" fill="url(#dot)"/>
 <g stroke="#acd1c4" fill="none"><path d="M8 87 55 68 87 103 152 76 196 17 216 91 266 43 304 95 341 48 296 10 266 43 196 17 116 34 55 68 64 10 116 34 152 76 216 91 244 129 304 95 320 134M87 103 116 34M152 76 177 120 216 91 304 95M266 43 341 48"/></g>
 {points.map(([x,y],i)=><g key={x}><circle cx={x} cy={y} r={[4,7,2].includes(i)?12:5} stroke="#b8dace" fill="#edf7f3"/><circle cx={x} cy={y} r={[4,7,2].includes(i)?6:2.6} fill={i===2?'#edb45a':i%3?'#18856f':'#96c9ba'}/></g>)}</svg>
}
function Start({home,refId,action}:{home:Home,refId?:string,action?:string}){
 const [q,setQ]=useState(''),[mode,select]=useState('reuse'),[err,error]=useState(''),[busy,working]=useState(false)
 const [advanced,show]=useState(false),[task,setTask]=useState(action||'investigate')
 const [opts,set]=useState({include_pending:false,direction:'both',depth:1,max_objects:16,per_link:4,budget:12000,links:[] as string[]})
 const [focus,focusOn]=useState<Row>()
 useEffect(()=>{if(refId)api<Detail>('objects/'+refId).then(d=>focusOn(d.item)).catch(e=>error(e.message))},[refId])
 const blind=mode==='independent'
 async function create(){
  working(true);error('')
  try{const r=await api<Study>('research',{question:q,root:refId,mode,action:task,...opts,include_pending:!blind&&!!refId&&opts.include_pending});go('run/'+r.run)}
  catch(e){error((e as Error).message)}finally{working(false)}
 }
 return <>
 <div className="hero"><div><h1>무엇을 연구할까요?</h1><p>질문이나 게시글을 입력하고, 내 AI로 조사를 시작하세요.</p></div><NetworkArt/></div>
 <div className="panel composer">
 {focus&&<div className="focus"><span>{blind?'비교 대상 · AI에 전달하지 않음':labels[focus.kind]}</span><strong>{blind?focus.ref:focus.title}</strong><a href="#new">해제</a></div>}
 {focus&&!blind&&<div className="scopeNote">{focus.review==='pending'&&<span>선택한 미검토 기록은 검토 대상으로만 전달합니다. </span>}기본 탐색에는 검토한 자료와 연결만 포함돼요.<label className="agree"><input type="checkbox" checked={opts.include_pending} onChange={e=>set({...opts,include_pending:e.target.checked})}/>미검토 연결까지 조사하기</label></div>}
 <textarea aria-label="연구 질문" value={q} onChange={e=>setQ(e.target.value)} maxLength={1200} placeholder={blind?'기존 결론을 빼고 중립적인 질문을 적어 주세요.':refId?'추가로 조사할 내용을 적어 주세요. 선택한 자료만으로도 시작할 수 있어요.':'궁금한 질문이나 검토할 주장을 여기에 붙여넣으세요.'}/>
 <div className="toolbar"><div className="tools"><select aria-label="연구 행동" value={task} onChange={e=>setTask(e.target.value)}>{Object.entries(actions).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
 <button className={'plain '+(advanced?'active':'')} onClick={()=>show(!advanced)} aria-expanded={advanced}><SlidersHorizontal/>탐색 설정</button></div>
 <button disabled={busy||(!q.trim()&&(!refId||blind))} className="primary" onClick={create}>프롬프트 만들기 <ArrowRight/></button></div>
 {advanced&&<section className="options">
 {!refId||blind?<small>{blind?'독립 연구에는 질문만 전달됩니다. 새 AI 대화에서 실행하세요.':'공동 지식에서 자료를 선택하면 방향과 탐색 깊이를 조정할 수 있어요.'}</small>:<>
 <label>연결 방향<select value={opts.direction} onChange={e=>set({...opts,direction:e.target.value})}><option value="both">양방향</option><option value="out">나가는 연결</option><option value="in">들어오는 연결</option></select></label>
 {([['depth','깊이',4],['max_objects','최대 객체',60],['per_link','유형당 연결',12]] as const).map(([k,v,m])=><label key={k}>{v}<input type="number" min={1} max={m} value={opts[k]} onChange={e=>set({...opts,[k]:Number(e.target.value)})}/></label>)}
 <div className="chips">{home.links.map(k=><button key={k} className={opts.links.includes(k)?'active':''} onClick={()=>set({...opts,links:opts.links.includes(k)?opts.links.filter(v=>v!==k):[...opts.links,k]})}>{labels[k]}</button>)}<small>선택하지 않으면 모든 관계를 탐색합니다.</small></div></>}
 <label>누적 예산 · 보수적 토큰 상한<input type="number" min="3000" max="48000" step="1000" value={opts.budget} onChange={e=>set({...opts,budget:Number(e.target.value)})}/></label></section>}
 </div>
 <Notice text={err}/>
 <h2>연구 방식</h2>
 <div className="modes">{modes.map(m=><button key={m.id} aria-pressed={m.id===mode} onClick={()=>select(m.id)} className={'mode '+(m.id===mode?'selected':'')}><m.icon/><i/><b>{m.name}</b><small>{m.hint}</small></button>)}</div>
 {!refId&&<><h2>예시 질문</h2><div className="panel rows">{examples.map(([topic,text,Icon])=><button key={topic} className="line" onClick={()=>{setQ(text);document.querySelector('textarea')?.focus()}}><Icon/><small>{topic}</small><strong>{text}</strong><ArrowUpRight/></button>)}</div></>}
 {!!home.runs.length&&<><h2>최근 연구 <a href="#history">전체 보기 <ArrowRight/></a></h2><Runs items={home.runs.slice(0,3)}/></>}
 </>
}
function Browse({home}:{home:Home}){
 const [review,filterReview]=useState('')
 const [q,change]=useState(''),[order,sort]=useState('relevance'),[kind,filter]=useState(''),[offset,page]=useState(0)
 const [query,submit]=useState('')
 useEffect(()=>{const timer=setTimeout(()=>{submit(q);page(0)},240);return()=>clearTimeout(timer)},[q])
 const {data,err}=useData<Row[]>('search?'+new URLSearchParams({q:query,order,kind,review,offset:String(offset)}))
 return <><h1>공동 지식</h1><p>전체 {home.stats.total}개 · 미검토 기록도 검색하고 연결할 수 있어요. 검토 여부는 사실 판정과 별개예요.</p>
 <div className="bar"><div className="search"><Search/><input placeholder="키워드 또는 ID@버전 검색" value={q} onChange={e=>change(e.target.value)}/></div>
 <select aria-label="유형" value={kind} onChange={e=>{filter(e.target.value);page(0)}}><option value="">전체 유형</option>{home.kinds.map(k=><option key={k} value={k}>{labels[k]}</option>)}</select>
 <select aria-label="검토 여부" value={review} onChange={e=>{filterReview(e.target.value);page(0)}}><option value="">모든 상태</option><option value="pending">미검토</option><option value="reviewed">검토됨</option></select>
 <select aria-label="정렬" value={order} onChange={e=>{sort(e.target.value);page(0)}}><option value="relevance">관련도순</option><option value="sparse">연결 적은 순</option><option value="recent">최근순</option></select></div>
 <Notice text={err}/>{data&&<div className="panel rows">{data.map(r=><RecordLine key={r.ref} row={r}/>)}{!data.length&&<div className="empty">{home.stats.total?'일치하는 기록이 없습니다.':'아직 공유한 기록이 없습니다.'} <a href="#new">새 연구 시작</a></div>}</div>}
 <div className="bar">{offset>0&&<button onClick={()=>page(offset-40)}>이전</button>}{data?.length===40&&<button onClick={()=>page(offset+40)}>다음</button>}</div></>
}
function ObjectPage({id,home}:{id:string;home:Home}){
 const {data:d,err}=useData<Detail>('objects/'+id)
 const [msg,error]=useState('')
 if(!d)return <Notice text={err}/>
 const x=d.item
 const map=new Map([x,...d.neighbors].map(i=>[i.ref,i]))
 const link=(r:string)=><a href={'#object/'+r}>{map.get(r)?.title||r}</a>
 return <>
 <div className="bar"><span className="tag">{labels[x.kind]}</span><Status value={x.review}/><code>{x.ref}</code><select aria-label="버전" value={id} onChange={e=>go('object/'+e.target.value)}>{d.versions.map(v=><option key={v.ref} value={v.ref}>버전 {v.ref.split('@')[1]}</option>)}</select></div>
 <h1>{x.title}</h1><p className="copy">{x.body}</p>{x.url&&<a href={x.url} rel="noreferrer" target="_blank">{x.url} ↗</a>}{x.locator&&<p>위치 · {x.locator}</p>}
 <div className="bar">{Object.entries(actions).map(([k,v],i)=><button key={k} className={!i?'primary':''} onClick={()=>go('new/'+id+'/'+k)}>{v}</button>)}</div>
 <Community row={x} home={home}/>
 {d.origin.review_reason&&<p>검토 사유 · {d.origin.review_reason.reason}</p>}
 {home.account&&d.can_accept&&<button onClick={async()=>{if(confirm('현재 객체의 제목과 본문에 이 제안을 반영할까요?'))try{go('object/'+(await api<{ref:string}>('objects/'+id+'/accept',{})).ref)}catch(e){error((e as Error).message)}}}>제안을 새 버전으로 채택</button>}<Notice text={msg}/>
 {d.origin.impacts.map(a=><div key={a.cause} className="notice">{a.state==='stale'?'입력 버전 변경':'재검토 제안'} · {link(a.cause)}</div>)}
 <h2>연결된 지식</h2><div className="panel rows">
 {d.edges.map((e,i)=><div key={i} className="line edge">{link(e.a)}<a className="tag" href={'#object/'+e.via}>{labels[e.kind]} →</a>{link(e.b)}<small>{e.reusable?'기본 탐색 포함':'직접 선택 시 포함'}</small></div>)}
 {!d.edges.length&&<p className="empty">아직 연결된 기록이 없습니다.</p>}</div>
 {d.has_more&&<small>연결 80개만 표시합니다. 새 연구에서 방향과 유형을 지정하세요.</small>}
 <h2>출처와 연구 방법</h2><div className="panel pad"><b>{modeName(d.origin.mode)} · {d.origin.ai?d.origin.ai+' (직접 입력)':'AI 정보 없음'}</b>
 <p>{d.origin.method}</p><small>연구 ID {x.run} · 공개는 사실 검증 완료를 뜻하지 않습니다.</small>
 <div className="chips">{d.origin.inputs.map(i=><span key={i.ref}>{i.cited?'인용':'전달'} {link(i.ref)}</span>)}</div>
 <details><summary>이 연구와 인용한 연구의 원자료</summary>
 <p>같은 URL은 묶어서 표시합니다. URL이 달라도 원천이 같을 수 있어요. 개별 주장의 직접 근거는 위 연결에서 확인하세요.</p>
 {d.origin.lineage.runs.length>0&&<p>선행 연구 ID · {d.origin.lineage.runs.join(' · ')}</p>}
 {d.origin.lineage.sources.map(group=><div key={group[0].ref} className="line edge">{group.length>1&&<span className="tag warm">같은 URL</span>}{group.map(source=><a key={source.ref} href={'#object/'+source.ref}>{source.title}</a>)}</div>)}
 {!d.origin.lineage.sources.length&&<small>직접 등록된 원자료가 없습니다.</small>}
 {d.origin.lineage.limited&&<small>연구와 자료를 각각 최대 100개까지 표시합니다.</small>}</details></div>
 {!!d.comparisons.length&&<><h2>이 자료에서 시작한 내 연구 비교</h2><div className="compare">{modes.filter(m=>d.comparisons.some(c=>c.mode===m.id)).map(m=><div className="panel pad" key={m.id}><b>{m.name}</b>{d.comparisons.filter(c=>c.mode===m.id).map(r=><RecordLine key={r.ref} row={r}/>)}</div>)}</div></>}
 </>
}
function Connect(){
 const [key,set]=useState(''),[msg,note]=useState('')
 return <><h1>AI 연결</h1><p>기본 방식은 계정 연결이나 API 키가 필요 없어요.</p>
 <section className="panel pad"><h3>프롬프트 복사와 JSON 가져오기</h3><p>새 연구에서 만든 프롬프트를 ChatGPT, Claude, Gemini 등에 붙여넣으세요. 받은 JSON을 이음에 가져와 확인한 뒤 원하는 내용만 기여할 수 있습니다.</p><a href="#new">새 연구 시작 →</a></section>
 <h2>로컬 MCP 연결</h2><p>키 발급에는 로그인이 필요합니다. 로컬로 설치한 서버에서 사용하세요.</p><section className="panel pad"><p>stdio를 지원하는 클라이언트에 이 프로젝트의 mcp_bridge.py를 등록하세요. 키는 공개 자료 검색, 내 연구 생성, 비공개 초안 작성에 쓰입니다. 공개와 수정 채택은 브라우저에서만 할 수 있어요.</p>
 <div className="bar"><button onClick={async()=>{if(confirm('새 키를 만들면 기존 연결이 해제됩니다. 계속할까요?'))try{set((await api<{token:string}>('mcp-key',{})).token);note('')}catch(e){note((e as Error).message)}}}>연결 키 발급</button><button onClick={async()=>{try{await api('revoke',{});set('');note('연결을 해제했습니다.')}catch(e){note((e as Error).message)}}}>연결 해제</button></div>
 {key&&<><p>COMMONS_MCP_KEY 환경 변수에 저장하세요. 화면을 떠나면 다시 볼 수 없습니다.</p><CopyButton label="연결 키 복사" value={key}/></>}<Notice text={msg}/></section></>
}
function App(){
 const [path,route]=useState(location.hash.slice(1)||'new'),[rev,reload]=useState(0),[open,toggle]=useState(false)
 useEffect(()=>{const change=()=>{route(location.hash.slice(1)||'new');toggle(false);window.scrollTo(0,0)};window.addEventListener('hashchange',change);return()=>window.removeEventListener('hashchange',change)},[])
 const [page,id,action]=path.split('/')
 const {data:home,err}=useData<Home>('home?v='+rev+'&page='+encodeURIComponent(path))
 const section=page==='object'?'library':page==='run'?'history':page
 return <div className="shell">
 <aside className={open?'open':''}><a className="brand" href="#new"><Mark/>이음</a>
 <div className="navtitle">워크스페이스</div><nav>{pages.map(([key,name,Icon])=><a key={key} className={key===section?'current':''} href={'#'+key} onClick={()=>toggle(false)}><Icon/>{name}</a>)}</nav>
 <div className="sidebarBottom"><div><Database/>공동 지식 저장소</div><small>{home?'기록 '+home.stats.total+'개 · 원자료 '+home.stats.sources+'개':'연결 확인 중'}</small><small><a href="https://github.com/IMJINBAEK/knowledge-commons" target="_blank" rel="noreferrer">소스 코드 · AGPL-3.0</a></small></div></aside>
 {open&&<button aria-label="닫기" className="shade" onClick={()=>toggle(false)}/>}
 <div className="main"><header><button aria-label="메뉴" className="plain menu" onClick={()=>toggle(!open)}><PanelLeft/></button><span>공동 연구소</span><ChevronRight/>{pages.find(p=>p[0]===section)?.[1]}<div className="status"><i/>개인 AI 모드</div>{home&&<Account home={home}/>}</header>
 <main key={path}><Notice text={err}/>{home&&(page==='library'?<Browse home={home}/>:page==='history'?<><h1>내 연구 기록</h1><p>{home.account?'내 계정에 저장한':'이 브라우저에서 시작한'} 연구와 기여 내역입니다.</p>{home.runs.length?<Runs items={home.runs}/>:<div className="panel empty"><FileText/>아직 연구 기록이 없습니다. <a href="#new">새 연구 시작</a></div>}</>:page==='object'?<ObjectPage id={id} home={home}/>:page==='moderation'&&home.account?.moderator?<Moderation/>:page==='run'?<Workspace home={home} id={id} refresh={()=>reload(x=>x+1)}/>:page==='connect'?<Connect/>:<Start home={home} refId={id} action={action}/>)}</main>
 </div></div>
}
createRoot(document.getElementById('root')!).render(<App/>)
