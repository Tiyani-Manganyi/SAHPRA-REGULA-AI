import { useEffect,useRef,useState } from "react";
import { FileText, RefreshCw, UploadCloud } from "lucide-react";
import { getDocuments,uploadDocument } from "../services/agent";
import type { DocumentItem } from "../types";
export default function Documents(){
 const [docs,setDocs]=useState<DocumentItem[]>([]);const [busy,setBusy]=useState(false);const [msg,setMsg]=useState("");const [error,setError]=useState("");const input=useRef<HTMLInputElement>(null);
 const load=()=>getDocuments().then(setDocs).catch(()=>setError("Unable to load documents. Check the FastAPI service connection."));
 useEffect(()=>{load();},[]);
 async function onFile(file?:File){if(!file)return;setBusy(true);setMsg("");setError("");try{const r=await uploadDocument(file);setMsg(`${r.fileName} processed: ${r.chunks} chunks. Status: ${r.status}.`);await load();}catch(e:any){setError(e?.response?.data?.detail??e?.response?.data?.message??"Upload or indexing failed.");}finally{setBusy(false);if(input.current)input.current.value="";}}
 return <div className="page"><div className="page-heading"><div><div className="eyebrow">KNOWLEDGE / DOCUMENTS</div><h1>Document library</h1><p>Upload and index regulatory reports, dossiers and guidance documents.</p></div><button className="primary-btn" onClick={()=>input.current?.click()}><UploadCloud size={17}/> Upload document</button><input ref={input} hidden type="file" accept=".pdf,.docx,.txt,.md,.csv,.json,.xml" onChange={e=>void onFile(e.target.files?.[0])}/></div>
  <div className="upload-panel" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();void onFile(e.dataTransfer.files?.[0]);}}><div className="upload-icon"><UploadCloud size={25}/></div><h3>{busy?"Processing document…":"Add a regulatory source"}</h3><p>Drag a file here or choose from your computer. Supported formats: PDF, DOCX, TXT, MD, CSV, JSON and XML. Maximum 100 MB.</p><button className="outline-btn" disabled={busy} onClick={()=>input.current?.click()}>{busy?"Please wait":"Choose file"}</button></div>
  {msg&&<div className="success-banner">{msg}</div>}{error&&<div className="inline-error">{error}</div>}
  <div className="section-heading"><div><h2>Indexed documents</h2><p>{docs.length} document records in the repository</p></div><button className="icon-btn" onClick={load}><RefreshCw size={16}/></button></div>
  <div className="table-card"><table><thead><tr><th>DOCUMENT</th><th>TYPE</th><th>CHUNKS</th><th>STATUS</th><th>ADDED</th></tr></thead><tbody>{docs.map(d=><tr key={d.id}><td><div className="doc-cell"><div className="doc-icon"><FileText size={17}/></div><div><b>{d.fileName}</b><small>{d.sourceKey}</small></div></div></td><td>{d.contentType.toUpperCase()}</td><td>{d.chunkCount}</td><td><span className={`status-badge ${d.status.toLowerCase()}`}>{d.status}</span></td><td>{new Date(d.createdAtUtc).toLocaleDateString()}</td></tr>)}{docs.length===0&&<tr><td colSpan={5} className="empty-cell">No documents indexed yet. Upload a source document to get started.</td></tr>}</tbody></table></div>
 </div>
}
