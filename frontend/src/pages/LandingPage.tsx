import { Link } from "react-router-dom";
import {
  ArrowRight, ShieldCheck, FileSearch, BrainCircuit, ClipboardCheck,
  LockKeyhole, Globe2, Database, BarChart3, BookOpen,
  UploadCloud, Layers3, Sparkles, FileText
} from "lucide-react";

function Brand() {
  return <Link to="/" className="sa-public-brand">
    <span className="sa-public-seal"><ShieldCheck size={31}/></span>
    <span className="sa-public-authority"><b>SAHPRA</b><small>South African Health Products<br/>Regulatory Authority</small></span>
    <span className="sa-public-divider"/>
    <BrainCircuit className="sa-public-brain" size={39}/>
    <span className="sa-public-agent"><b>REGULA <em>AI</em></b><small>Regulatory Intelligence for Medicines</small></span>
  </Link>;
}

function SouthAfricanFlag() {
  return <span className="sa-hero-flag" aria-label="South African flag">
    <i className="red"/><i className="white"/><i className="blue"/><i className="green"/><i className="yellow"/><i className="black"/>
  </span>;
}

const features = [
  { icon: FileSearch, title: "Document Intelligence", body: "Analyse regulatory and dossier documents" },
  { icon: ShieldCheck, title: "Compliance & GMP", body: "Review requirements and quality controls" },
  { icon: BookOpen, title: "Regulatory Research", body: "Search evidence and official guidance" },
  { icon: Database, title: "Document Management", body: "Upload, index and manage submission dossiers" },
  { icon: BarChart3, title: "Regulatory Insights", body: "Track submissions, actions and reports" }
];

export default function LandingPage() {
  return <main className="sa-landing">
    <header className="sa-landing-header">
      <Brand/>
      <nav className="sa-landing-nav">
        <a href="#home" className="active">Home</a><a href="#features">Features</a>
        <a href="#how-it-works">How It Works</a><a href="#about">About SAHPRA</a><a href="#contact">Contact</a>
      </nav>
      <div className="sa-landing-actions">
        <Link to="/login" className="sa-login-link"><LockKeyhole size={16}/> Login</Link>
        <Link to="/signup" className="sa-signup-link"><ArrowRight size={16}/> Sign Up</Link>
      </div>
    </header>

    <section className="sa-landing-hero" id="home">
      <img src="/images/sahpra-regulatory-lab.jpg" alt="Pharmaceutical laboratory with South African flag" className="sa-landing-hero-image"/>
      <div className="sa-landing-hero-shade"/>
      <SouthAfricanFlag/>
      <div className="sa-landing-hero-copy">
        <span className="sa-landing-kicker">AI-POWERED REGULATORY INTELLIGENCE</span>
        <h1>SAHPRA REGULA<br/><em>AI</em></h1>
        <p>An intelligent regulatory workspace for medicines submissions, dossier analysis, compliance reviews and evidence-led regulatory research in South Africa.</p>
        <div className="sa-landing-cta">
          <Link to="/login"><BrainCircuit size={18}/> Start with AI Chat</Link>
          <a href="#how-it-works"><span>▶</span> Watch Overview</a>
        </div>
      </div>
    </section>

    <section className="sa-feature-strip" id="features">
      {features.map(({icon: Icon,title,body}) => <article key={title}>
        <span className="sa-feature-icon"><Icon size={31}/></span>
        <div><b>{title}</b><p>{body}</p></div>
      </article>)}
    </section>

    <section className="sa-how-section" id="how-it-works">
      <div className="sa-how-photo">
        <img src="/images/sahpra-building-panel.jpg" alt="South African regulatory building"/>
        <div className="sa-how-photo-label"><ShieldCheck size={16}/> Medicines regulatory intelligence</div>
      </div>
      <div className="sa-how-content">
        <span className="sa-section-kicker">A CLEARER REGULATORY WORKFLOW</span>
        <h2>How It Works</h2>
        <p>From document upload to intelligent regulatory answers in minutes.</p>
        <div className="sa-workflow">
          <div><span><UploadCloud/></span><b>1. Upload</b><small>Add SCoRE, CTD or regulatory documents</small></div>
          <i>→</i>
          <div><span><Layers3/></span><b>2. Process</b><small>Extract, structure and create knowledge chunks</small></div>
          <i>→</i>
          <div><span><Database/></span><b>3. Retrieve</b><small>Find the most relevant regulatory information</small></div>
          <i>→</i>
          <div><span><Sparkles/></span><b>4. Get Answers</b><small>Receive evidence-based answers with references</small></div>
        </div>
      </div>
    </section>

    <section className="sa-landing-about" id="about">
      <div><span className="sa-section-kicker">BUILT FOR REGULATORY TEAMS</span><h2>Evidence first.<br/><em>Human judgement always.</em></h2></div>
      <p>The agent supports document discovery and review workflows. It does not replace SAHPRA, regulatory assessors or authorised decision-makers. Always verify AI-generated content against the source documents and current official guidance.</p>
    </section>
    <footer className="sa-landing-footer" id="contact">
      <Brand/><span>South Africa · Regulatory intelligence workspace</span>
      <a href="https://www.sahpra.org.za/" target="_blank" rel="noreferrer">Official SAHPRA website <Globe2 size={14}/></a>
    </footer>
  </main>;
}
