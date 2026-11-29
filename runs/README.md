# Run manifests

Ground-truth labels for every run, one CSV per participant (`a.csv`, `b.csv`, `c.csv`). Columns:
`run_id, label_agent, label_model, label_user, machine, network, notes`. `infra/loader.py` joins them to the
server logs on `run_id`. Users are fictitious personas; the manifests hold no addresses or personal data.
