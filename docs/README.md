# Curio documentation

[Project overview](../README.md) · [Changelog](../CHANGELOG.md) ·
[Architecture diagram](architecture.svg) · [Web app](technical-guide.md#web-app)

## Guides

- [Technical guide](technical-guide.md): data preparation, local setup, Docker, the code
  layout, the API, the React web app it serves, tests and releases.
- [Agent architecture](agent-architecture.md): the engine, the toolkits, tool policies,
  signed approvals and grounding checks.
- [Grounding measurements](grounding-measurements.md): how many false facts the check on typed
  values catches, and what it missed.
- [Agent evaluation](agent-eval.md): 61 tasks that score a real model's tool choice,
  arguments, grounding, approvals, questions, safety and factual answers, next to three
  control policies, on a frozen task file and scorer, with a file relay for a model without
  an API key.
- [Multi-domain contract](multidomain-contract.md): data layouts, Python interfaces, agent
  tools, API and UI rules for cocktails, books, outfits, pairings and Plan my evening.
- [Extending Curio](extending.md): the contract for your own dataset and your own agent
  domain (data, toolkit hooks, policies, approvals, fact references, the backstop, app
  registration, tests, what is not supported).
- [Hello, domain](../examples/hello_domain/teas.py): the worked example, a tea domain in one
  file whose catalog loads from a CSV.
- [Data and licences](data-and-licences.md): where each dataset comes from and its terms.
- [How it was built](how-it-was-built.md): the review loops, test gates and release
  automation.

## Fashion research notes

Research records from October 2026, kept as written; each says so at the top.

How the fashion recommender was evaluated and tuned, including the ideas that did not hold.
A gain on one validation week does not mean a model was promoted to the app.

- [Recommendation audit](research/fashion/recommendation-audit.md): baselines,
  chronological evaluation and uncertainty. The technical guide's offline-evaluation
  numbers come from here.
- [Discovery benchmark](discovery-benchmark.md): the system
  before repeat-aware ranking, and what the first audit fixed.
- [Research direction](research/fashion/recommendation-research.md): retrieval bottlenecks
  and proposed experiments.
- [Initial tuning](research/fashion/recommendation-tuning.md)
- [BPR, sampling and training scale](research/fashion/recommendation-iteration2.md)
- [Ranking and customer-disjoint confirmation](research/fashion/recommendation-ranking-followup.md)
- [Complementary retrieval](research/fashion/recommendation-retrieval.md)
- [Candidate provenance](research/fashion/recommendation-provenance.md)

The JSON results and charts behind these notes sit beside them in `research/fashion/`.

## Review records

- [Review findings, November 2026](research/review-findings-2026-11.md): what the review
  before the agent rewrite found in the recommender and the earlier assistant.
