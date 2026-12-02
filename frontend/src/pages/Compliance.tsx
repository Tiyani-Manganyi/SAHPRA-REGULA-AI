import { useEffect,useMemo,useState } from "react";
import { CheckCircle2, Circle, Filter, ShieldAlert } from "lucide-react";
import { getFindings } from "../services/agent";
import type { FindingItem } from "../types";

const STATUS_LABEL:Record<string,string>={outstanding:"Outstanding",acceptable:"Acceptable",reviewed:"Reviewed"};

export default function Compliance(){
 const [findings,setFindings]=useState<FindingItem[]>([]);
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState<string|null>(null);
 const [done,setDone]=useState<string[]>([]);const [filter,setFilter]=useState("All");

 useEffect(()=>{
  let cancelled=false;
  (async()=>{
   try{
    const res=await getFindings();
    if(!cancelled) setFindings(res.data);
   }catch(e){
    if(!cancelled) setError("Could not load findings from the agent. The backend may still be indexing.");
   }finally{
    if(!cancelled) setLoading(false);
   }
  })();
  return ()=>{cancelled=true;};
 },[]);

 const filtered=useMemo(()=>findings.filter(f=>filter==="All"||(filter==="Open"?!done.includes(f.findingRef):done.includes(f.findingRef))),[findings,done,filter]);

 return <div className="page"><div className="page-heading"><div><div className="eyebrow">QUALITY / ASSESSMENT TRACKER</div><h1>SCoRE compliance review</h1><p>Applicant action tracker automatically derived from indexed SCoRE/CTD assessment reports.</p></div><div className="review-counter"><b>{done.length}/{findings.length}</b><span>Marked complete</span></div></div>
 <div className="warning-panel"><div className="warning-title"><ShieldAlert size={18}/> Assessment scope</div><p>This checklist reflects findings extracted from the documents indexed in the knowledge base. A checked item here is a local tracking status only; it does not mean SAHPRA accepted the response or closed the deficiency.</p></div>
 <div className="section-heading"><div><h2>Applicant action items</h2><p>{loading?"Loading…":`${findings.length-done.length} items not marked complete`}</p></div><div className="filter-control"><Filter size={14}/><select value={filter} onChange={e=>setFilter(e.target.value)}><option>All</option><option>Open</option><option>Complete</option></select></div></div>
 {error && <p className="small-muted">{error}</p>}
 {!loading && !error && findings.length===0 && <p className="small-muted">No structured findings have been extracted yet. Upload or ingest a SCoRE-style CTD assessment report to populate this tracker.</p>}
 <div className="compliance-list">{filtered.map(f=><div className={`compliance-row ${done.includes(f.findingRef)?"completed":""}`} key={f.findingRef}><button className="check-toggle" title="Toggle local tracking status" onClick={()=>setDone(v=>v.includes(f.findingRef)?v.filter(x=>x!==f.findingRef):[...v,f.findingRef])}>{done.includes(f.findingRef)?<CheckCircle2/>:<Circle/>}</button><div className="compliance-main"><div className="compliance-meta"><b>{f.findingRef}</b><span>{f.substance}</span><span>{f.section}</span></div><p>{f.title}: {f.summary}</p><small>Source: {f.fileName} · Status: {STATUS_LABEL[f.status]??f.status}</small></div><span className={`priority ${f.priority.toLowerCase()}`}>{f.priority}</span></div>)}</div>
 <p className="small-muted">The status toggles are held in this browser session only. Persisted multi-user action tracking is not yet implemented.</p>
 </div>
}
