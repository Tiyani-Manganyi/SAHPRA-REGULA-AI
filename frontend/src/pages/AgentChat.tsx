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
     const doc=new jsPDF({unit:"pt",format:"a4",compress:true});
     const PW=doc.internal.pageSize.getWidth();
     const PH=doc.internal.pageSize.getHeight();
     const ML=52,MR=52,MT=52,MB=52;
     const CW=PW-ML-MR;
     // Brand colours
     const TEAL:[number,number,number]=[0,128,116];
     const TEAL_LIGHT:[number,number,number]=[0,160,145];
     const NAVY:[number,number,number]=[10,24,54];
     const SLATE:[number,number,number]=[74,85,104];
     const SILVER:[number,number,number]=[226,232,240];
     const WHITE:[number,number,number]=[255,255,255];
     const AMBER:[number,number,number]=[251,191,36];

     let page=1;
     const addHeader=()=>{
       // Green header bar
       doc.setFillColor(...TEAL);
       doc.rect(0,0,PW,54,"F");
       // Logo text
       doc.setFont("helvetica","bold");doc.setFontSize(16);
       doc.setTextColor(...WHITE);
       doc.text("SAHPRA",ML,34);
       doc.setFont("helvetica","normal");doc.setFontSize(9);
       doc.text("Regulatory Intelligence Platform",ML+72,34);
       // Right-aligned doc type tag
       const tag="REGULATORY INTELLIGENCE EXPORT";
       doc.setFontSize(7.5);doc.setTextColor(180,230,225);
       doc.text(tag,PW-MR-doc.getTextWidth(tag),34);
     };
     const addFooter=(pgNum:number,total:number)=>{
       // Footer bar
       doc.setFillColor(...NAVY);
       doc.rect(0,PH-32,PW,32,"F");
       doc.setFont("helvetica","normal");doc.setFontSize(7.5);doc.setTextColor(180,200,230);
       doc.text("DECISION SUPPORT ONLY — Verify all findings against official SAHPRA source documents before regulatory submission.",ML,PH-13);
       doc.setTextColor(...SILVER);
       const pTxt=`Page ${pgNum} of ${total}`;
       doc.text(pTxt,PW-MR-doc.getTextWidth(pTxt),PH-13);
     };
     const addDraftWatermark=()=>{
       doc.setFont("helvetica","bold");doc.setFontSize(72);
       doc.setTextColor(240,240,240);
       doc.saveGraphicsState?.();
       doc.text("CONFIDENTIAL",PW/2,PH/2,{angle:45,align:"center"});
       doc.restoreGraphicsState?.();
     };

     let y=MT+54+18; // below header

     const pageBreak=()=>{
       doc.addPage();page++;
       addHeader();addDraftWatermark();
       y=MT+54+18;
     };
     const ensureY=(need:number)=>{if(y+need>PH-MB-32)pageBreak();};

     // ── Cover section ───────────────────────────────────────────────────────
     addHeader();addDraftWatermark();

     // Title block
     doc.setFillColor(248,250,252);
     doc.roundedRect(ML,y,CW,86,6,6,"F");
     doc.setDrawColor(...SILVER);doc.setLineWidth(0.5);
     doc.roundedRect(ML,y,CW,86,6,6,"S");
     // Accent stripe
     doc.setFillColor(...TEAL);
     doc.roundedRect(ML,y,4,86,2,2,"F");
     doc.setFont("helvetica","bold");doc.setFontSize(18);doc.setTextColor(...NAVY);
     doc.text("Regulatory Intelligence",ML+16,y+28);
     doc.setFontSize(12);doc.setTextColor(...TEAL);
     doc.text("Conversation Export Report",ML+16,y+46);
     doc.setFont("helvetica","normal");doc.setFontSize(8.5);doc.setTextColor(...SLATE);
     const now=new Date();
     doc.text(`Generated: ${now.toLocaleDateString("en-ZA",{weekday:"long",year:"numeric",month:"long",day:"numeric"})} at ${now.toLocaleTimeString("en-ZA")}`,ML+16,y+64);
     doc.text(`Total exchanges: ${messages.filter(m=>m.role==="user").length} questions, ${messages.filter(m=>m.role==="assistant").length} responses`,ML+16,y+76);
     y+=86+20;

     // ── Messages ─────────────────────────────────────────────────────────────
     let msgIndex=0;
     for(const m of messages){
       if(m.role==="user"){
         msgIndex++;
         ensureY(50);
         // User question block
         const qLabel=`Q${msgIndex}`;
         doc.setFillColor(241,245,249);
         const textLines=doc.splitTextToSize(m.text,CW-28);
         const blockH=Math.max(44,textLines.length*13+22);
         doc.roundedRect(ML,y,CW,blockH,4,4,"F");
         // User pill
         doc.setFillColor(...SLATE);
         doc.roundedRect(ML+8,y+8,32,16,8,8,"F");
         doc.setFont("helvetica","bold");doc.setFontSize(7.5);doc.setTextColor(...WHITE);
         doc.text(qLabel,ML+8+16-doc.getTextWidth(qLabel)/2,y+19);
         // User label
         doc.setFont("helvetica","bold");doc.setFontSize(9);doc.setTextColor(...SLATE);
         doc.text("User Question",ML+46,y+19);
         // Question text
         doc.setFont("helvetica","normal");doc.setFontSize(10);doc.setTextColor(30,41,59);
         let ty=y+34;
         for(const line of textLines){doc.text(line,ML+12,ty);ty+=13;}
         y+=blockH+8;
       } else {
         ensureY(60);
         // Agent answer block
         const answerLines=doc.splitTextToSize(m.text,CW-28);
         const hasConf=!!(m.confidence&&CONF_LABEL[m.confidence]);
         const hasSources=!!(m.sources&&m.sources.length>0);
         const baseH=answerLines.length*13+36;
         const srcH=hasSources?(m.sources!.length*16+24):0;
         const totalH=baseH+srcH+8;
         ensureY(totalH);

         // Agent block background
         doc.setFillColor(240,253,250);
         doc.roundedRect(ML,y,CW,totalH,4,4,"F");
         doc.setDrawColor(...TEAL_LIGHT);doc.setLineWidth(0.4);
         doc.roundedRect(ML,y,CW,totalH,4,4,"S");
         // Teal left accent
         doc.setFillColor(...TEAL);
         doc.roundedRect(ML,y,3,totalH,2,2,"F");

         // Agent pill
         doc.setFillColor(...TEAL);
         doc.roundedRect(ML+8,y+8,52,16,8,8,"F");
         doc.setFont("helvetica","bold");doc.setFontSize(7.5);doc.setTextColor(...WHITE);
         doc.text("AI AGENT",ML+34-doc.getTextWidth("AI AGENT")/2,y+19);

         // Confidence badge
         if(hasConf){
           const confLabel=CONF_LABEL[m.confidence!];
           const badgeW=doc.getTextWidth(confLabel)+14;
           const badgeColor=m.confidence==="high"?[34,197,94]:m.confidence==="medium"?[251,191,36]:m.confidence==="low"?[249,115,22]:[148,163,184];
           doc.setFillColor(badgeColor[0],badgeColor[1],badgeColor[2]);
           doc.roundedRect(ML+66,y+8,badgeW,16,8,8,"F");
           doc.setFont("helvetica","bold");doc.setFontSize(7.5);doc.setTextColor(...WHITE);
           doc.text(confLabel,ML+66+7,y+19);
         }

         // Agent label
         doc.setFont("helvetica","bold");doc.setFontSize(9);doc.setTextColor(...TEAL);
         doc.text("Regulatory Agent Response",ML+(hasConf?66+doc.getTextWidth(CONF_LABEL[m.confidence||""]||"")+24:66),y+19);

         // Answer text
         doc.setFont("helvetica","normal");doc.setFontSize(10);doc.setTextColor(15,30,30);
         let ty=y+34;
         for(const line of answerLines){doc.text(line,ML+12,ty);ty+=13;}

         // Sources section
         if(hasSources){
           ty+=8;
           doc.setFillColor(209,236,233);
           doc.roundedRect(ML+8,ty-4,CW-16,srcH,3,3,"F");
           doc.setFont("helvetica","bold");doc.setFontSize(8);doc.setTextColor(...TEAL);
           doc.text("▸  RETRIEVED EVIDENCE SOURCES",ML+16,ty+8);ty+=20;
           doc.setFont("helvetica","normal");doc.setFontSize(8.5);
           for(const s of m.sources!){
             doc.setTextColor(20,80,70);
             const score=Math.round(s.score*100);
             const scoreBar="█".repeat(Math.round(score/20))+"░".repeat(5-Math.round(score/20));
             doc.text(`${scoreBar} ${score}%`,ML+16,ty);
             doc.setTextColor(30,41,59);
             doc.setFont("helvetica","bold");doc.setFontSize(8.5);
             doc.text(s.fileName,ML+68,ty);
             doc.setFont("helvetica","normal");doc.setTextColor(...SLATE);
             if(s.pageOrSection)doc.text(`  —  ${s.pageOrSection}`,ML+68+doc.getTextWidth(s.fileName),ty);
             ty+=16;
           }
         }
         y+=totalH+12;
       }
     }

     // ── Disclaimer box on last page ─────────────────────────────────────────
     ensureY(68);
     doc.setFillColor(255,251,235);
     doc.roundedRect(ML,y,CW,60,4,4,"F");
     doc.setDrawColor(...AMBER);doc.setLineWidth(0.5);
     doc.roundedRect(ML,y,CW,60,4,4,"S");
     doc.setFillColor(...AMBER);doc.roundedRect(ML,y,4,60,2,2,"F");
     doc.setFont("helvetica","bold");doc.setFontSize(9);doc.setTextColor(146,64,14);
     doc.text("⚠  IMPORTANT DISCLAIMER",ML+14,y+16);
     doc.setFont("helvetica","normal");doc.setFontSize(8.5);doc.setTextColor(120,53,15);
     const disc=doc.splitTextToSize(
       "This document was generated by the SAHPRA Regulatory Intelligence AI Agent for decision-support purposes only. "+
       "It does not constitute official regulatory guidance or a formal SAHPRA determination. "+
       "All findings must be independently verified against the original source documents and current SAHPRA guidelines before use in any regulatory submission.",
       CW-20);
     let dy=y+30;
     for(const dl of disc){doc.text(dl,ML+14,dy);dy+=13;}

     // ── Add footers to all pages ─────────────────────────────────────────────
     const totalPages=page;
     for(let p=1;p<=totalPages;p++){
       doc.setPage(p);
       addFooter(p,totalPages);
     }

     const ts=new Date().toISOString().slice(0,10);
     doc.save(`SAHPRA-Intelligence-Report-${ts}.pdf`);
   }catch(e){
     console.error("PDF export error",e);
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
