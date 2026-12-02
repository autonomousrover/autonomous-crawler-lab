# Custom Codex agents

These are standalone Codex TOML definitions, not Claude agent Markdown files.
Plugin installation exposes the skills. To register these roles in a project:

```sh
python3 /path/to/plugins/research-workflow/scripts/research.py --root /path/to/project install-agents
```

This copies six files into that project's `.codex/agents/`. Existing filenames
cause a refusal before any copies. Inspect and merge upgrades manually. Restart
or open a new Codex session as required by the client. Agents inherit the parent
model, tools and permissions; their instructions are not separate sandboxes.

| Role | Owns |
| --- | --- |
| `research_coordinator` | Stage plan, task boundaries, integration and handoffs |
| `experiment_recorder` | Notebook, environment, raw evidence and proposed registry patch |
| `experiment_visual_recorder` | Figures, actual screenshots, capture provenance and proposed visual metadata |
| `research_graph_curator` | IDs, edge semantics, DAG/coverage checks and proposed patch |
| `research_pages_curator` | Engineering references, interactive views, software table, archived showcase/site navigation and link review |
| `research_evidence_auditor` | Read-only provenance and scientific-claim review |

Use one writer for the shared registry/event ledger and publication. Independent
read-only evidence audits can run concurrently when delegation is requested.
These definitions do not run on a schedule. For clients without custom agent
support, the skills remain usable by the main agent; read the matching role file
as task guidance. See [Codex custom agents](https://developers.openai.com/codex/subagents/).
