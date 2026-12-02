"""Static hierarchy views, separate from chronological research progression."""
from html import escape as e
import json
import os
from pathlib import Path
import textwrap

STYLE='''body{font:17px/1.6 system-ui,sans-serif;margin:0;background:#fafbf8;color:#1e2e25}main,nav,footer{max-width:1120px;margin:auto;padding:1.5rem}nav{display:flex;gap:1.5rem;flex-wrap:wrap;border-bottom:1px solid #ccd5cb}a{color:#245f36;text-underline-offset:.2em}h1{font-size:clamp(2rem,5vw,3rem);line-height:1.15}h2{margin-top:2rem}article{padding:1.3rem;border:1px solid #ccd5cb;background:#fff;border-radius:6px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:1rem}.status{font-weight:700}.graph{overflow-x:auto}table{border-collapse:collapse;width:100%;display:block;overflow:auto}th,td{padding:.7rem;border-bottom:1px solid #ccd5cb;text-align:left;vertical-align:top}summary{cursor:pointer;font-weight:650}.label{font-size:.85rem;text-transform:uppercase;letter-spacing:.08em}.note{padding:1rem;background:#eef2e9}a:focus-visible{outline:3px solid #758c13;outline-offset:3px}svg text{font-family:system-ui,sans-serif}footer{font-size:.9rem}'''


