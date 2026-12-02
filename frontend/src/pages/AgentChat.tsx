import { useState } from "react";
import { Bot, Copy, Download, Send, Sparkles, UserRound } from "lucide-react";
import { askAgent } from "../services/agent";
import type { ChatSource } from "../types";
type Message={role:"assistant"|"user";text:string;sources?:ChatSource[];confidence?:string};
const starters=["What are the outstanding SCoRE deficiencies?","Summarise the valsartan stability requirements.","What evidence is required for hydrochlorothiazide PSD?"];
const CONF_LABEL:Record<string,string>={high:"High confidence",medium:"Medium confidence",low:"Low confidence",none:"No match",unknown:""};

export default function AgentChat(){
 const [messages,setMessages]=useState<Message[]>([{role:"assistant",text:"Welcome to the SAHPRA Regulatory Intelligence Agent. I can search your indexed regulatory documents and provide evidence-linked answers. What would you like to investigate?"}]);
 const [value,setValue]=useState(""); const [busy,setBusy]=useState(false); const [error,setError]=useState(""); const [exporting,setExporting]=useState(false);

 async function send(q=value){
   if(!q.trim()||busy)return;
   // Last few turns give the agent conversation context, so a follow-up like
   // "what about its stability?" resolves against the previous subject.
   const history=messages.slice(-6).map(m=>({role:m.role,content:m.text}));
   setMessages(m=>[...m,{role:"user",text:q}]);setValue("");setBusy(true);setError("");
   try{
     const r=await askAgent(q,history);
     setMessages(m=>[...m,{role:"assistant",text:r.answer,sources:r.sources,confidence:r.confidence}]);
   }catch(e:any){
     setError(e?.response?.data?.detail??e?.response?.data?.message??"Could not reach the agent. Check that the FastAPI, model provider and vector database services are configured.");
   }finally{setBusy(false);}
 }

 async function exportPdf(){
   if(exporting)return;
   setExporting(true);
   try{
     const {jsPDF}=await import("jspdf");
     const doc=new jsPDF({unit:"pt",format:"a4"});
     const pageWidth=doc.internal.pageSize.getWidth();
     const margin=48;const maxWidth=pageWidth-margin*2;
     let y=56;
     doc.setFont("helvetica","bold");doc.setFontSize(16);
     doc.text("SAHPRA Regulatory Intelligence — Conversation Export",margin,y);
     y+=20;
     doc.setFont("helvetica","normal");doc.setFontSize(9);doc.setTextColor(110);
     doc.text(`Generated ${new Date().toLocaleString()} · Decision support only — verify against official sources.`,margin,y);
     y+=24;doc.setTextColor(20);
     const ensure=(need:number)=>{if(y+need>780){doc.addPage();y=56;}};
     for(const m of messages){
       ensure(40);
       doc.setFont("helvetica","bold");doc.setFontSize(10.5);
       doc.setTextColor(m.role==="assistant"?10:90,m.role==="assistant"?110:90,m.role==="assistant"?100:90);
       doc.text(m.role==="assistant"?"Regulatory Agent":"User",margin,y);
       if(m.confidence&&CONF_LABEL[m.confidence]){doc.setFontSize(8);doc.setTextColor(120);doc.text(`  (${CONF_LABEL[m.confidence]})`,margin+70,y);}
       y+=14;
       doc.setFont("helvetica","normal");doc.setFontSize(10);doc.setTextColor(30);
       const lines=doc.splitTextToSize(m.text,maxWidth);
       for(const line of lines){ensure(14);doc.text(line,margin,y);y+=13;}
       if(m.sources&&m.sources.length>0){
         y+=4;ensure(14);
         doc.setFont("helvetica","bold");doc.setFontSize(8.5);doc.setTextColor(70,120,115);
         doc.text("Sources:",margin,y);y+=12;
         doc.setFont("helvetica","normal");
         for(const s of m.sources){
           ensure(12);
           doc.text(`• ${s.fileName} — ${s.pageOrSection||s.sourceKey} (${Math.round(s.score*100)}% match)`,margin+8,y);
           y+=12;
         }
       }
       y+=16;
     }
     doc.save(`sahpra-agent-conversation-${Date.now()}.pdf`);
   }catch(e){
     setError("Could not export PDF. Try again.");
   }finally{setExporting(false);}
 }

 return <div className="page chat-page">
  <div className="page-heading">
    <div><div className="eyebrow">INTELLIGENCE / ASSISTANT</div><h1>Regulatory AI Assistant</h1><p>Ask questions across your indexed SAHPRA source documents.</p></div>
    <div style={{display:"flex",gap:10,alignItems:"center"}}>
      <button className="outline-btn" disabled={exporting||messages.length<2} onClick={()=>void exportPdf()}><Download size={15}/> {exporting?"Exporting…":"Export as PDF"}</button>
      <div className="model-chip"><span/> Retrieval augmented generation</div>
    </div>
  </div>
  <div className="chat-layout"><div className="chat-main"><div className="chat-toolbar"><div className="assistant-avatar"><Bot/></div><div><b>SAHPRA Regulatory Agent</b><small><span className="online-dot"/> Ready to assist</small></div><span className="evidence-tag">Evidence mode</span></div>
   <div className="messages">{messages.map((m,i)=><div key={i} className={`message-row ${m.role}`}><div className={`message-avatar ${m.role}`}>{m.role==="assistant"?<Bot size={17}/>:<UserRound size={17}/>}</div><div className="message-content"><div className="message-name">{m.role==="assistant"?"Regulatory Agent":"You"}{m.confidence&&CONF_LABEL[m.confidence]&&<span className={`confidence-badge conf-${m.confidence}`}>{CONF_LABEL[m.confidence]}</span>}</div><div className="bubble">{m.text}</div>{m.sources&&m.sources.length>0&&<div className="source-list"><b>Retrieved sources</b>{m.sources.map((s,j)=><div className="source-item" key={j}><div><strong>{s.fileName}</strong><small>{s.pageOrSection||s.sourceKey}</small></div><span>{Math.round(s.score*100)}% match</span></div>)}</div>}{m.role==="assistant"&&<button className="copy-btn" onClick={()=>navigator.clipboard.writeText(m.text)}><Copy size={13}/> Copy response</button>}</div></div>)}{busy&&<div className="message-row assistant"><div className="message-avatar assistant"><Bot size={17}/></div><div className="bubble typing">Searching source evidence and preparing an answer…</div></div>}</div>
   {error&&<div className="inline-error">{error}</div>}
   <div className="composer"><textarea value={value} onChange={e=>setValue(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();void send();}}} placeholder="Ask a regulatory question…" rows={2}/><button className="send-btn" disabled={!value.trim()||busy} onClick={()=>void send()}><Send size={17}/></button><small>AI responses can be incomplete. Verify important findings against the cited source documents.</small></div>
  </div><aside className="chat-side"><div className="side-card"><div className="side-title"><Sparkles size={17}/> Suggested questions</div>{starters.map(s=><button className="suggestion" key={s} onClick={()=>void send(s)}>{s}<span>↗</span></button>)}</div><div className="side-card trust-card"><div className="side-title"><Bot size={17}/> How the agent works</div><ol><li><b>Retrieve</b><span>Searches your indexed document chunks by semantic similarity.</span></li><li><b>Ground</b><span>Builds an answer only from the matching source excerpts.</span></li><li><b>Cite</b><span>Returns source file and page metadata with a match score.</span></li></ol></div><div className="side-note">This is a decision-support tool, not an official SAHPRA system or substitute for qualified regulatory review.</div></aside></div>
 </div>
}
