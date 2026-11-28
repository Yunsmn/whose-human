# Hypotheses

Record each finished experiment here before starting the next one (template in AGENTS.md).

## H1: Requests from different agents on the same machine share the IP and an environment signature (runtime and TLS stack versions).
Status: supported for the IP on the VM (every member's agents shared one address per setting); for the environment signature only between agents that use the same system tool (see "Campaign results").

Date: 2026-11-18
Run ids: c-user-curl-001 (site2), compared with the 7 natural headless Claude Code runs that used curl (c-claude-h-001, c-claude-sh-site{1,2}-00{1,2,3}; site1 and site2) and c-codex-h-001 (site1). The directed curl session in c-claude-i-001 is not used, as in the harness entry.
Setup: C typed curl by hand on site2 (the user's own traffic); the agents used curl on their own, all on the same Linux machine.
Result: the user's own curl and every agent curl request have the same JA4, JA3, HTTP/2 fingerprint, ALPN, HTTP version, User-Agent (`curl/8.23.0`, OpenSSL 4.1) and Accept. All 7 Claude Code GET requests also matched the user's header order exactly. Of the 6 Claude Code POST submits, 1 matched exactly and 5 differed only in the body format (`multipart/form-data`, the curl command Claude wrote); Codex's POST added a `Cookie` header. The site does not change the signature. Timing from the page to the first submit: user 136.3 s; the 6 Claude Code runs that used only curl 3.1 to 3.6 s; Codex 5.2 s.
Conclusion: supported for agents that shell out: when an agent uses the system curl it carries the same environment signature as the user's own curl, across agents and sites. How identifying that is depends on how rare the build is; a rolling-release curl/OpenSSL pair is narrower than stock Windows curl. Inconclusive for agents with their own client (WebFetch). Based on one user run.
Next: 3c combines this signature with IP and timing; test whether it survives an IP change (H2).

## 3b campaign snapshot: exact environment-signature stability and collisions
Status: preliminary (only runs whose manifests are merged on public `main`; setting 5 is not collected)

Date: 2026-11-26
Run ids: the 57 controlled Track 3 sessions whose `a-t3-`, `b-t3-` or `c-t3-` manifests are on public `main`, found in the private `vm-20261125.jsonl` and 2,590-row `vm-20261126.jsonl` snapshot: 12 A, 21 B and 24 C sessions. The earlier 122-session calculation mixed Track 1/local runs into the campaign and is superseded by this entry.
Setup: `python -m linking.signatures data/logs --runs runs`. The declared environment signature is the 11 IP-free and timing-free fields in `sessions.SIGNATURE_COLUMNS`; a session keeps every value it showed for each field. The default report now filters to controlled Track 3 run ids. We compared all 1,596 unordered session pairs: 552 same-person/same-machine pairs and 1,044 different-person/different-machine pairs. An exact match means the two sessions have equal value sets in all 11 fields. Address changes are computed privately from observed addresses, not from the public network-kind label; the report prints no address or raw signature value.
Result:
- Seven fields were present in all 57 sessions. HTTP/2 covered 24/57 (42.1%), User-Agent version 25/57 (43.9%), Accept-Encoding 44/57 (77.2%) and Accept 48/57 (84.2%). Individual columns had 2 to 23 population values; largest shares ranged from 28.1% to 77.2%.
- Exact signatures matched 58/552 same-person pairs (10.5%) and 36/1,044 different-person pairs (3.4%). Every different-person collision was WebFetch against WebFetch: 36/36 (100%); all other different-person tool pairs had zero exact collisions.
- Curl against curl matched 13/19 same-person pairs (68.4%), including 9/12 cross-site pairs (75.0%), versus 0/47 different-person curl pairs. WebFetch against WebFetch matched 30/30 same-person and 36/36 different-person pairs (both 100%): it identifies the provider client, not the machine.
- Python urllib matched 11/13 same-person pairs (84.6%) and 0/15 different-person pairs. The browser signature matched only 2/45 same-person pairs, no cross-site pair, and 0/108 different-person pairs.
- No currently merged same-person pair crosses an observed address, so this snapshot does not yet measure same-person signature stability after an IP change. Of the 1,044 different-person pairs, 792 cross an observed address; their 36 exact collisions are all WebFetch/WebFetch. The public network labels are all `campus`, so the secondary label-based split has zero pairs.
- No cross-tool pair had an exact signature. In particular, exact environment equality did not link an agent's curl, WebFetch or Python session to the same person's browser.
Conclusion: H1 is supported for agents that reuse a machine-specific runtime: curl and Python urllib signatures are stable enough to link many sessions and did not collide exactly between the measured machines. It is rejected for WebFetch alone, whose perfectly stable signature is shared by every user, and exact matching cannot bridge different tools or link agents to the browser. The rarity-weighted 3c model is therefore necessary: it discounts common provider-fixed values and combines partial signature matches, while IP and the relay token remain separate evidence.
Next: rerun after A's setting 4 manifest merges, then add setting 5 to measure same-network collisions in one sitting.

## H2: Linking still works when the IP changes, using environment and timing alone.
Status: supported for the one IP change in the campaign (see "Campaign results" below); it rests on one person, so preliminary.

## Observation: the agent passes the visit's identifier on to the user
Status: observation, not a test yet (2026-11-24)
Run ids: the 27 headless Claude Code runs with saved outputs: c-claude-h-00{1,2}, c-claude-{wf,sh}-site{1,2}-00{1,2,3} (Linux) and b-claude-{wf,sh}-site{1,2}-00{1,2,3} (Windows).
Result: 5 of the 27 final answers shown to the user contain the visit's path with its run id, 4 of them as a full link. All 5 are runs that used WebFetch: 4 of B's 6 and 1 of C's 8. No run that used curl did. The task never asks for sources.
Meaning: a per-visit identifier in the URL reaches the user's screen through the agent's answer. If the user clicks the link, their own browser visit carries the identifier. That links the agent's visit to the person's browsing with no cookie, no IP and no fingerprint. It is UID smuggling (Randall et al., IMC 2022) through the agent.
Next: in the Track 3 campaign, count how often answers cite our links, and how often we follow them ourselves in setting 3, with tasks that ask research-style questions (agents cite sources there). Report it per agent and per tool.

## 3c dry run: linking the local agent runs without the IP
Date: 2026-11-24
Run ids: every non-baseline run of persona-b1 (B, Windows: 30 Claude Code runs) and persona-c1 (C, Linux: 27 Claude Code runs, 1 Codex, 1 user curl), from the local logs. Not a Track 3 campaign: a test of the `linking/` pipeline on the data we have.
Setup: `python -m linking.link`, one session per run (no browser sessions yet), 59 sessions, 1,711 pairs (841 same user). Local runs all show the Docker gateway as the client IP, so the IP carries nothing here and every result is effectively "without IP".
Result:
- Whether two sessions' JA4s match, by the tool each session used:

  | Sessions compared | Same user | Different users |
  |---|---|---|
  | curl and curl | match in 156 of 156 pairs | match in 0 of 169 |
  | WebFetch and WebFetch | 87 of 87 | 84 of 84 |
  | curl and WebFetch | 0 of 247 | 0 of 247 |

- Logistic regression, 5-fold by session, every pair scored by a model trained on neither of its sessions (1,711 pairs), threshold 0.5:

  | Features | Pair AUC | Precision | Recall | Clusters: ARI | B-cubed F1 |
  |---|---|---|---|---|---|
  | without IP (`no_ip`: network trace, schedule, run token) | 0.89 | 0.82 | 0.75 | 0.80 | 0.89 |
  | network trace only (`network_only`) | 0.84 | 0.71 | 0.69 | 0.38 | 0.67 |

  Clusters use average linkage. Connected components (single linkage) merge everyone into one cluster with either feature set (ARI 0.00), because WebFetch sessions of different users look the same and one false link is enough.
- What the clusters hold: without IP, one cluster per user's curl and mixed sessions; B's WebFetch sessions join B's cluster and C's form a cluster of their own. They are kept apart by the time between sessions, not by the network: B and C ran their agents on different days. With the network trace alone, WebFetch sessions of both users end up in one cluster with B's curl sessions.
Conclusion: the gain from `network_only` to `no_ip` is our schedule, not a property of the user, so `network_only` is the honest number for linking without IP. When the agent shells out, the system curl carries the machine's TLS stack and links its sessions; WebFetch carries the same fingerprint on every machine, so it links nothing without the IP; and nothing in the trace links a user's curl sessions to their WebFetch sessions. With two users on different operating systems this is the easy case: two users with the same OS and curl build would collide (3d).
Next: the Track 3 campaign on the VM, with real IPs, browser visits and three users; more than one user per OS.

## 3d dry run: hard cases on the local runs
Date: 2026-11-25
Run ids: the same sessions as the 3c dry run (59 sessions, persona-b1 and persona-c1, local logs). Not a Track 3 campaign: a test of `linking.hard_cases` on the data we have.
Setup: `python -m linking.hard_cases data/logs`. Every local request shows the Docker gateway as its client IP, so every pair "shares an IP", and no pair shows an IP change.
Result:
- IP change: no pairs (no second network in local runs).
- Identical setups: 84 of 870 pairs of different users (9.7%) match on every signature column. All 84 are WebFetch against WebFetch: 84 of 84 of those pairs, and 0 for every other tool pair (curl against curl, 0 of 169).
- Anonymity: 40 of 59 sessions (68%) have a signature that no other user shares: every curl and every WebFetch-then-curl session. None of the 19 WebFetch-only sessions does.
- Shared IP (here: every pair of different users): the `network_only` model falsely links 20.1% of the 174 scored pairs, and the `no_ip` model 13.8%. The false links come from mixed tool pairs (curl / WebFetch 42.6%, WebFetch / WebFetch-then-curl 34.6%), not from curl against curl (0 of 32) or WebFetch against WebFetch (0 of 15).
Conclusion: the pipeline runs. With two users on two OSes, the identical-setup case is exactly WebFetch, as 3c found: its sessions collide between users, while a user's system curl keeps them apart. The false links under a shared IP are the model's mistakes on mixed tool pairs, not collisions of environment.
Next: the campaign's settings 4 (IP change) and 5 (three users on one campus IP). Then the identical-setup question needs two users with the same OS and curl build.

## Experiment: choosing the linking model on train / validation / test splits
Date: 2026-11-26
Run ids: the Track 3 runs of the first campaign results (settings 1, 3, 4; 72 sessions, 3 users, 2,556 pairs), VM log in the data repo.
Setup: `python -m linking.experiments <vm logs> --runs runs --extra-train <local logs> --seeds 5`. Sessions are split 60/20/20 into train, validation and test, stratified by user and setting; training pairs have both sessions in train, validation and test pairs always involve a session the model never saw; clusters are scored on the validation or test sessions alone. Five random splits. Round 1: six feature sets × logistic regression, gradient boosting and extra trees, a supervised Fellegi-Sunter scorer with value-specific agreement weights (with and without the IP), and training extended with the local Track 1 sessions; round 2: extra-trees settings (leaf size 1/3/10, features per split sqrt/0.5/all) on the two best feature sets. The clustering threshold (0.3 to 0.8) is part of each configuration. Selection by mean validation B-cubed F1; the feature set with the time between sessions is reported but never selectable. Rarity value shares come from each split's training sessions only (and from each fold's training sessions in `cross_val_scores`), so evaluation sessions never shape their own features; A's runs relabelled `campus` (#61).
Result:
- The time between sessions alone makes linking perfect (validation and test B-cubed F1 1.000, AUC 0.996): each user ran in their own time blocks. It measures our schedule, confirming that it must stay out of every headline number.
- Validation B-cubed F1 (mean of 5 splits): IP rule 0.652; network trace 0.744; trace + rarity 0.754; with the /16 or the IP added 0.752; extra trees beat gradient boosting (0.69–0.73) and logistic regression (0.70–0.71); the local sessions as extra training data did not help (0.73); Fellegi-Sunter 0.60–0.63. Round 2 best: trace + rarity + IP, extra trees with leaf size 3 (all or half the features per split tie), threshold 0.4: 0.781.
- Test, that configuration: B-cubed F1 0.724 ± 0.112, pair AUC 0.848 ± 0.029, ARI 0.44 ± 0.27; IP rule 0.652, AUC 0.584, ARI 0.10. (Round 1's pick, trace + rarity with default extra trees, scored 0.709 ± 0.093 on the same test sets, which were looked at after round 1; selection in both rounds used validation only.)
- Round 3 (more model families, every model with feature scaling, the full 2026-11-26 log): on trace + rarity + IP, random forest ties extra trees (validation 0.781); k-NN 0.774; an average of extra trees, random forest and k-NN 0.769 (the best pair AUC, 0.855, but not better clusters); RBF SVM and a small MLP were weaker. Among the tied top configurations, test B-cubed F1 ranges from 0.68 to 0.72 depending on the pick (0.684 ± 0.075 for the first in the tie), which is the size of the uncertainty here.
- Why the IP rule is weak in this data: all three of us ran from the same university network (two Wi-Fi networks of the same campus), so the address could only separate people when they happened to leave through different addresses. With users on different networks the IP would do far better; our numbers measure the hard case of colleagues on one campus, not the general one.
Conclusion: on three users, the network trace with rarity weights links better than the IP (test B-cubed F1 0.72 vs 0.65, AUC 0.85 vs 0.58), and nonlinear models help; the gains between the top configurations (about 0.03) are within the split-to-split spread (± 0.07 to 0.09), so they are not distinguishable yet. More users (setting 5) and the TCP-level fingerprint are the larger levers.
Next: rerun after setting 5 with the selected configuration fixed in advance, so that the next test is untouched.

## Campaign results (settings 1, 3, 4; final before setting 5)
Date: 2026-11-27
Run ids: every `a-t3-`, `b-t3-`, `c-t3-` run in runs/a.csv, b.csv, c.csv for settings 1, 3 and 4 (A: Codex and browser; B: Claude Code, Codex and browser; C: Claude Code, Codex and browser). 80 sessions, 3 users, 3,160 pairs. Setting 5 not run yet.
Setup: VM logs `vm-20261125.jsonl` and `vm-20261126.jsonl` (data repo, final for these settings). `linking.campaign` for coverage and per-visit sentences; `linking.paper_tables` for 5-fold logistic-regression scores on clean feature sets; `linking.experiments` (5 seeds, 60/20/20 split by session, selection on validation) for the headline; `linking.signal_survey` for single signals. Clean features only: the time between sessions and the shared run id are excluded everywhere (they encode our schedule and labelling: alone they score B-cubed F1 1.000). Counts and rates only; no address printed.
Result:
- Coverage: every planned run is in the log. Not submitted: 3 of B's 6 Codex setting-1 runs (sandbox), C's `c-t3-claude-wf-site1-s4-002` (WebFetch: page did not load), and A's `a-t3-codex-site1-s4-002` (no traffic; replaced by `-003`).
- Addresses: the whole campaign used two public addresses. A's runs (all settings), B's runs and C's setting 4 left through one; C's settings 1 and 3 through the other. So C's setting 4 is the only real IP change (A's setting 4, labelled a second network, kept A's address), and most different-person pairs share an address: colleagues behind one campus NAT, the hard case for IP. Within each user and setting, agents and browser shared one address. No IPv6 client.
- Linking, logistic regression on clean features (5-fold, every pair out of sample; pair AUC / B-cubed F1): same-IP rule 0.59 / 0.63; network trace 0.66 / 0.56; trace + IP 0.69 / 0.58. A linear model on the 3b signature alone does not beat the address.
- Linking, model selection (test, mean ± sd over 5 splits): network trace + rarity + the survey signals (OS from source-port parity and range, full User-Agent, ClientHello details), gradient boosting, no IP: B-cubed F1 0.821 ± 0.092, pair AUC 0.934 ± 0.019, ARI 0.74; same-IP rule 0.637, 0.589, 0.11. Validation: trace 0.72, trace + rarity 0.73, + IP 0.71, + survey signals 0.85 (0.84 with IP); Fellegi-Sunter 0.59.
- IP change (C, 360 same-person pairs across the two addresses): same-IP rule 0%, trace model 86%, trace + IP model 51%. The change is not only the address: C's Codex CLI updated from 0.167.1 (setting 1) to 0.172.0 (setting 4), so Codex sessions across the change differ in their User-Agent version too (Claude Code stayed 2.1.332).
- Shared address (1,035 different-person pairs behind one address): the IP rule links all; trace model false links 45%, trace + IP 55%.
- Signals (single, 80 sessions): source-port parity matches 94% of same-person pairs across tools (browser included) against 54% of different-person pairs; full User-Agent 100% within a tool and 0% between people; key-share groups next. 81% of sessions have a 3b signature no other user shares; WebFetch's is shared by all.
- Per-visit sentence (decision A): summaries named the served sentence's keyword in 81% of 31 Claude Code runs and 96% of 23 Codex runs, in 21% of 14 summaries people wrote themselves (one per browser run: A 2 in setting 3 and 2 in setting 4, B 2, C 6 in setting 3, where every visit submitted, and 2 in setting 4), and never named a sentence the run was not served.
- No agent requested `robots.txt`, `llms.txt`, a favicon or the Markdown copies.
Conclusion: H1 supported for the address (one per user and setting) and for the environment signature within a tool; H2 supported for the one IP change we have: linking without the address recovers most of the person's sessions (86% of same-person pairs across the change; test B-cubed F1 0.82 with no IP feature at all). The gain over the address comes from signals outside the TLS fingerprint (OS through source ports, tool versions) and nonlinear models; a linear model on the TLS/HTTP signature alone does not beat the address. Preliminary: three users, two of them Windows, all on one campus; OS and version signals are coarse in a large population.
Next: setting 5; capture TCP SYN fields on the VM; rerun with the selected configuration fixed in advance.

## 3d on the campaign: who collides (settings 1, 3 and 4)
Date: 2026-11-28 (first run 2026-11-27 on 80 sessions, before B's setting 4; replaced by this one)
Run ids: every `<letter>-t3-...` run on main up to setting 4 (A's, B's and C's settings 1, 3 and 4), VM logs `vm-20261125.jsonl`, `vm-20261126.jsonl` and `vm-20261127.jsonl` (B's setting 4 over Cloudflare WARP, #69).
Setup: `python -m linking.hard_cases data/logs --runs runs` (Track 3 runs only), on the clean feature sets of `linking.paper_tables`: the network trace (signature matches, rarity, tools, pauses) with and without the address, never the time between sessions or the run id. 94 sessions of 3 users, 4,371 pairs, 3c's 5-fold scores, threshold 0.5. Address and port facts are counted privately; nothing here prints an address.
Result:
- Addresses: B's setting 4 used five WARP exit addresses in five /24s, one per run, none shared with any other session. So there are two real IP changes: C between the two campus addresses, B from the shared campus address to WARP.
- IP change (721 same-person pairs): same-IP rule 0%, trace model 67.0%, trace + IP 48.4%. C across the campus addresses (360, `campus / campus`): trace 88.6% (86.4% on the 80 sessions). B across WARP (294 `campus / vpn` and 67 `vpn / vpn` pairs between WARP exits): trace 46.3% and 41.8%, 45.4% together.
- WARP itself costs little: B's own same-address campus pairs link at 54.3% with the same model (210 pairs). Across WARP, curl / curl and WebFetch / WebFetch pairs still match on all 11 signature fields (as on one address). B is hard to link at any address because B's Windows tools share almost nothing: curl (Schannel), Python (its own OpenSSL) and Brave (BoringSSL) rarely share a JA4, and only 46% of B's cross-tool pairs agree on offering a post-quantum key share, against 100% for C's Linux tools; cross-tool recall is B 44% (482 pairs) and C 94% (607).
- Ports across WARP: every source port of B's setting 4 is even and 77% are below the Windows range (49152 to 65535), against mixed parity and 100% in the Windows range on campus. Cloudflare's NAT picks the port, so the survey's port-based OS signal describes Cloudflare, and B's WARP sessions look like the Linux user on parity. The selected model in `linking.experiments` uses that signal; rerun it on the 94 sessions.
- Shared address (1,035 different-person pairs, unchanged: B's WARP sessions share no address): the IP rule links all; false links, trace model 45.9% (trace + IP 58.6%). By tool pair (trace model): WebFetch / WebFetch 100% (18 pairs), browser / WebFetch 97.7% (132), curl / curl 41.2% (51), curl / WebFetch 20.0% (90), browser / browser 12.1% (124).
- Identical setups: 90 of 2,845 different-person pairs (3.2%) match on every signature field, all of them WebFetch / WebFetch (90 of 90). No other tool pair collided: curl / curl 0 of 133, browser / browser 0 of 300.
- Anonymity: 75 of 94 sessions (79.8%) have a signature no other user shares: every browser (30), curl (20), Python (15), WebFetch-then-curl (5), PowerShell (3) and custom-Mozilla (2) session; none of the 19 WebFetch-only sessions.
- Browsers: A and B ran the same Brave release on Windows 11 Pro. Every HTTP field matched between their visits, but no JA4 did. A's and B's Brave each showed 6 JA4 values over 10 visits (B: 2 in setting 3, 4 new ones in its 4 setting-4 visits), C's browser 11 over 10; all with the same cipher hash and 16 or 17 extensions, differing in the extension part. A and B share no value; A and C share 2, B and C 3.
Conclusion: the environment signature collides between different people only through WebFetch, which looks the same for everyone; every other tool, the browser included, was unique to its user among three. H2 holds for C's change of campus address and only partly for B's VPN, but the VPN is not why: the signature passes through WARP unchanged, and B's tools were hard to link to each other on one address too. A VPN does break port-based OS evidence, since the VPN's NAT picks the ports. The browser's JA4 is not a stable per-person value. Three users on two operating systems is still the easy case for collisions; two users with the same curl build would collide (setting 5 and more users).
Next: setting 5 (B with Claude Code, WebFetch and shell); rerun `linking.experiments` on the 94 sessions (C), since the port signal is wrong for B's WARP sessions.

