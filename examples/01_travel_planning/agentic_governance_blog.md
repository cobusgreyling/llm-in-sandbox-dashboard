# Agentic Governance with Bounded Autonomy In Practice by OpenAI

Governance and autonomy are often positioned as opposing forces.

![Agent Governance Architecture](images/ag1.png)

## In Short

I continuously look at cookbooks from OpenAI, Anthropic, LangChain and others, putting what they publish into practice, or prototypes at least.

This cookbook from OpenAI presents an agentic workflow with a triage agent routing to specialists, with pre-flight and post-flight guardrails. Granted, architecturally, that's familiar territory.

What makes it worth paying attention to is the governance layer. Not the guardrails themselves...guardrails are table stakes. It's that governance is codified as installable packages, enforced automatically and traced for audit.

Maybe most agent projects don't die because the agent doesn't work. They die because they can't get past legal and compliance. This cookbook solves for that.

The Governance Trace alone (as I show in the demo UI), is a full decision audit trail attached to every query. This changes the conversation with stakeholders from can we trust this to here's the proof.

The goal is to build scaffolding that lets you move fast because you're safe, not despite being safe.

[OpenAI Agentic Governance Cookbook](https://developers.openai.com/cookbook/examples/partners/agentic_governance_guide/agentic_governance_cookbook)

## More Detail

Governance slows agents down. That's the assumption I guess.

OpenAI's Agentic Governance Cookbook argues the opposite...codified governance actually speeds up delivery.

Having written extensively about bounded autonomy, this cookbook caught my attention. It's a concrete, code-level implementation of what bounded autonomy looks like when you ship it.

Every enterprise team shipping agents faces the same tension...move fast or move safely. OpenAI's Agentic Governance Cookbook shows you don't have to choose. It provides a production-ready blueprint where governance policies are codified, versioned, and enforced automatically - as pip-installable packages. No manual review bottlenecks. No compliance afterthoughts.

Governance becomes infrastructure, not friction.

Governance should accelerate delivery, not constrain topology.

## Architecture

![Agent Flow](images/ag4.png)

A Private Equity firm assistant. One triage agent -> PEConcierge -> routes to three specialists:

- **Deal Screening** -> searches the pipeline, writes deal memos
- **Portfolio Management** -> pulls company KPIs and metrics
- **Investor Relations** -> drafts LP updates and fund reports

Each specialist gets a name, model, handoff description, and behavioural instructions. The triage agent reads the query, matches it against specialist descriptions and delegates.

```
User Query → Triage Agent
  → Match to specialist
  → Specialist calls tools
  → Response back to user
```

Three tools: `search_deal_database`, `get_portfolio_metrics`, `create_deal_memo`. The model picks which tool to call and with what parameters. The application executes. The model never touches the logic directly.

## Three Layers of Governance

![Governance Architecture Detail](images/ag2.png)

**Layer 1: Agent-level guardrails.**
Each agent has an `InputGuardrail` that validates queries before processing. Irrelevant query? Blocked before it hits the LLM. Raises `InputGuardrailTripwireTriggered`.

**Layer 2: Centralised policy.**
A `GuardrailsOpenAI` wrapper enforces policy on every API call. Three stages...`pre_flight` validates the request, `input` blocks PII and jailbreaks, `output` redacts sensitive data.

**Layer 3: Policy as a pip package.**
This is the practical bit. Governance policies ship as an installable Python package:

```
pe-policies/
├── pe_policies/
│   ├── __init__.py
│   └── config.json
├── pyproject.toml
└── POLICY.md
```

`pip install` from your org's repo. Updates propagate through dependency management. Policies are versioned, auditable, and travel with the code.

Available guardrails: PII detection, jailbreak prevention, prompt injection, hallucination detection, off-topic filtering, keyword blocking, NSFW, competitor mentions, secret key detection, URL filtering.

## Observability Without Data Leakage

Production agents need audit trails. Regulated industries need data sovereignty. Both must coexist.

The `trace()` context manager groups all operations. LLM calls, tool executions, handoffs, guardrail checks under one trace ID. For Zero Data Retention compliance, two options: disable tracing entirely via `RunConfig(tracing_disabled=True)`, or implement custom trace processors that route spans to internal infrastructure before storage.

Most agent architecture discussions skip this. The cookbook doesn't.

## Demo UI

![Demo Application with Governance Trace](images/ag3.png)

## Still a Supervisor Pattern

This is a supervisor-triage pattern. A central agent evaluates and routes to predefined specialists. I've written about the three agent architectures that have emerged, monolithic agents, agentic workflows and LLM skills. This cookbook is squarely agentic workflows. Structured. Predictable. Constrained to predefined routes.

The triage agent routes to three specialists.

## Bounded Autonomy

What the cookbook does well is demonstrate bounded autonomy at the governance level. Agents reason freely, select tools, generate responses...within defined boundaries...

- **Input boundaries** -> guardrails filter what enters
- **Output boundaries** -> redaction controls what leaves
- **Domain boundaries** -> specialist instructions constrain scope
- **Routing boundaries** -> the triage agent controls flow

The workflow is the bounded autonomy. It's the guiding circuitry, with agency constrained to the pre-defined circuit.

This is exactly where developers are heading. Tightly bounded autonomy over fully autonomous systems.

## In Closing

The governance-as-code approach here, pip-installable policies, centralized enforcement, ZDR-compliant tracing, is genuinely production-ready.

But the agent topology is conventional. The strongest architecture would combine this governance scaffolding with a universal agent core. One that reasons freely within policy boundaries, rather than being limited to predefined routing paths.

---

*Chief Evangelist @ Kore.ai | I'm passionate about exploring the intersection of AI and language. Language Models, AI Agents, Agentic Apps, Dev Frameworks & Data-Driven Tools shaping tomorrow.*
