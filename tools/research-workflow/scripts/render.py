"""Deterministic, offline HTML and directed graph rendering."""
import html
import json
from pathlib import Path
import re
import shutil
import textwrap
from urllib.parse import urlsplit

from model import LINK, heading_slug, notebook_links, raw_url, source_url, within, write_json

STYLE = '''body{font:17px/1.6 system-ui,sans-serif;color:#1b2936;background:#fafbf9;
max-width:1120px;margin:auto;padding:24px}a{color:#155b88}nav{display:flex;gap:24px;
flex-wrap:wrap;border-bottom:1px solid #ccd5d7;padding-bottom:16px}h1{line-height:1.2}
table{border-collapse:collapse;width:100%;margin:20px 0}td,th{padding:10px;text-align:left;
border:1px solid #ccd5d7;vertical-align:top}pre{white-space:pre-wrap;background:#eef2f1;
padding:16px;overflow-wrap:anywhere}svg{max-width:none}svg text{font:14px system-ui}
.graph{overflow:auto;border:1px solid #ccd5d7}small{color:#455561}.notice{border-left:4px
solid #af6a16;padding:12px;background:#fff4dc}code{overflow-wrap:anywhere}
figure{margin:24px 0;padding:16px;border:1px solid #ccd5d7;background:white}
figure img{display:block;max-width:100%;height:auto;margin:auto}figcaption{margin-top:12px}
.planned-diagram{max-width:100%;height:auto}'''


def e(value):
    return html.escape(str(value), quote=True)


