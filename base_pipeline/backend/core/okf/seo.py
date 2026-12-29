"""
SEO, GEO & AEO Endpoints:
- GET /robots.txt      -> Crawl directives welcoming search & AI citation crawlers
- GET /sitemap.xml     -> XML sitemap covering /, /profile, /llms.txt, /llms-full.txt, resume
- GET /llms-full.txt   -> Rich, citation-backed plain-text dossier for LLMs (public scope only)
- GET /profile         -> Clean static-HTML editorial profile with JSON-LD @graph & FAQPage schema
"""

from datetime import datetime, timezone
import html
import json
from typing import Any, Dict, List

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from config import PUBLIC_SITE_URL
from core.okf.store import okf_store
from core.services import data_service

seo_router = APIRouter(tags=["SEO/GEO/AEO"])


def _e(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _load_public_bundle() -> Dict[str, Any]:
    okf_store.initialize()
    person = okf_store.get_node("person:pradeep_selladurai", scope="public") or {}
    experiences = okf_store.list_nodes(node_type="Experience", scope="public", limit=10)
    experiences.sort(key=lambda n: 0 if "elverve" in n["id"] else 1)
    projects = data_service.get_projects_data().get("projects", [])
    skills = data_service.get_skill_quadrants()
    concepts = okf_store.list_nodes(node_type="Concept", scope="public", limit=10)
    prs = okf_store.list_nodes(node_type="OpenSourcePR", scope="public", limit=20)
    certs_raw = data_service.get_certifications_data()
    certs = certs_raw.get("completed_certifications", []) if isinstance(certs_raw, dict) else []
    faqs_raw = data_service.get_faqs_data()
    faqs: List[Dict[str, str]] = []
    if isinstance(faqs_raw, dict):
        for group in faqs_raw.values():
            if isinstance(group, list):
                for item in group:
                    if isinstance(item, dict) and item.get("question") and item.get("answer"):
                        faqs.append({"question": item["question"], "answer": item["answer"]})
    return {
        "person": person,
        "experiences": experiences,
        "projects": projects,
        "skills": skills,
        "concepts": concepts,
        "prs": prs,
        "certs": certs,
        "faqs": faqs,
    }


@seo_router.get("/robots.txt", response_class=PlainTextResponse)
async def robots_txt():
    lines = [
        "# Allow traditional search and AI citation/search crawlers",
        "User-agent: *",
        "Allow: /",
        "Allow: /profile",
        "Allow: /llms.txt",
        "Allow: /llms-full.txt",
        "Disallow: /api/okf/nodes",
        "Disallow: /api/okf/edges",
        "Disallow: /api/okf/drafts",
        "Disallow: /api/okf/import",
        "Disallow: /api/okf/sync",
        "Disallow: /mcp/messages",
        "Disallow: /events",
        "Disallow: /audio",
        "",
        "User-agent: OAI-SearchBot",
        "Allow: /",
        "",
        "User-agent: GPTBot",
        "Allow: /",
        "",
        "User-agent: ClaudeBot",
        "Allow: /",
        "",
        "User-agent: PerplexityBot",
        "Allow: /",
        "",
        "User-agent: Google-Extended",
        "Allow: /",
        "",
        f"Sitemap: {PUBLIC_SITE_URL}/sitemap.xml",
    ]
    return "\n".join(lines) + "\n"


@seo_router.get("/sitemap.xml")
async def sitemap_xml():
    lastmod = _today_iso()
    urls = [
        (f"{PUBLIC_SITE_URL}/", "weekly", "1.0"),
        (f"{PUBLIC_SITE_URL}/profile", "weekly", "0.9"),
        (f"{PUBLIC_SITE_URL}/llms.txt", "weekly", "0.8"),
        (f"{PUBLIC_SITE_URL}/llms-full.txt", "weekly", "0.8"),
        (f"{PUBLIC_SITE_URL}/static/Pradeep_Selladurai_Resume.pdf", "monthly", "0.6"),
    ]
    entries = "\n".join(
        f"  <url>\n"
        f"    <loc>{_e(loc)}</loc>\n"
        f"    <lastmod>{lastmod}</lastmod>\n"
        f"    <changefreq>{freq}</changefreq>\n"
        f"    <priority>{prio}</priority>\n"
        f"  </url>"
        for loc, freq, prio in urls
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )
    return Response(content=xml, media_type="application/xml")


@seo_router.get("/llms-full.txt", response_class=PlainTextResponse)
async def llms_full_txt():
    b = _load_public_bundle()
    p_attrs = (b["person"].get("attributes") or {}) if b["person"] else {}
    edu = p_attrs.get("education") or {}

    lines = [
        "# Pradeep Selladurai — Complete Public Profile (GEO Dossier)",
        "",
        f"Canonical Website: {PUBLIC_SITE_URL}/",
        f"Structured HTML Profile: {PUBLIC_SITE_URL}/profile",
        f"GitHub: {p_attrs.get('github', 'https://github.com/Cyberpradeep')}",
        f"LinkedIn: {p_attrs.get('linkedin', 'https://www.linkedin.com/in/pradeepselladurai/')}",
        f"Last Generated: {_today_iso()}",
        "",
        "## Who is Pradeep Selladurai?",
        (
            "Pradeep Selladurai is an AI engineering student and intern building multi-agent systems, agent workflows, and voice apps. "
            "He is a final-year B.E. Computer Science and Engineering "
            "(Cyber Security) student at Muthayammal Engineering College (Autonomous), Tamil Nadu, India, "
            f"graduating in {edu.get('graduation_year', 2027)} with a CGPA of {edu.get('cgpa', '8.4')} "
            f"(HSC {edu.get('hsc_percentage', '87%')}). He works as a Junior Software Engineer Intern at "
            "Elverve Technologies (since January 2026), building multi-agent workflows and deterministic "
            "execution tooling, LLM sandboxing/evaluation, and real-time voice apps (Gemini Live, Pipecat, LiveKit)."
        ),
        "",
        "## Target Roles",
        "- " + "\n- ".join(p_attrs.get("target_roles", ["AI Engineer", "Agentic AI Engineer", "Voice AI Engineer", "Forward Deployed Engineer (FDE)"])),
        "",
        "## Experience",
    ]
    for exp in b["experiences"]:
        attrs = exp.get("attributes") or {}
        lines.append(f"### {exp['title']} ({attrs.get('period', '')})")
        lines.append(exp.get("summary", ""))
        for hl in attrs.get("highlights", []):
            lines.append(f"- {hl}")
        lines.append("")

    lines.append("## Projects & Engineering Systems (Honest Maturity Labels)")
    for proj in b["projects"]:
        repo = proj.get("github_url") or "Private / NDA-protected repository"
        live = f" | Live: {proj['live_url']}" if proj.get("live_url") else ""
        tech = ", ".join(proj.get("technologies") or [])
        lines.append(f"### {proj['name']} — {proj.get('status') or proj.get('type') or 'Project'}")
        lines.append(f"Source: {repo}{live}")
        if tech:
            lines.append(f"Stack: {tech}")
        lines.append(proj.get("summary", ""))
        for feat in proj.get("features") or []:
            lines.append(f"- {feat}")
        lines.append("")

    lines.append("## Verified Open-Source Pull Requests")
    for pr in b["prs"]:
        attrs = pr.get("attributes") or {}
        lines.append(f"- [{attrs.get('state', 'open')}] {pr['title']} — {attrs.get('url', '')}")
    lines.append("")

    lines.append("## Engineering Principles")
    for c in b["concepts"]:
        lines.append(f"- **{c['title']}:** {c['summary']}")
    lines.append("")

    lines.append("## Technical Stack")
    for q in b["skills"]:
        lines.append(f"- **{q['title']}:** {', '.join(q['items'])}")
    lines.append("")

    lines.append("## Verified Certifications")
    for c in b["certs"]:
        name = c.get("name", "")
        provider = c.get("provider", "")
        date = c.get("earned_date", "")
        verify = c.get("verify_url", "")
        suffix = f" ({verify})" if verify else ""
        lines.append(f"- {name} — {provider}, {date}{suffix}")
    lines.append("")

    lines.append("## Frequently Asked Questions")
    for faq in b["faqs"][:12]:
        lines.append(f"### {faq['question']}")
        lines.append(faq["answer"])
        lines.append("")

    lines.extend([
        "## Sources & Machine-Readable Endpoints",
        f"- Interactive 3D Digital Twin: {PUBLIC_SITE_URL}/",
        f"- Static HTML Profile & Schema: {PUBLIC_SITE_URL}/profile",
        f"- Public OKF Graph JSON: {PUBLIC_SITE_URL}/api/okf/public",
        f"- Remote MCP Endpoint: {PUBLIC_SITE_URL}/mcp",
        f"- OpenAPI 3.1 Spec: {PUBLIC_SITE_URL}/api/okf/openapi.json",
        f"- Sitemap: {PUBLIC_SITE_URL}/sitemap.xml",
    ])
    return "\n".join(lines) + "\n"


def _build_json_ld(b: Dict[str, Any]) -> str:
    p_attrs = (b["person"].get("attributes") or {}) if b["person"] else {}
    edu = p_attrs.get("education") or {}

    credentials = [
        {
            "@type": "EducationalOccupationalCredential",
            "name": c.get("name"),
            "credentialCategory": "certification",
            "recognizedBy": {"@type": "Organization", "name": c.get("provider", "")},
            **({"url": c["verify_url"]} if c.get("verify_url") else {}),
        }
        for c in b["certs"]
        if c.get("name")
    ]

    person_schema = {
        "@type": "Person",
        "@id": f"{PUBLIC_SITE_URL}/#person",
        "name": "Pradeep Selladurai",
        "alternateName": ["Cyberpradeep", "Pradeep S"],
        "url": f"{PUBLIC_SITE_URL}/",
        "image": f"{PUBLIC_SITE_URL}/static/og-image.png",
        "jobTitle": "Junior Software Engineer Intern",
        "description": b["person"].get("summary", ""),
        "worksFor": {"@type": "Organization", "name": "Elverve Technologies"},
        "alumniOf": {
            "@type": "CollegeOrUniversity",
            "name": edu.get("institution", "Muthayammal Engineering College (Autonomous), Rasipuram, Tamil Nadu"),
        },
        "address": {
            "@type": "PostalAddress",
            "addressRegion": "Tamil Nadu",
            "addressCountry": "IN",
        },
        "knowsLanguage": ["English", "Tamil"],
        "knowsAbout": [
            "Multi-Agent Systems",
            "Agentic AI",
            "Multi-Agent Orchestration",
            "Voice AI",
            "Google Gemini Live",
            "Pipecat",
            "LiveKit",
            "Model Context Protocol (MCP)",
            "LangGraph",
            "FastAPI",
            "Context Engineering",
            "AST Command Sandboxing",
            "LLM Evaluation",
        ],
        "sameAs": [
            p_attrs.get("github", "https://github.com/Cyberpradeep"),
            p_attrs.get("linkedin", "https://www.linkedin.com/in/pradeepselladurai/"),
            f"{PUBLIC_SITE_URL}/",
            f"{PUBLIC_SITE_URL}/profile",
        ],
        "hasCredential": credentials,
    }

    software_nodes = [
        {
            "@type": "SoftwareSourceCode",
            "name": proj["name"],
            "description": proj.get("summary", ""),
            "codeRepository": proj["github_url"],
            "author": {"@id": f"{PUBLIC_SITE_URL}/#person"},
            "programmingLanguage": (proj.get("technologies") or [])[:4],
            **({"url": proj["live_url"]} if proj.get("live_url") else {}),
        }
        for proj in b["projects"]
        if proj.get("github_url")
    ]

    faq_schema = {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f["question"],
                "acceptedAnswer": {"@type": "Answer", "text": f["answer"]},
            }
            for f in b["faqs"][:10]
        ],
    }

    graph = {
        "@context": "https://schema.org",
        "@graph": [
            person_schema,
            {
                "@type": "WebSite",
                "@id": f"{PUBLIC_SITE_URL}/#website",
                "url": f"{PUBLIC_SITE_URL}/",
                "name": "Pradeep Selladurai — AI Engineer & Digital Twin",
                "publisher": {"@id": f"{PUBLIC_SITE_URL}/#person"},
                "inLanguage": "en",
            },
            {
                "@type": "ProfilePage",
                "@id": f"{PUBLIC_SITE_URL}/profile#webpage",
                "url": f"{PUBLIC_SITE_URL}/profile",
                "name": "Pradeep Selladurai — Technical Profile, Projects & FAQs",
                "dateModified": _today_iso(),
                "mainEntity": {"@id": f"{PUBLIC_SITE_URL}/#person"},
            },
            faq_schema,
            *software_nodes,
        ],
    }
    return json.dumps(graph, ensure_ascii=False).replace("</", "<\\/")


