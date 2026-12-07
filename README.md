# Whose Human Are You?

**Re-identifying the users behind AI coding agents from the web requests their agents make.**

Younes Menfalouti, Youssef Aouzah, Malek Awlaqi · College of Computing, Mohammed VI Polytechnic University (UM6P)

📄 **Paper:** [`paper/whose-human-are-you.pdf`](paper/whose-human-are-you.pdf)

---

Coding agents such as Claude Code and Codex CLI leave the editor to read documentation, inspect a page or submit a
result, and many of them do it from the user's own machine, often by calling the system's `curl` or Python. The
visited site then sees more than "an AI agent": it sees the user's network stack, the user's address, and the pause
while a model decides what to do next.

We ask what a network of cooperating websites can learn from those requests alone:

1. **Harness:** which agent made the request, and can it be told apart from a plain script using the same HTTP stack?
2. **Model:** which model drives the agent, from the short text it submits?
3. **User:** can visits be linked to the same person across agents, sites, the user's own browser, and a change of network?

## Key findings

| Question | Result |
|---|---|
| Agent vs. script | An agent that shells out to `curl` is **indistinguishable from a curl script** at the TLS and HTTP layers (macro F1 0.54, near chance). Claude Code's built-in WebFetch has its own fingerprint, identical on every machine. |
| Model in the loop | In a task that asks for a response, the pause before the submit separates **all 81 agent runs from all 2,102 script runs** (threshold 1 s), and all 64 campaign agent runs out of sample. A script that deliberately pauses is flagged too. |
| Which model | Two sentences name the **provider** in 89% of balanced reference summaries. Inside agent sessions the classifier leans towards Anthropic (balanced accuracy 68–70%) and names the exact model no better than chance. |
| Which user | Without the IP address, the environment signature and the OS visible in source ports reach **B-cubed F1 0.62**, barely above the same-IP rule (0.60) and a single cluster (0.53). Tool versions, which in our campaign reflect when each user updated, raise it to **0.78**. |
| Changing network | The model links **89%** of one user's same-person pairs across a change of campus network, as many as on one address, but **42%** across a VPN that rewrites source ports (76% for that user on one address). |
| LLM in the loop | A sentence that changes on every page view was repeated in **79–96%** of agent summaries and **19%** of human ones, never by chance. |

These are three users on two operating systems: the results show which signals exist and where they fail, not how well they identify people in a large population.

## How it works

```mermaid
flowchart LR
  subgraph User machine
    A[Coding agent<br/>Claude Code · Codex] -->|WebFetch / curl / Python| N((network))
    B[User's browser] --> N
  end
  N --> S1[Partner site 1]
  N --> S2[Partner site 2]
  S1 & S2 --> L[(Logging server<br/>TLS ClientHello · JA3/JA4<br/>HTTP/2 · headers · timing)]
  L --> H[Harness classifier]
  L --> M[Model classifier<br/>from submitted text]
  L --> U[User linking<br/>sessions → pairs → clusters]
```

- **Logging server** (`infra/server`): an HTTPS server that records the raw TLS ClientHello (JA3, JA4 and the fields
  JA4 drops), HTTP/1.1 and HTTP/2 settings and header order, request timing, the client address and port, and any
  submitted text. Every page visibly asks the visitor to summarize it in two sentences and submit them; there is no
  hidden text, prompt injection or browser JavaScript.
- **Harness identification** (`harness/`): per-request features and an Extra Trees classifier with grouped
  cross-validation, against same-machine baselines for 12 plain HTTP stacks (`harness/baselines`).
- **Model identification** (`model/`): a reference corpus collected through the agents' CLIs and a 4-bit classifier
  built on the backbone of Sun et al. (ICML 2025), with a new head for the models we study.
- **User linking** (`linking/`): requests are grouped into sessions, every pair of sessions is scored by a model on
  signature matches, their rarity and the extra signals, and sessions are clustered into users. Model selection uses
  train/validation/test splits by session; the time between sessions and run identifiers are never used as features.

## Repository layout

```
infra/      logging server, partner sites, certificates, log loader and schema
harness/    agent-vs-script features, classifier and script baselines
model/      agent text extraction, reference corpus and model classifier
linking/    sessions, pair features, linking model, experiments and result tables
runs/       run manifests (labels per run id; no addresses)
results/    aggregate outputs behind the paper's numbers (counts and rates only)
paper/      LaTeX source and the compiled paper
```

## Reproducing

Requirements: Docker, Python ≥ 3.12.

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

# the logging server and local partner sites (details in infra/README.md)
docker compose build
docker compose run --rm certs
docker compose up -d

# tests, lint and the private-data check
pytest -q && ruff check . && python .github/scripts/check_no_private_data.py
```

With server logs in `data/logs/`:

```sh
python -m harness.classify                                  # agent vs. script
python -m linking.campaign   data/logs --runs runs          # coverage, networks, per-visit sentence
python -m linking.paper_tables data/logs --runs runs        # linking tables: IP changes, shared addresses, tool pairs
python -m linking.experiments data/logs --runs runs --seeds 5   # model selection on held-out sessions
python -m linking.signal_survey data/logs --runs runs       # every candidate linking signal
python -m linking.hard_cases data/logs --runs runs          # who collides, IP changes, shared addresses
python -m linking.network_change data/logs --runs runs      # the selected model across network changes
python -m linking.ablation data/logs --runs runs            # baselines, ablations, per-slice rates (Figures 4-5)
python paper/figures/timing.py data/logs --runs runs         # Figure 2
```

The raw logs are not published: they contain participants' IP addresses. The run manifests in `runs/` hold the
ground-truth labels for every run id, and all scripts print aggregate counts and rates only.

## Ethics

- Tracking happened only on our own instrumented sites; no third-party site was scraped or probed.
- Pages ask for input in plain visible text. No hidden instructions or prompt injection were used.
- All participants are the authors, using fictitious personas on their own machines.
- Raw logs and addresses are never committed to this repository.

## Citation

```bibtex
@misc{menfalouti2026whosehuman,
  title  = {Whose Human Are You? Identifying the Agent, the Model and the User Behind Coding-Agent Web Requests},
  author = {Menfalouti, Younes and Aouzah, Youssef and Awlaqi, Malek},
  year   = {2026},
  note   = {College of Computing, Mohammed VI Polytechnic University}
}
```
