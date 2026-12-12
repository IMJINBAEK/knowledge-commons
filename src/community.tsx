import {useEffect,useRef,useState} from 'react'
import {Flag,Link2,ShieldCheck,X} from 'lucide-react'
import {api,go,labels,Notice,Status,useData} from './shared'
import type {Home,Row} from './shared'

export function Account({home}:{home:Home}){
 const dialog=useRef<HTMLDialogElement>(null)
 const [signup,mode]=useState(false),[busy,work]=useState(false),[err,error]=useState('')
 const account=home.account
 async function submit(form:HTMLFormElement){
  const data=new FormData(form)
  work(true);error('')
  try{
   if(account) await api('logout',{})
   else await api(signup?'register':'login',{username:data.get('username'),password:data.get('password'),import_guest:data.has('import')})
   if(account||(!data.has('import')&&location.hash.startsWith('#run/')))location.hash='new'
   location.reload()
  }catch(e){error((e as Error).message);work(false)}
 }
 return <>
 <button className="accountButton" onClick={()=>{error('');dialog.current?.showModal()}}>{account?.username||'로그인'}</button>
 <dialog ref={dialog} className="accountBox" aria-labelledby="loginTitle">
  <form onSubmit={e=>{e.preventDefault();submit(e.currentTarget)}}>
  <div className="between"><h3 id="loginTitle">{account?'내 계정':signup?'회원가입':'로그인'}</h3><button type="button" className="plain" aria-label="닫기" onClick={()=>dialog.current?.close()}><X/></button></div>
  {account?<><p>{account.username} · {account.moderator?'검토자':'회원'}</p><small>계정 ID</small><code>{account.id}</code>
    {account.moderator&&<a href="#moderation" onClick={()=>dialog.current?.close()}>신고 및 숨긴 기록 관리</a>}
    <button disabled={busy}>로그아웃</button></>:<>
   <small>열람과 개인 연구는 로그인 없이도 가능해요. 공개 기여와 신고에는 계정이 필요합니다.</small>
   <label>아이디<input required name="username" autoComplete="username" pattern="[A-Za-z0-9가-힣_\-]{3,32}" placeholder="한글·영문·숫자·_·- 조합 3~32자"/></label>
   <label>비밀번호<input required type="password" name="password" minLength={15} maxLength={128} autoComplete={signup?'new-password':'current-password'} placeholder="15~128자"/></label>
   {signup&&<small>이메일을 수집하지 않아 비밀번호를 분실하면 복구할 수 없어요. 비밀번호 관리자에 저장하세요.</small>}
   {!!home.runs.length&&<label className="agree"><input type="checkbox" name="import"/>이 브라우저의 비회원 연구와 작성 권한을 내 계정으로 옮깁니다. 기존 비회원 MCP 키는 폐기됩니다.</label>}
   <button className="primary" disabled={busy}>{signup?'가입하고 로그인':'로그인'}</button>
   <button className="plain" type="button" onClick={()=>{mode(!signup);error('')}}>{signup?'이미 계정이 있어요':'처음이라면 회원가입'}</button>
  </>}
  <Notice text={err}/>
  </form>
 </dialog></>
}

