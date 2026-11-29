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
| Model in the loop | The pause before the submit separates **all 81 agent runs from all 2,102 script runs** (threshold 1 s); a timing model transfers across machines where TLS features do not. |
| Which model | Two sentences name the **provider** in 89% of reference summaries and 73% of summaries submitted in real agent sessions; the exact model within a provider is rarely recoverable. |
| Which user | Without the IP address, environment signatures, the OS visible through source ports, and tool versions link sessions to users with **B-cubed F1 0.78 vs. 0.60** for the IP alone, and link **89%** of one user's same-person pairs across a change of network, as many as on one address. |
| Limits | A consumer VPN passes the TLS/HTTP signature through unchanged but rewrites source ports: 45% of pairs linked across it, against 76% for the same user on one address. Claude Code's WebFetch looks the same for everyone. |
| LLM in the loop | A sentence that changes on every page view was repeated in **79–96%** of agent summaries and **19%** of human ones, never by chance. |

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
python paper/figures/timing.py data/logs --runs runs         # Figure 1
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
