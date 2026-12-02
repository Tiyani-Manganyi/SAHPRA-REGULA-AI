import { useEffect,useState } from "react";
import { Archive, Database, FileText, RefreshCw, Rocket, Zap } from "lucide-react";
import { getR2Objects,ingestZip,ingestObject,ingestAll } from "../services/agent";
import type { R2Object } from "../types";
const SUPPORTED=[".pdf",".docx",".txt",".md",".csv",".json",".xml"];
export default function R2Storage(){
 const [items,setItems]=useState<R2Object[]>([]);const [busy,setBusy]=useState("");const [msg,setMsg]=useState("");const [error,setError]=useState("");const [syncing,setSyncing]=useState(false);
 const load=()=>getR2Objects().then(r=>setItems(r.data)).catch(()=>setError("Could not list R2 objects. Check the R2 credentials and bucket configuration."));
 useEffect(()=>{load();},[]);
 function ext(key:string){const i=key.lastIndexOf(".");return i===-1?"":key.slice(i).toLowerCase();}
 function isSupported(key:string){return SUPPORTED.includes(ext(key));}
 async function ingestOne(key:string){
   setBusy(key);setMsg("");setError("");
   try{
     if(key.toLowerCase().endsWith(".zip")){
       const r=await ingestZip(key);
       setMsg(`"${key}" ingested — ${r.processed} document(s) indexed, ${r.chunks} chunks added to the knowledge base.`);
     }else{
       const r=await ingestObject(key);
       setMsg(`"${r.fileName}" indexed — ${r.chunks} chunks added to the knowledge base.`);
     }
     load();
   }catch(e:any){setError(e?.response?.data?.detail??e?.response?.data?.message??"Ingestion failed.");}
   finally{setBusy("");}
 }
 async function syncAll(){
   setSyncing(true);setMsg("");setError("");
   try{
     const r=await ingestAll();
     setMsg(`Bucket sync complete — scanned ${r.totalObjects} object(s): ${r.processed} indexed, ${r.skipped} skipped, ${r.chunks} chunks added.${r.failed?.length?` ${r.failed.length} item(s) failed.`:""}`);
     load();
   }catch(e:any){setError(e?.response?.data?.detail??e?.response?.data?.message??"Bucket sync failed.");}
   finally{setSyncing(false);}
 }
 const fmt=(n:number)=>(n/1024/1024).toFixed(2)+" MB";
 return <div className="page"><div className="page-heading"><div><div className="eyebrow">INFRASTRUCTURE / CLOUD STORAGE</div><h1>Cloudflare R2 storage</h1><p>Browse your source bucket and train the agent on every regulatory document it contains.</p></div><div style={{display:"flex",gap:10}}><button className="outline-btn" onClick={load}><RefreshCw size={15}/> Refresh objects</button><button className="small-action" disabled={syncing} onClick={syncAll}>{syncing?"Syncing bucket…":<><Zap size={14}/> Train on entire bucket</>}</button></div></div>
 <div className="info-banner"><Database size={19}/><div><b>Private source repository</b><span>Storage credentials stay server-side in the FastAPI backend. They are never sent to the browser.</span></div></div>
 <div className="table-card"><table><thead><tr><th>OBJECT KEY</th><th>SIZE</th><th>LAST MODIFIED</th><th>ACTION</th></tr></thead><tbody>{items.map(o=><tr key={o.key}><td><div className="doc-cell"><div className="doc-icon">{o.key.toLowerCase().endsWith(".zip")?<Archive size={17}/>:<FileText size={17}/>}</div><div><b>{o.key}</b><small>{o.eTag??"Cloud object"}</small></div></div></td><td>{fmt(o.size)}</td><td>{o.lastModified?new Date(o.lastModified).toLocaleString():"—"}</td><td>{(o.key.toLowerCase().endsWith(".zip")||isSupported(o.key))?<button className="small-action" disabled={!!busy||syncing} onClick={()=>void ingestOne(o.key)}>{busy===o.key?"Ingesting…":<><Rocket size={14}/> {o.key.toLowerCase().endsWith(".zip")?"Ingest ZIP":"Ingest file"}</>}</button>:<span className="muted">Unsupported type</span>}</td></tr>)}{items.length===0&&<tr><td colSpan={4} className="empty-cell">No objects found or the bucket is not configured.</td></tr>}</tbody></table></div>
 {msg&&<div className="success-banner">{msg}</div>}{error&&<div className="inline-error">{error}</div>}
 <p className="small-muted">Ingestion validates entry paths and size limits. PDF, DOCX, TXT, MD, CSV, JSON and XML files are indexed individually; ZIP archives are extracted and every supported entry inside is indexed. "Train on entire bucket" walks the whole bucket and indexes everything supported in one pass.</p>
 </div>
}