function LinkPicker({subject}:{subject:Row}){
 const [query,search]=useState(''),[matches,results]=useState<Row[]>([]),[target,choose]=useState<Row>()
 const [link,select]=useState('supports'),[reason,note]=useState(''),[msg,error]=useState(''),[busy,work]=useState(false)
 useEffect(()=>{
  let active=true
  results([])
  if(!query.trim()||target)return
  const timer=setTimeout(()=>api<Row[]>('search?q='+encodeURIComponent(query.trim()))
   .then(rows=>{if(active)results(rows.filter(x=>x.ref!==subject.ref).slice(0,7))})
   .catch(e=>{if(active)error(e.message)}),280)
  return()=>{active=false;clearTimeout(timer)}
 },[query,target,subject.ref])
 async function save(){
  if(!target)return
  work(true)
  try{const row=await api<{ref:string}>('links',{subject:subject.ref,target:target.ref,link,reason})
   go('object/'+row.ref)
  }catch(e){error((e as Error).message);work(false)}
 }
 return <div className="panel pad formStack">
  <strong>이 기록에서 다른 기록으로 연결</strong>
  <small>방향은 현재 기록 → 선택한 기록이에요. 연결 이유가 두 기록과 함께 공개됩니다.</small>
  <select aria-label="연결 의미" value={link} onChange={e=>select(e.target.value)}>{['supports','contradicts','qualifies','derived_from','addresses','alternative','duplicate_candidate'].map(k=><option key={k} value={k}>{labels[k]}</option>)}</select>
  {target?<div className="between"><b>{target.title}</b><button onClick={()=>choose(undefined)}>다시 선택</button></div>:<>
   <input type="search" aria-label="연결할 기록" maxLength={180} placeholder="연결할 기록의 제목이나 ID 검색" value={query} onChange={e=>search(e.target.value)}/>
   {matches.map(row=><button key={row.ref} className="line" onClick={()=>choose(row)}><span className="tag">{labels[row.kind]}</span><strong>{row.title}</strong><Status value={row.review}/></button>)}
  </>}
  <textarea value={reason} placeholder="두 자료가 어떤 점에서 연결되는지 5자 이상 설명하세요." maxLength={500} onChange={e=>note(e.target.value)}/>
  <button disabled={busy||!target||reason.trim().length<5} className="primary" onClick={save}>미검토 연결로 공개</button><Notice text={msg}/>
 </div>
}

function Decision({row,report=false,queue=false}:{row:Row;report?:boolean;queue?:boolean}){
 const [reason,set]=useState(''),[msg,error]=useState(''),[busy,work]=useState(false),[sent,done]=useState(false)
 async function send(action:string){
  work(true)
  try{
   await api('objects/'+row.ref+(report?'/report':'/review'),report?{reason}:{reason,action})
   if(report)done(true)
   else if(action==='hidden'&&!queue)go('library')
   else location.reload()
  }catch(e){error((e as Error).message)}finally{work(false)}
 }
 if(sent)return <p role="status">신고가 접수됐어요. 검토자가 사유를 확인합니다.</p>
 const options=report?[['report','신고 접수']]:row.review==='hidden'?[['pending','미검토 상태로 복구']]:
    [...(queue?[['dismiss','신고 기각']]:row.review==='reviewed'?[['pending','검토 철회']]:[['reviewed','기본 자료로 검토 승인']]),['hidden','숨기기']]
 return <div className="formStack">
   <small>{report?'신고 사유는 검토자에게만 보입니다.':'자료의 출처와 적용 범위를 확인하세요. 승인 사유는 공개됩니다. 본인 자료는 승인할 수 없어요.'}</small>
   <textarea placeholder="사유를 5자 이상 적어 주세요." value={reason} maxLength={500} onChange={e=>set(e.target.value)}/>
   <div className="tools">{options.map(([key,label])=><button key={key} disabled={busy||reason.trim().length<5} onClick={()=>send(key)}>{label}</button>)}</div>
   <Notice text={msg}/>
 </div>
}

export function Community({row,home}:{row:Row;home:Home}){
 const [panel,set]=useState('')
 if(!home.account)return <p>로그인하면 다른 기록과 연결하거나 신고할 수 있어요.</p>
 const toggle=(k:string)=>set(panel===k?'':k)
 return <>
  <div className="tools">
   <button onClick={()=>toggle('link')}><Link2/>다른 기록과 연결</button>
   <button className="plain" onClick={()=>toggle('report')}><Flag/>신고</button>
   {home.account.moderator&&<button onClick={()=>toggle('review')}><ShieldCheck/>검토 관리</button>}
  </div>
  {panel==='link'&&<LinkPicker subject={row}/>}
  {panel==='report'&&<Decision row={row} report/>}
  {panel==='review'&&<Decision row={row}/>}
 </>
}

export function Moderation(){
 const {data,err}=useData<(Row&{reports?:string[]})[]>('moderation')
 return <><h1>신고 및 숨긴 기록</h1><Notice text={err}/>
 {data?.length===0&&<p>처리할 신고나 숨긴 기록이 없습니다.</p>}
 {data?.map(row=><section key={row.ref} className="panel pad step">
  <Status value={row.review}/> {row.review==='hidden'?<b>{row.title}</b>:<a href={'#object/'+row.ref}>{row.title}</a>}
  <p>{row.body}</p>{row.reports?.map((s,i)=><p key={i}>신고 사유 · {s}</p>)}
  <Decision row={row} queue/>
 </section>)}</>
}