def render(registry,hierarchy,project,states):
    milestones={m['id']:m for m in hierarchy['milestones']};nodes={n['id']:n for n in registry['nodes']}
    classifications=hierarchy['classifications'];output=Path(hierarchy['output'])
    relative=lambda target:Path(os.path.relpath(target,output)).as_posix()
    history=e(relative(Path(project['output'])/'graph.html'),quote=True)
    stage=lambda ident:e(relative(Path(project['output'])/'stages'/f'{ident}.html'),quote=True)
    home=e(relative(project.get('home_page',str(Path(project['output'])/'index.html'))),quote=True)
    rank={'complete':0,'in-progress':1,'blocked':2,'planned':3}
    ordered=lambda items:sorted(items,key=lambda m:(rank[states[m['id']]['status']],m['order'],m['id']))
    def frame(title,body):
        return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} · {e(project["name"])}</title><style>{STYLE}</style></head><body><a href="#main">Skip to content</a><nav aria-label="Milestone navigation"><a href="{home}">Project</a><a href="index.html">Systems</a><a href="evidence.html">Evidence</a><a href="{history}">History</a></nav><main id="main">{body}</main><footer>Target hierarchy and acceptance are separate from historical execution status. <a href="graph.html">Milestone graph</a> · <a href="graph.json">Graph data</a></footer></body></html>\n'
    def badge(ident):
        s=states[ident]
        return f'<p class="status">{e(s["status"])} · {s["passed_gates"]}/{s["total_gates"]} acceptance gates met</p>'
    def cards(items):
        return '<div class="cards">'+''.join(f'<article><p class="label">{e(m["level"])}</p><h2><a href="{m["id"]}.html">{e(m["title"])}</a></h2>{badge(m["id"])}<p>{e(m["goal"])}</p><p>{len(states[m["id"]]["supporting_records"])} associated records; evidence count is not a completion percentage.</p></article>' for m in ordered(items))+'</div>'
    def evidence_list(ident):
        items=sorted(states[ident]['supporting_records'],key=lambda n:(classifications[n]['kind'],nodes[n]['title'],n))
        if not items:return '<p>No supporting record has been associated yet.</p>'
        return '<ul>'+''.join(f'<li><a href="{stage(n)}">{e(nodes[n]["title"])}</a> — {e(classifications[n]["kind"])}; {e(nodes[n]["status"])} {e(nodes[n]["evidence_kind"])}. {e(classifications[n]["rationale"])}</li>' for n in items)+'</ul>'
    def views(m):
        if not m.get('views'):return ''
        body='<h2>Visual references and detailed reports</h2>'
        for view in m['views']:
            url=e(relative(view['path']),quote=True)
            if view['kind']=='image':body+=f'<figure><a href="{url}"><img src="{url}" alt="{e(view["label"],quote=True)}" style="max-width:100%;height:auto" loading="lazy"></a><figcaption>{e(view["description"])}</figcaption></figure>'
            else:body+=f'<p><a href="{url}">{e(view["label"])}</a> — {e(view["description"])}</p>'
        return body
    root=next(m for m in milestones.values() if m['parent'] is None)
    overview=f'<p class="label">Finished-product target</p><h1>{e(root["title"])}</h1><p>{e(root["goal"])}</p>{badge(root["id"])}<p class="note">A completed experiment is evidence about its stated scope. A system is complete only when its acceptance gates and child milestones are complete. Current readiness is derived from the declared evidence requirements.</p><p><a href="{root["id"]}.html">Product acceptance criteria</a> · <a href="graph.html">Milestone and evidence graph</a> · <a href="evidence.html">Classified evidence index</a></p><h2>Systems</h2>'
    overview+=cards(m for m in milestones.values() if m['level']=='system')
    pages={'index.html':frame('Systems and product milestones',overview)}
    for m in milestones.values():
        ident=m['id'];parent=milestones.get(m['parent'])
        body=f'<p class="label">{e(m["level"])} milestone</p><h1>{e(m["title"])}</h1><p>{e(m["goal"])}</p>{badge(ident)}'
        if parent:body+=f'<p>Part of <a href="{parent["id"]}.html">{e(parent["title"])}</a>.</p>'
        body+='<h2>Acceptance and remaining work</h2><table><thead><tr><th>Criterion</th><th>Required evidence</th><th>Verdict and rationale</th></tr></thead><tbody>'
        for g in m['acceptance']:
            links=' · '.join(f'<a href="{stage(n)}">{e(nodes[n]["title"])}</a>' for n in g['evidence']) or 'No acceptance evidence assigned'
            body+=f'<tr><td>{e(g["criterion"])}</td><td>{e(g["minimum_evidence"])}<br>{links}</td><td><strong>{e(g["verdict"])}</strong><br>{e(g["rationale"])}</td></tr>'
        body+='</tbody></table>'
        children=[milestones[c] for c in states[ident]['children']]
        if children:body+='<h2>Contributing milestones</h2>'+cards(children)
        body+=views(m)+'<h2>Supporting research and evidence</h2><p>Association identifies relevant work; acceptance evidence is assigned explicitly above.</p>'+evidence_list(ident)
        pages[ident+'.html']=frame(m['title'],body)
    evidence='<h1>Engineering evidence by system</h1><p>Records retain their original status, tool versions, artifacts and notebook URLs. References and breadcrumbs support understanding; they do not independently verify system acceptance.</p>'
    for m in ordered(milestones.values()):
        evidence+=f'<section id="{m["id"]}"><h2><a href="{m["id"]}.html">{e(m["title"])}</a></h2>'+evidence_list(m['id'])+'</section>'
    pages['evidence.html']=frame('Classified engineering evidence',evidence)
    # Targets point upward toward their containing milestone; historical edges are exported separately.
    systems=ordered(m for m in milestones.values() if m['level']=='system')
    width=max(760,len(systems)*300);positions={root['id']:(width/2-130,20)}
    for i,m in enumerate(systems):
        positions[m['id']]=(i*300+20,160)
        for j,child in enumerate(ordered(x for x in milestones.values() if x['parent']==m['id'])):positions[child['id']]=(i*300+20,300+j*115)
    height=max(y for x,y in positions.values())+120
    svg=f'<div class="graph"><svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" role="img" aria-labelledby="graph-title graph-desc"><title id="graph-title">Product, system and subsystem milestone hierarchy</title><desc id="graph-desc">Arrows point from a contributing milestone to its containing target. Supporting research is listed below, with complete support edges in graph data.</desc><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0L0,6L8,3Z" fill="#47634f"/></marker></defs>'
    for m in milestones.values():
        if m['parent']:
            x,y=positions[m['id']];px,py=positions[m['parent']]
            svg+=f'<path d="M{x+130},{y} C{x+130},{y-30} {px+130},{py+120} {px+130},{py+85}" fill="none" stroke="#47634f" marker-end="url(#arrow)"/>'
    for m in milestones.values():
        x,y=positions[m['id']];color='#dfeedd' if states[m['id']]['status']=='complete' else '#f2f1e8'
        svg+=f'<a href="{m["id"]}.html"><rect x="{x}" y="{y}" width="260" height="85" fill="{color}" stroke="#47634f" rx="5"/>'
        for j,line in enumerate(textwrap.wrap(m['title'],30)[:2]):svg+=f'<text x="{x+10}" y="{y+22+j*18}" font-size="13">{e(line)}</text>'
        svg+=f'<text x="{x+10}" y="{y+68}" font-size="12">{e(m["level"])} · {states[m["id"]]["status"]}</text></a>'
    svg+='</svg></div>'
    body='<h1>Milestones and supporting evidence</h1><p>Read from the finished-product target into its systems and subsystems. Arrows point toward the larger outcome. <a href="'+history+'">Chronological research history</a> remains a separate view.</p>'+svg+'<h2>Evidence feeding each target</h2>'
    for m in ordered(milestones.values()):body+=f'<details><summary>{e(m["title"])} · {len(states[m["id"]]["supporting_records"])} associated records</summary>'+badge(m['id'])+evidence_list(m['id'])+'</details>'
    pages['graph.html']=frame('Milestone and evidence graph',body)
    graph={'schema_version':1,'milestones':hierarchy['milestones'],'classified_nodes':[dict(n,classification=classifications[n['id']]) for n in registry['nodes']],
           'readiness':states,'hierarchy_edges':[{'from':m['id'],'to':m['parent'],'relation':'part_of'} for m in milestones.values() if m['parent']],
           'support_edges':[{'from':n,'to':m,'relation':'supports','rationale':c['rationale']} for n,c in classifications.items() for m in c['milestones']],
           'chronology_edges':registry['edges']}
    pages['graph.json']=json.dumps(graph,indent=2,sort_keys=True)+'\n'
    return {p:text.encode() for p,text in pages.items()}
