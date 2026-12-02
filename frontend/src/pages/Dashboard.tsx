import { useEffect,useState } from 'react';
import { Activity, ArrowRight, Bot, CalendarDays, CheckCircle2, CircleAlert, Database, FileCheck2, FileText, Plus, ShieldCheck, Sparkles, UploadCloud, BookOpen, Clock3, ChartNoAxesCombined, Zap } from 'lucide-react';
import { Link } from 'react-router-dom';
import { getHealth, getDocuments, getR2Objects, ingestAll } from '../services/agent';
import type { DocumentItem } from '../types';

type HealthData = { documents:number; chunks:number; embeddingProvider:string; geminiModel:string; r2Configured:boolean; status:string };

export default function Dashboard(){
  const [health,setHealth]=useState<HealthData|null>(null);
  const [docs,setDocs]=useState<DocumentItem[]>([]);
  const [r2Count,setR2Count]=useState<number|null>(null);
  const [syncing,setSyncing]=useState(false);
  const [syncMsg,setSyncMsg]=useState("");
  const [loadError,setLoadError]=useState(false);

  function loadAll(){
    getHealth().then(r=>setHealth(r.data)).catch(()=>setLoadError(true));
    getDocuments().then(setDocs).catch(()=>{});
    getR2Objects().then(r=>setR2Count(r.count)).catch(()=>setR2Count(null));
  }
  useEffect(()=>{loadAll();},[]);

  async function syncBucket(){
    setSyncing(true);setSyncMsg("");
    try{
      const r=await ingestAll();
      setSyncMsg(`Synced ${r.totalObjects} R2 object(s) — ${r.processed} indexed, ${r.chunks} chunks added.`);
      loadAll();
    }catch(e:any){
      setSyncMsg(e?.response?.data?.detail??"Bucket sync failed — check R2 credentials.");
    }finally{setSyncing(false);}
  }

  const recentDocs=[...docs].sort((a,b)=>b.createdAtUtc.localeCompare(a.createdAtUtc)).slice(0,5);
  const indexedCount=docs.filter(d=>d.status==='INDEXED').length;
  const pendingCount=docs.length-indexedCount;

  return <div className="sa-dashboard">
    <div className="sa-dash-heading">
      <div><span className="sa-dash-eyebrow">REGULATORY INTELLIGENCE / OVERVIEW</span><h1>Good day. Welcome back.</h1><p>Your regulatory work, documents and compliance activities at a glance.</p></div>
      <Link className="sa-dash-upload" to="/workspace/documents"><UploadCloud size={17}/> Upload Document</Link>
    </div>

    <section className="sa-dash-hero">
      <div className="sa-dash-hero-image"/><div className="sa-dash-hero-shade"/>
      <div className="sa-dash-hero-copy"><span><Sparkles size={14}/> SAHPRA REGULA AI</span><h2>Regulatory intelligence<br/><em>with evidence at its core.</em></h2><p>Explore regulatory guidance, analyse dossier documents and organise compliance work in one intelligent workspace.</p><Link to="/workspace/chat">Ask the AI Agent <ArrowRight size={16}/></Link></div>
      <div className="sa-dash-hero-mark"><Bot size={52}/></div>
    </section>

    <section className="sa-dash-metrics">
      <article><span className="metric-icon blue"><FileText/></span><div><small>Documents</small><b>{docs.length}</b><p>{indexedCount} indexed{pendingCount>0?`, ${pendingCount} pending`:""}</p></div><span className="metric-trend">Library</span></article>
      <article><span className="metric-icon teal"><Database/></span><div><small>Knowledge chunks</small><b>{health?health.chunks:"—"}</b><p>Embedded &amp; searchable</p></div><span className="metric-trend">RAG-ready</span></article>
      <article><span className="metric-icon amber"><CircleAlert/></span><div><small>R2 bucket objects</small><b>{r2Count??"—"}</b><p>{health?.r2Configured?"Connected":"Not configured"}</p></div><span className="metric-trend warning">{health?.r2Configured?"Live":"Offline"}</span></article>
      <article><span className="metric-icon green"><Activity/></span><div><small>Workspace status</small><b className="metric-online">{loadError?"Backend offline":"System online"}</b><p>{health?`${health.embeddingProvider} · local AI engine`:"Connecting…"}</p></div><span className="metric-trend">{loadError?"Offline":"Live"}</span></article>
    </section>

    <section className="sa-dash-content-grid">
      <article className="sa-dash-panel sa-findings-panel">
        <div className="sa-panel-heading"><div><h2>Recently indexed documents</h2><p>Latest sources added to the knowledge base</p></div><Link to="/workspace/documents">View all <ArrowRight size={15}/></Link></div>
        <div className="sa-findings-table-wrap">
          <table className="sa-findings-table"><thead><tr><th>File</th><th>Type</th><th>Chunks</th><th>Status</th></tr></thead>
          <tbody>{recentDocs.map(d=><tr key={d.id}><td><b className="sa-finding-id">{d.fileName}</b></td><td>{d.contentType}</td><td>{d.chunkCount}</td><td><span className={`sa-finding-status ${d.status!=='INDEXED'?'progress':''}`}>{d.status}</span></td></tr>)}
          {recentDocs.length===0&&<tr><td colSpan={4} className="empty-cell">No documents indexed yet — upload one or sync your R2 bucket.</td></tr>}
          </tbody></table>
        </div>
        <div className="sa-panel-footnote">Live data from your knowledge base. AI-generated answers are decision support only — verify against official SAHPRA sources.</div>
      </article>

      <aside className="sa-dash-side">
        <article className="sa-dash-panel sa-service-panel">
          <div className="sa-panel-heading"><div><h2>Workspace services</h2><p>Live system capability status</p></div><span className="sa-live-dot"/></div>
          <div className="sa-service-row"><span><Bot/></span><div><b>AI Assistant</b><small>{health?health.geminiModel:"Checking…"}</small></div><em>{loadError?"Offline":"Online"}</em></div>
          <div className="sa-service-row"><span><Database/></span><div><b>RAG knowledge base</b><small>{health?`${health.documents} documents · ${health.chunks} chunks`:"Connecting…"}</small></div><em>{loadError?"Offline":"Active"}</em></div>
          <div className="sa-service-row"><span><ShieldCheck/></span><div><b>Human oversight</b><small>Reviewer confirmation required</small></div><em className="human-tag">Required</em></div>
        </article>
        <article className="sa-dash-panel sa-quick-panel">
          <div className="sa-panel-heading"><div><h2>Quick actions</h2><p>Continue your work</p></div></div>
          <Link to="/workspace/intelligence"><span><Sparkles/></span><div><b>Open intelligence workspace</b><small>Explore regulatory tools</small></div><ArrowRight/></Link>
          <Link to="/workspace/documents"><span><Plus/></span><div><b>Upload a document</b><small>Add a regulatory source</small></div><ArrowRight/></Link>
          <button className="dash-sync-action" disabled={syncing} onClick={syncBucket}><span><Zap/></span><div><b>{syncing?"Training on R2 bucket…":"Train on R2 bucket"}</b><small>Index every document in Cloudflare R2</small></div><ArrowRight/></button>
          <Link to="/workspace/analytics"><span><ChartNoAxesCombined/></span><div><b>View analytics</b><small>Review workspace activity</small></div><ArrowRight/></Link>
        </article>
        {syncMsg&&<article className="sa-dash-note"><Zap size={16}/><p>{syncMsg}</p></article>}
        <article className="sa-dash-note"><Clock3 size={16}/><p><b>Regulatory reminder</b><br/>AI-generated content is decision support only. Confirm every conclusion against current official sources and obtain qualified human review.</p></article>
      </aside>
    </section>

    <section className="intel-directory dash-tool-links">{[{to:'/workspace/registration',icon:CalendarDays,t:'Registration tracker',d:'Monitor applications and target dates'},{to:'/workspace/gmp',icon:CheckCircle2,t:'GMP compliance',d:'Review quality and inspection readiness'},{to:'/workspace/ctd',icon:FileCheck2,t:'CTD / eCTD assistant',d:'Prepare dossier checklists'},{to:'/workspace/research',icon:BookOpen,t:'Regulatory research',d:'Find evidence in source documents'}].map(x=><Link to={x.to} className="intel-tool-card" key={x.to}><span><x.icon size={21}/></span><div><b>{x.t}</b><p>{x.d}</p></div><ArrowRight size={16}/></Link>)}</section>
  </div>;
}
