# Environment signatures

`signatures.py` measures the 11-field, IP-free and timing-free environment signature declared in
`sessions.SIGNATURE_COLUMNS`. It reports per-column coverage and population shares without printing the values,
then exact composite stability for the same persona/machine and collisions between different personas/machines.
Tool pairs, cross-site pairs and cross-network pairs stay separate so a provider-fixed WebFetch signature is not
mistaken for a machine signature.

```sh
python -m linking.signatures <logs_dir> [--runs runs] [--all-labelled]
```

By default the report keeps only controlled user-linking run ids starting `a-t3-`, `b-t3-` or `c-t3-`;
`--all-labelled` restores the wider exploratory corpus. A cross-network pair means that both sessions have a
privately observed address and those addresses differ. The public network-kind labels remain a secondary split
because two campus networks can have different egress addresses.

The report prints counts, rates, tool names and public labels only. It never prints an address or a raw signature
value. `pairs.value_shares` supplies the same label-free population frequencies that the linking model uses for rarity weighting;
the linking model recomputes those shares from each cross-validation training fold.

## User linking

Three steps, each a small module:

- `sessions.py`: request logs → sessions. A session is one run id, split into the agent's requests and the browser's.
  On the user-linking VM every visit goes to `/r/<run_id>/`, so a browser request under an agent's run id is the user
  opening a link the agent relayed: it becomes its own session that shares the run id. Each session keeps the IP and
  its /24 or /64 prefix, the set of values it showed for each signature column (an agent that reads with WebFetch
  and submits with curl shows two JA4s), its tool sequence (`webfetch>curl`) and its timing.
- `pairs.py`: every pair of sessions, labelled same user or not, with comparison features in four groups: IP,
  relay token, schedule (time between the sessions), and the network trace (signature matches, tool sequence,
  timing). Slices for reporting: cross-agent, cross-site, agent–browser, IP changed, shared IP.
- `link.py`: two rules (same IP; every signature column matches), a logistic regression that outputs a same-user
  probability, cross-validated so no session is in both train and test, and connected-component clusters scored
  with ARI and B-cubed F1.

```sh
python -m linking.link <logs_dir> [--runs runs] [--include-baselines] [--threshold 0.5]
```

The model is scored on three feature sets: `all`, `no_ip` (does linking survive an IP change?) and
`network_only` (no IP, no relay token, no schedule).

Evaluation details:
- Cross-validation splits sessions into folds; the pairs between folds k and m are scored by a model trained only
  on pairs touching neither fold, so every pair gets a score from a model that saw neither of its sessions
  (needs at least 3 folds).
- Clusters use average linkage on 1 − score (`--threshold` is the mean score needed to merge two groups). The
  connected-components result is printed next to it: single linkage merges two users on one false link.
- `log_dt_start` measures our campaign schedule as much as the user; `network_only` leaves it out.

## Campaign coverage (`campaign.py`)

`python -m linking.campaign <logs_dir> [--runs runs]` compares every user-linking run in the manifests against the log (missing, fetched only, submitted; agent runs that
didn't submit are listed), counts distinct addresses and /24 or /64 prefixes per user, setting and network,
the IPv6 share and whether browser visits shared the agents' address (counts only, never an address), lists
each agent's tool sequences, and checks whether a submitted summary names the keyword of the
per-visit sentence its page carried (`visit_variant`).

## Model selection and the paper's linking results

```sh
python -m linking.experiments <logs_dir> --runs runs --seeds 5     # feature sets x model families, held-out test
python -m linking.signal_survey <logs_dir> --runs runs              # every candidate signal, same person vs. not
python -m linking.network_change <logs_dir> --runs runs             # selected model across address changes
python -m linking.ablation <logs_dir> --runs runs                   # baselines, ablations, per-slice rates
```

`experiments.py` splits sessions 60/20/20 into train, validation and test (stratified by user and setting, seeds
0-4), compares feature sets and model families at clustering thresholds 0.3-0.8, chooses once on the mean
validation B-cubed F1, and scores that choice on the test sets. The time between sessions is reported only as a
diagnostic. `ablation.py` takes the selected configuration and removes the source-port and tool-version signals,
adds the same-IP rule and two trivial clusterings, and reports the share of held-out same-person pairs linked
across agents, sites, agent and browser, and the boundary of each user's second network. Their outputs are in
`results/`.

## Hard cases (`hard_cases.py`)

```sh
python -m linking.hard_cases <logs_dir> [--runs runs] [--threshold 0.5]
```

It reuses the linking model's sessions, pairs and cross-validated scores, and reports four tables on user-linking runs only
(`--all-runs` for every labelled run). Each one compares the IP rule with the linking model on the network trace alone
(`trace`) and on the trace plus the address (`trace_ip`); like `linking.paper_tables`, it never uses the time
between sessions or the run id, which measure our schedule:

- **IP change** (setting 4): pairs of one user's sessions whose IPs differ, by the two networks' labels
  (`home / vpn`, `home / mobile`, ...). For each: recall, and how often the /24 or /64 prefix still matched.
- **Shared IP** (colleagues behind one campus NAT): pairs of different users behind one IP, by tool pair, with the false-link rate. The IP
  rule links all of them by construction.
- **Identical setups:** pairs of different users whose sessions have the same values on every signature column.
  Two empty columns count as equal here (WebFetch sends no HTTP/2 and no UA version), unlike the linking model's `same_<column>`
  features, which need a shared value.
- **Anonymity:** for each session, how many other users have a session with its exact signature. The table gives
  the share of sessions with a signature unique to their user.

Every pair is scored out of sample (the linking model's cross-validation, at least 3 folds); `n_scored_*` gives the counts.
