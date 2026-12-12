import React from 'react'
import {ArrowUpRight,BookOpen,Check,Copy,Network,ScanSearch,Split,Scale,ChevronRight} from 'lucide-react'

export const modes=[
 {id:'reuse',name:'기존 지식 활용',hint:'관련 근거를 이어서 조사',icon:Network},
 {id:'independent',name:'독립 연구',hint:'기존 결론 없이 새로 조사',icon:ScanSearch},
 {id:'challenge',name:'반증 탐색',hint:'반례와 빠진 근거 찾기',icon:Scale},
 {id:'alternative',name:'대안 비교',hint:'다른 분류와 기준 적용',icon:Split}]
export const actions:Record<string,string>={investigate:'추가 조사',verify:'증거 검증',logic:'논리 검증',rebut:'반박',organize:'지식 정리'}
export const labels:Record<string,string>={question:'질문',claim:'주장',source:'원자료',evidence:'증거',relation:'관계',assessment:'검증 기록',need:'필요한 증거',objection:'반론',proposal:'수정 제안',summary:'요약',classification:'분류',framework:'판단 체계',argument:'논증',prediction:'예측',outcome:'실제 결과',
 supports:'지지',contradicts:'반증',qualifies:'조건 한정',depends_on:'의존',derived_from:'파생',addresses:'응답',assesses:'검토',objects_to:'반박',needs:'추가 근거 필요',alternative:'대안',proposes:'변경 제안',duplicate_candidate:'동일성 검토',supersedes:'이전 버전'}
export type Row={ref:string;kind:string;title:string;run?:string;degree?:number;mode?:string;body?:string;url?:string;locator?:string;link?:string;review?:'pending'|'reviewed'|'hidden'}
export type Run={id:string;title?:string;mode:string;question:string;action:string;published?:string;pending:boolean;created:string;impacted:number}
export type Home={runs:Run[],stats:{total:number,sources:number,questions:number},kinds:string[],links:string[],account:{username:string;id:string;moderator:boolean}|null}
export type Link={a:string;b:string;via:string;kind:string;review:Row['review'];reusable:boolean}
export type Detail={item:Row;neighbors:Row[];versions:{ref:string}[];edges:Link[];can_accept:boolean;has_more:boolean;comparisons:Row[];origin:{review_reason?:{reason:string};ai?:string;mode:string;method:string;lineage:{runs:string[];sources:Row[][];limited:boolean};inputs:{ref:string;cited:boolean}[];impacts:{cause:string;state:string}[]}}
export type Draft={run:string;method:string;ai?:string;more?:{ref:string;depth:number;direction:string;links:string[]};additions:Record<string,string>[]}
export type Study={run:string;request:{mode:string;action:string;question:string;objects:Row[];omitted:string[];part:number};used:number;previous:string[];prompt:string;published:boolean;outputs:Row[];draft?:Draft;settings:{budget:number;root?:string};impacts:{cause:string;state:string}[]}
export const modeName=(id:string)=>modes.find(x=>x.id===id)?.name
export const go=(path:string)=>location.hash=path
export async function api<T>(path:string,data?:unknown):Promise<T>{
 const r=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Commons':'1'},body:JSON.stringify(data)})
 const json=await r.json().catch(()=>null)
 if(!r.ok||json===null)throw Error(json?.detail||'서버 응답을 확인할 수 없습니다.')
 return json
}
export function useData<T>(path:string){
 const [data,set]=React.useState<T>(),[err,error]=React.useState('')
 React.useEffect(()=>{let cancel=false;error('');set(undefined);api<T>(path).then(x=>{if(!cancel)set(x)}).catch(e=>{if(!cancel)error(e.message)});return()=>{cancel=true}},[path])
 return {data,err}
}
export function Notice({text}:{text?:string}){return text?<div role="alert" className="notice">{text}</div>:null}
export function CopyButton({value,label='복사'}:{value:string;label?:string}){
 const [msg,set]=React.useState('')
 return <button className="primary" onClick={async()=>{try{await navigator.clipboard.writeText(value);set('복사 완료')}catch{set('본문을 직접 복사해 주세요')}setTimeout(()=>set(''),2200)}}>{msg?<Check/>:<Copy/>}{msg||label}</button>
}
export function Status({value}:{value:Row['review']}){
 return value?<span className={'tag '+(value==='reviewed'?'':'warm')}>{value==='reviewed'?'검토됨':value==='hidden'?'숨김':'미검토'}</span>:null
}
export function RecordLine({row}:{row:Row}){
 return <a className="line" href={'#object/'+row.ref}><span className="tag">{labels[row.kind]}</span><strong>{row.title}</strong><Status value={row.review}/>{row.degree!==undefined&&<small>연결 {row.degree}</small>}<ChevronRight/></a>
}
export function Runs({items}:{items:Run[]}){
 return <div className="panel rows">{items.map(r=><a href={'#run/'+r.id} className="line" key={r.id}><BookOpen/><div className="grow"><strong>{r.question||r.title}</strong><small>{modeName(r.mode)} · {actions[r.action]} · {new Date(r.created).toLocaleDateString('ko')}</small></div><span className={'tag '+(r.impacted?'warm':'')}>{r.impacted?'재검토':r.published?'기여 완료':r.pending?'검토 대기':'작성 중'}</span><ArrowUpRight/></a>)}</div>
}