def page(title, body, prefix=''):
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><style>{STYLE}</style></head><body>
<nav aria-label="Research navigation"><a href="{prefix}index.html">Research index</a>
<a href="{prefix}graph.html">Directed research graph</a><a href="{prefix}graph.json">Registry JSON</a></nav>
<main><h1>{e(title)}</h1>{body}</main><footer><p>Generated from the versioned research registry.
Simulation evidence describes a model; bench and field evidence are labeled separately.</p></footer></body></html>\n'''


def table(headers, rows):
    return '<table><thead><tr>' + ''.join(f'<th scope="col">{e(h)}</th>' for h in headers) + \
        '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{v}</td>' for v in row) +
        '</tr>' for row in rows) + '</tbody></table>'


def markdown(text, links):
    """Small safe notebook subset: headings, paragraphs, fenced code and links.

    Raw HTML is escaped. Tables/lists remain readable preformatted text.
    """
    def inline(line):
        result, offset = '', 0
        for match in LINK.finditer(line):
            result += e(line[offset:match.start()])
            label = line[match.start():match.end()].split('](')[0].lstrip('![')
            href = match.group(1)
            target = links.get(href, href)
            if line[match.start()] == '!':
                result += f'<img src="{e(target)}" alt="{e(label)}" style="max-width:100%">'
            else:
                result += f'<a href="{e(target)}">{e(label)}</a>'
            offset = match.end()
        return result + e(line[offset:])
    out, fenced, block = [], False, []
    for line in text.splitlines():
        if line.startswith('```'):
            if fenced:
                out.append('<pre><code>' + e('\n'.join(block)) + '</code></pre>')
                block = []
            fenced = not fenced
        elif fenced:
            block.append(line)
        elif line.startswith('#') and re.match(r'^#{1,6} ', line):
            level = len(line) - len(line.lstrip('#'))
            title = line[level:].strip()
            anchor = heading_slug(title)
            out.append(f'<h{level} id="{e(anchor)}">{inline(title)}</h{level}>')
        elif line.strip():
            out.append('<p>' + inline(line) + '</p>')
    if fenced:
        out.append('<pre><code>' + e('\n'.join(block)) + '</code></pre>')
    return '\n'.join(out)


def context_diagram(node, predecessors, planned):
    prerequisite = '; '.join(n['title'] for n in predecessors) or 'No prerequisite registered'
    title = 'Planned experiment diagram' if planned else 'Documentation context diagram'
    final_label = 'Planned next action' if planned else 'Recorded documentation outcome'
    final_value = node['next_steps'] if planned else node['outcome']
    boxes = [('Prerequisite evidence', prerequisite), ('Research question', node['question']),
             (final_label, final_value)]
    body = f'<figure><svg class="planned-diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 200" role="img" aria-label="{title}">'
    body += f'<desc>{e(prerequisite)} → {e(node["question"])} → {e(final_value)}</desc>'
    for i, (label, content) in enumerate(boxes):
        x = 10 + i * 300
        body += f'<rect x="{x}" y="15" width="270" height="170" rx="4" fill="#edf3f4" stroke="#426579"/>'
        body += f'<text x="{x+15}" y="45" font-weight="bold">{label}</text>'
        lines = textwrap.wrap(content, width=30, max_lines=5, placeholder='…')
        for row, line in enumerate(lines):
            body += f'<text x="{x+15}" y="{75+row*21}">{e(line)}</text>'
        if i < 2:
            body += f'<text x="{x+275}" y="100">→</text>'
    boundary = ('No execution or measured results.' if planned else
                'Context and lineage only; no experiment result evidence.')
    body += f'</svg><figcaption>{title}. {boundary} '
    body += f'Question: {e(node["question"])}. {e(final_label)}: {e(final_value)}. '
    body += 'Prerequisite evidence: ' + (', '.join(f'<a href="{e(n["id"])}.html">{e(n["title"])}</a>' for n in predecessors) or 'none registered')
    if planned:
        body += '. See the notebook for the proposed procedure and acceptance criteria'
    return body + '.</figcaption></figure>'


def visual_section(node, artifact_urls, predecessors):
    body = '<h2>Visual evidence</h2>'
    planned = node['status'] == 'planned' or node['evidence_kind'] == 'planned'
    visuals = node.get('visuals', [])
    if planned and not visuals:
        return body + context_diagram(node, predecessors, planned=True)
    if not visuals:
        if node['evidence_kind'] == 'documentation' and node['status'] in ('completed', 'failed', 'superseded'):
            body += context_diagram(node, predecessors, planned=False)
            return body + '<p class="notice">No result figure or screenshot recorded. This documentation context diagram does not fill those evidence gaps.</p>'
        return body + '<p class="notice">No visual evidence recorded. Historical coverage gap; no screenshot or result is inferred.</p>'
    for visual in visuals:
        artifact = next(a for a in node['artifacts'] if a['path'] == visual['artifact'])
        image = raw_url(artifact) if 'repository' in artifact else artifact_urls[artifact['path']]
        label = 'Planned diagram; no execution or measured results' if planned else visual['kind'].capitalize()
        body += f'<figure><a href="{e(image)}"><img src="{e(image)}" alt="{e(visual["alt"])}" loading="lazy"></a>'
        body += f'<figcaption><strong>{e(label)}.</strong> {e(visual["caption"])} '
        body += f'<a href="{e(image)}">Full-size image</a> · SHA-256 <code>{e(artifact["sha256"])}</code>'
        for path in visual.get('raw_artifacts', []):
            body += f' · <a href="{e(artifact_urls[path])}">Raw evidence: {e(path)}</a>'
        if visual['kind'] == 'screenshot':
            capture = visual['capture']
            tool = capture['tool']
            version = tool.get('version') or ('Unexposed: ' + tool['unknown_reason'])
            body += f'<p>Capture provenance: <a href="{e(source_url(capture["source"]))}">{e(capture["source"]["path"])}</a>'
            body += f' · source commit <code>{e(capture["source"]["commit"])}</code>'
            body += f' · captured {e(capture["captured_at"])} · {e(tool["name"])} {e(version)}'
            body += f' · method: {e(capture["method"])}. {e(capture["context"])}</p>'
        body += '</figcaption></figure>'
    return body


def stage_page(root, node, registry, output):
    by_id = {n['id']: n for n in registry['nodes']}
    notebooks = {within(root, n['notebook']): n['id'] for n in registry['nodes']}
    notebook = within(root, node['notebook'])
    links = {}
    for href, target in notebook_links(root, notebook):
        parsed = urlsplit(href)
        suffix = ('#' + parsed.fragment) if parsed.fragment else ''
        if target in notebooks:
            links[href] = notebooks[target] + '.html' + suffix
        else:
            relative = target.relative_to(root)
            destination = output / 'sources' / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(target, destination)
            links[href] = '../sources/' + relative.as_posix() + suffix
    body = '<p class="notice">' + e(node['evidence_kind']) + ' · ' + e(node['status']) + '</p>'
    body += table(['Stage fact', 'Recorded value'], [(e(k), e(node[k])) for k in
                  ('id', 'stage', 'created_at', 'updated_at', 'question', 'outcome', 'metadata_notes')])
    body += '<h2>Software and versions</h2>'
    body += table(['Tool', 'Version at this stage', 'Role', 'Evidence'],
                  [(e(s['name']), e(s.get('version') or 'Unknown'), e(s['role']),
                    e(s['evidence']) + ' ' + e(s.get('unknown_reason', ''))) for s in node['software']])
    if not node['software']:
        body += '<p>No executed toolchain recorded. ' + e(node['metadata_notes']) + '</p>'
    body += '<h2>Parts and manuals</h2>'
    body += table(['Part', 'Revision', 'Product', 'Manual'], [(e(p['name']), e(p['revision']),
                  f'<a href="{e(p["product_url"])}">Manufacturer/product</a>',
                  f'<a href="{e(p["manual_url"])}">Manual</a>') for p in node['parts']])
    if not node['parts']:
        body += '<p>No stage-specific parts recorded. ' + e(node['metadata_notes']) + '</p>'
    body += '<h2>Pinned source snapshots</h2><ul>'
    for source in node['sources']:
        url = source_url(source)
        body += f'<li><a href="{e(url)}">{e(source["path"])}</a> · <code>{e(source["commit"])}</code></li>'
    body += '</ul><h2>Artifacts and input/result hashes</h2><ul>'
    artifact_urls = {}
    for artifact in node['artifacts']:
        if 'repository' in artifact:
            url = source_url(artifact)
        else:
            relative = within(root, artifact['path']).relative_to(root)
            destination = output / 'sources' / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(within(root, artifact['path']), destination)
            url = '../sources/' + relative.as_posix()
        artifact_urls[artifact['path']] = url
        body += f'<li><a href="{e(url)}">{e(artifact["description"])}</a> '
        body += f'· SHA-256 <code>{e(artifact["sha256"])}</code></li>'
    predecessors = [by_id[edge['from']] for edge in registry['edges'] if edge['to'] == node['id']]
    body += '</ul>' + visual_section(node, artifact_urls, predecessors)
    body += '<h2>Related reports and views</h2><ul>'
    for link in node.get('links', []):
        body += f'<li><a href="{e(link["url"])}">{e(link["label"])}</a></li>'
    body += '</ul><h2>Research lineage</h2><ul>'
    for edge in registry['edges']:
        if node['id'] in (edge['from'], edge['to']):
            other = edge['from'] if edge['to'] == node['id'] else edge['to']
            direction = 'Earlier' if edge['to'] == node['id'] else 'Later'
            body += f'<li>{direction}: <a href="{e(other)}.html">{e(by_id[other]["title"])}</a> '
            body += f'({e(edge["relation"])}) — {e(edge["rationale"])}</li>'
    body += '</ul><h2>Experimental notebook</h2>'
    body += markdown(notebook.read_text(encoding='utf-8'), links)
    body += '<h2>Recorded next action</h2><p>' + e(node['next_steps']) + '</p>'
    return page(node['title'], body, '../')


def graph_svg(nodes, edges):
    positions = {n['id']: (30, 35 + i * 115) for i, n in enumerate(nodes)}
    height = max(160, len(nodes) * 115 + 30)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="graph-title graph-desc" width="950" height="{height}">'
    svg += '<title id="graph-title">Research progression</title><desc id="graph-desc">Arrows point from earlier research to later research. Equivalent links follow in the table.</desc>'
    svg += '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L0,6 L8,3 Z" fill="#426579"/></marker></defs>'
    for i, edge in enumerate(edges):
        x, y = positions[edge['from']]
        _, target_y = positions[edge['to']]
        bend = 590 + (i % 7) * 40
        svg += f'<path d="M {x+500} {y+30} C {bend} {y+30}, {bend} {target_y+30}, {x+500} {target_y+30}" fill="none" stroke="#426579" marker-end="url(#arrow)"/>'
        svg += f'<text x="{bend-40}" y="{(y+target_y)//2+30}">{e(edge["relation"])}</text>'
    for node in nodes:
        x, y = positions[node['id']]
        svg += f'<a href="stages/{e(node["id"])}.html"><rect x="{x}" y="{y}" width="500" height="80" rx="5" fill="#edf3f4" stroke="#426579"/>'
        svg += f'<text x="{x+15}" y="{y+25}">{e(node["title"][:58])}</text>'
        svg += f'<text x="{x+15}" y="{y+52}">{e(node["stage"])} · {e(node["status"])} · {e(node["created_at"][:10])}</text></a>'
    return svg + '</svg>'


def build(root, project, registry, nodes):
    output = within(root, project['output'])
    # Only replace a directory previously owned by this generator.
    marker = output / '.research-generated'
    if output.exists() and (not marker.is_file() or marker.is_symlink()):
        raise ValueError('output exists without generator ownership marker; choose an empty output path')
    if output.exists():
        shutil.rmtree(output)
    output.joinpath('stages').mkdir(parents=True)
    marker.write_text('research-workflow schema 1\n', encoding='utf-8')
    output.joinpath('.nojekyll').touch()
    rows = [(f'<a href="stages/{e(n["id"])}.html">{e(n["title"])}</a>',
             e(n['stage']), e(n['status']), e(n['evidence_kind']), e(n['created_at'][:10])) for n in nodes]
    body = '<p>Every registered notebook appears here and in the directed graph. Unknown metadata remains visible on planned work.</p>'
    body += table(['Research stage', 'Stage', 'Status', 'Evidence', 'Created'], rows)
    output.joinpath('index.html').write_text(page(project['name'], body), encoding='utf-8')
    edge_rows = [(f'<a href="stages/{e(edge["from"])}.html">{e(edge["from"])}</a>', e(edge['relation']),
                  f'<a href="stages/{e(edge["to"])}.html">{e(edge["to"])}</a>', e(edge['rationale'])) for edge in registry['edges']]
    graph = '<p>Direction: earlier work → later work. Dates show creation, not proof of completion.</p>'
    graph += '<div class="graph">' + graph_svg(nodes, registry['edges']) + '</div>'
    graph += table(['Earlier work', 'Relationship', 'Later work', 'Reason'], edge_rows)
    output.joinpath('graph.html').write_text(page('Directed research history', graph), encoding='utf-8')
    write_json(output / 'graph.json', registry)
    # Mermaid identifiers are generated separately from user-controlled labels.
    aliases = {n['id']: f'n{i}' for i, n in enumerate(nodes)}
    mermaid = ['flowchart TD']
    mermaid += [f'  {aliases[n["id"]]}["{n["id"]}"]' for n in nodes]
    mermaid += [f'  {aliases[edge["from"]]} -->|{edge["relation"]}| {aliases[edge["to"]]}' for edge in registry['edges']]
    output.joinpath('graph.mmd').write_text('\n'.join(mermaid) + '\n', encoding='utf-8')
    for node in nodes:
        output.joinpath('stages', node['id'] + '.html').write_text(stage_page(root, node, registry, output), encoding='utf-8')
    return output