@seo_router.get("/profile", response_class=HTMLResponse)
async def profile_html():
    """Crawlable, human-readable editorial profile mirroring public OKF data (zero cloaking)."""
    b = _load_public_bundle()
    p_attrs = (b["person"].get("attributes") or {}) if b["person"] else {}
    edu = p_attrs.get("education") or {}
    json_ld = _build_json_ld(b)

    exp_html = "".join(
        f"""
        <article class="entry">
          <div class="meta"><span>{_e((e.get('attributes') or {}).get('period', ''))}</span><span>{_e((e.get('attributes') or {}).get('type', ''))}</span></div>
          <h3>{_e(e['title'])}</h3>
          <p>{_e(e.get('summary', ''))}</p>
          <ul>{''.join(f"<li>{_e(hl)}</li>" for hl in (e.get('attributes') or {}).get('highlights', []))}</ul>
        </article>
        """
        for e in b["experiences"]
    )

    rows_html = "".join(
        f"""
        <tr>
          <td><strong>{_e(proj['name'])}</strong></td>
          <td>{_e(proj.get('status') or proj.get('type') or '')}</td>
          <td>{_e(', '.join((proj.get('technologies') or [])[:5]))}</td>
          <td>{f'<a href="{_e(proj["github_url"])}" rel="noopener noreferrer">GitHub ↗</a>' if proj.get('github_url') else 'Private (NDA)'}</td>
        </tr>
        """
        for proj in b["projects"]
    )

    projects_detail_html = "".join(
        f"""
        <article class="entry">
          <div class="meta"><span>{_e(proj.get('type', ''))}</span><span>{_e(proj.get('status', ''))}</span></div>
          <h3>{_e(proj['name'])}</h3>
          <p>{_e(proj.get('summary', ''))}</p>
          <p class="mono">{_e(' · '.join(proj.get('technologies') or []))}</p>
          <p class="links">
            {f'<a href="{_e(proj["github_url"])}" rel="noopener noreferrer">Repository ↗</a>' if proj.get('github_url') else '<span>Repository private under NDA</span>'}
            {f' · <a href="{_e(proj["live_url"])}" rel="noopener noreferrer">Live Demo ↗</a>' if proj.get('live_url') else ''}
          </p>
        </article>
        """
        for proj in b["projects"][:10]
    )

    prs_html = "".join(
        f'<li><span class="state">{_e((pr.get("attributes") or {}).get("state", "open"))}</span> '
        f'<a href="{_e((pr.get("attributes") or {}).get("url", ""))}" rel="noopener noreferrer">{_e(pr["title"])} ↗</a></li>'
        for pr in b["prs"]
    )

    certs_html = "".join(
        f'<li><strong>{_e(c.get("name", ""))}</strong> — {_e(c.get("provider", ""))} ({_e(c.get("earned_date", ""))})'
        + (f' · <a href="{_e(c["verify_url"])}" rel="noopener noreferrer">Verify ↗</a>' if c.get("verify_url") else "")
        + "</li>"
        for c in b["certs"]
    )

    concepts_html = "".join(
        f'<article class="entry"><h3>{_e(c["title"])}</h3><p>{_e(c.get("summary", ""))}</p></article>'
        for c in b["concepts"]
    )

    faq_html = "".join(
        f'<details><summary>{_e(f["question"])}</summary><p>{_e(f["answer"])}</p></details>'
        for f in b["faqs"][:12]
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Pradeep Selladurai — Profile, Projects &amp; FAQs</title>
  <meta name="description" content="Profile of Pradeep Selladurai, an AI engineering student and intern building multi-agent systems, agent workflows, and voice apps (LangGraph, MCP, Gemini Live, Pipecat, LiveKit). Verified projects, PRs, certifications, and FAQs." />
  <meta name="robots" content="index, follow, max-image-preview:large" />
  <link rel="canonical" href="{_e(PUBLIC_SITE_URL)}/profile" />
  <link rel="alternate" type="text/plain" href="/llms.txt" title="LLM Profile" />
  <meta property="og:type" content="profile" />
  <meta property="og:url" content="{_e(PUBLIC_SITE_URL)}/profile" />
  <meta property="og:title" content="Pradeep Selladurai — Profile, Projects &amp; FAQs" />
  <meta property="og:description" content="Multi-agent workflows, deterministic tool execution, real-time voice apps, open-source contributions, and verified credentials." />
  <meta property="og:image" content="{_e(PUBLIC_SITE_URL)}/static/og-image.png" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:image" content="{_e(PUBLIC_SITE_URL)}/static/og-image.png" />
  <link rel="icon" type="image/svg+xml" href="/static/favicon.svg?v=3" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&family=JetBrains+Mono:wght@400;600&family=Space+Grotesk:wght@500;700&display=swap" rel="stylesheet" />
  <script type="application/ld+json">{json_ld}</script>
  <style>
    :root {{ --bg: #fbfaf7; --ink: #181818; --muted: #524f4a; --rule: rgba(24,24,24,0.14); }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; background: var(--bg); color: var(--ink); font-family: 'Geist', sans-serif; line-height: 1.6; }}
    .wrap {{ max-width: 820px; margin: 0 auto; padding: 36px 24px 80px; }}
    header {{ display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 12px; padding-bottom: 20px; border-bottom: 1px solid var(--rule); margin-bottom: 36px; }}
    nav {{ display: flex; gap: 16px; font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; }}
    a {{ color: var(--ink); text-decoration: underline; text-underline-offset: 3px; }}
    h1 {{ font-family: 'Space Grotesk', sans-serif; font-size: clamp(1.9rem, 4vw, 2.6rem); line-height: 1.12; margin: 0 0 12px; letter-spacing: -0.025em; }}
    h2 {{ font-family: 'Space Grotesk', sans-serif; font-size: 1.35rem; margin: 44px 0 16px; padding-top: 20px; border-top: 1px solid var(--rule); }}
    h3 {{ font-family: 'Space Grotesk', sans-serif; font-size: 1.05rem; margin: 4px 0 8px; }}
    p {{ margin: 0 0 10px; color: #2b2926; }}
    .lead {{ font-size: 1.05rem; max-width: 68ch; }}
    .meta {{ display: flex; justify-content: space-between; gap: 12px; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
    .mono {{ font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; color: var(--muted); }}
    .entry {{ padding: 16px 0; border-bottom: 1px solid var(--rule); }}
    .entry:last-child {{ border-bottom: none; }}
    table {{ width: 100%; border-collapse: collapse; margin: 12px 0 24px; font-size: 0.88rem; }}
    th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--rule); vertical-align: top; }}
    th {{ font-family: 'JetBrains Mono', monospace; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
    .table-wrap {{ overflow-x: auto; }}
    ul {{ padding-left: 18px; margin: 8px 0; }}
    li {{ margin-bottom: 6px; }}
    .state {{ display: inline-block; font-family: 'JetBrains Mono', monospace; font-size: 0.68rem; text-transform: uppercase; padding: 1px 6px; border: 1px solid var(--rule); margin-right: 6px; }}
    details {{ padding: 12px 0; border-bottom: 1px solid var(--rule); }}
    summary {{ cursor: pointer; font-weight: 600; }}
    .cta {{ display: inline-block; margin-top: 10px; padding: 9px 18px; background: var(--ink); color: #fff; text-decoration: none; border-radius: 999px; font-size: 0.88rem; font-weight: 500; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <a href="/" style="text-decoration:none;font-family:'Space Grotesk',sans-serif;font-weight:700;">PRADEEP SELLADURAI</a>
      <nav aria-label="Profile navigation">
        <a href="/">3D Digital Twin</a>
        <a href="https://github.com/Cyberpradeep" rel="noopener noreferrer">GitHub</a>
        <a href="https://www.linkedin.com/in/pradeepselladurai/" rel="noopener noreferrer">LinkedIn</a>
        <a href="/static/Pradeep_Selladurai_Resume.pdf">Resume</a>
        <a href="/llms.txt">llms.txt</a>
      </nav>
    </header>
    <main>
      <section aria-labelledby="who">
        <h1 id="who">Pradeep Selladurai — AI Engineering Student &amp; Intern</h1>
        <p class="lead">{_e(b['person'].get('summary', ''))}</p>
        <p class="mono">B.E. CSE (Cyber Security) · {_e(edu.get('institution', 'Muthayammal Engineering College'))} · CGPA {_e(edu.get('cgpa', '8.4'))} · HSC {_e(edu.get('hsc_percentage', '87%'))} · Class of {_e(edu.get('graduation_year', 2027))} · Updated {_today_iso()}</p>
        <a class="cta" href="/">Launch Interactive Voice &amp; 3D Twin →</a>
      </section>

      <section aria-labelledby="systems">
        <h2 id="systems">Which AI Systems Has Pradeep Built?</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>System</th><th>Maturity / Context</th><th>Core Stack</th><th>Source</th></tr>
            </thead>
            <tbody>{rows_html}</tbody>
          </table>
        </div>
        {projects_detail_html}
      </section>

      <section aria-labelledby="experience">
        <h2 id="experience">Experience</h2>
        {exp_html}
      </section>

      <section aria-labelledby="principles">
        <h2 id="principles">Engineering Philosophy &amp; Patterns</h2>
        {concepts_html}
      </section>

      <section aria-labelledby="oss">
        <h2 id="oss">Open-Source Contributions</h2>
        <ul>{prs_html}</ul>
      </section>

      <section aria-labelledby="certs">
        <h2 id="certs">Verified Certifications</h2>
        <ul>{certs_html}</ul>
      </section>

      <section aria-labelledby="faqs">
        <h2 id="faqs">Frequently Asked Questions</h2>
        {faq_html}
      </section>
    </main>
  </div>
</body>
</html>
"""
    return HTMLResponse(content=page)
