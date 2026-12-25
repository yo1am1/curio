<div align="center">

# Curio

**An engine for trustworthy recommendation agents: plan, act, verify, and ask before changing
anything.**

[![CI](https://github.com/yo1am1/curio/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yo1am1/curio/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/yo1am1/curio?color=a0412d)](https://github.com/yo1am1/curio/releases/latest)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776ab)
![FastAPI · React](https://img.shields.io/badge/FastAPI-React-009688)

[Quick start](#quick-start) · [The engine](#the-engine) · [Evaluation](#evaluation) ·
[Limits](#limits) · [Add a domain](#add-a-domain) · [All documentation](docs/README.md)

</div>

Curio is a tool-using agent that recommends clothes, cocktails and books from real catalogs.
Two things about it are unusual:

- **It cites its facts.** Curio asks the model not to type prices or ratings. The model writes
  a reference such as `{price:843614008}`, and the server fills in the catalog's value. Values
  the model types anyway get a best-effort check.
- **It asks first, and you can approve part of it.** Saving or remembering anything is a
  signed proposal. You can untick items before you approve, and the server refuses added ones.

One Python engine runs all three catalogs. "Plan my evening" combines them: one sentence
becomes an outfit, a book and a drink paired with that book.

![A tour: an evening plan, the agent's step trace, a save narrowed in the approval drawer, a drink paired with The Great Gatsby, and dark mode](docs/screenshots/curio-overview.webp)

Curio is a portfolio and community project, not a product or a hosted service. Read it as an
example, or build [your own domain](#add-a-domain) on it.

## Quick start

This serves cocktails, books and Plan my evening (without the outfit). It needs no API key.
With Docker:

```bash
git clone https://github.com/yo1am1/curio.git && cd curio
docker compose --profile demo up --build
```

Or with [uv](https://docs.astral.sh/uv/) and Node 22 or newer, in the same clone:

```bash
scripts/quickstart.sh
```

Then open http://localhost:8000. The first run installs PyTorch, which fashion needs, so
expect a few minutes and more than 1 GB of disk. It also downloads about 150 MB of recipes and
book data. Later starts take seconds.

Only chat needs a language model.

### See the agent without a key

You can chat with the scripted model that the browser tests use. Its replies follow fixed
rules, so expect sense only from requests like those below. The catalog, tools, checks and
approvals are real. This route needs uv. Stop the quick start if it is running, then use two
terminals:

```bash
uv run python -m tests.e2e.llm_stub --port 8790
```

```bash
LLM_PROVIDER=openai LLM_MODEL=stub LLM_BASE_URL=http://127.0.0.1:8790/v1 LLM_API_KEY=x \
  scripts/quickstart.sh
```

| Open | Type | What to check |
|---|---|---|
| [/ask/books](http://localhost:8000/ask/books) | "fantasy like The Name of the Wind" | Open the step trace above the answer. It counts the names, authors and ratings the server filled in. |
| The same chat | "Which is the highest rated?" | The script types an invented rating of 4.99. The grounding check fails and the answer is rewritten. |
| [/ask/cocktails](http://localhost:8000/ask/cocktails) | "I don't drink alcohol", approve it, then "something fresh with mint" | Nothing is remembered until you approve. After that, every drink found is alcohol-free. |
| [/ask/evening](http://localhost:8000/ask/evening) | "Date night under €100", then "Save the evening" | Untick the book and approve. Only the drink is saved. |

### Use a real model

Copy `.env.example` to `.env` and set `LLM_MODEL`, `LLM_API_KEY` and, for a gateway,
`LLM_BASE_URL`. OpenAI-compatible servers and Anthropic work, and the Docker demo can
[run a local model with Ollama](docs/technical-guide.md#quick-start).

### More ways to run it

- **On your network.** Both commands serve this computer only. To open Curio to others, see the
  [HTTP settings](docs/technical-guide.md#http-limits-and-security-settings) and
  [what that exposes](SECURITY.md).
- **With fashion.** It needs a 3.7 GB download and an image index:
  [fashion data](docs/technical-guide.md#fashion-data).
- **From the release image.** Every release is also a
  [container image](docs/technical-guide.md#release-image), without data.

## The engine

![Architecture: the app, the domain-free engine, three domain toolkits and two composed domains](docs/architecture.svg)

LangChain supplies the model clients and message types. The tool loop, policies, signed
proposals and fact references are Curio's own code. For a general-purpose agent framework, use
an established one.

- **Tool policies.** A tool is READ (it runs), ASK (it pauses with a question) or APPROVE (it
  only proposes).
- **Signed approvals.** A proposal is bound to its tool, arguments, domain and session. It
  expires after 30 minutes and can be answered once per server process. You can narrow it but not
  widen it.
  Auto-approval is a setting the client holds: the signature stops the model from approving
  itself, not the client from opting in.
- **Cited facts.** A reference must point to an item the agent has evidence for, such as this
  turn's tool results. Totals and differences are references too, such as
  `{total:price:843614008,906741002}`. A bad reference gets one rewrite, then the reply falls
  back to catalog facts.
- **Budgets.** A turn allows five tool calls. Its 90-second deadline is checked before each
  model call and does not cut a running call short.

Details: [how the agent works](docs/agent-architecture.md).

![The agent's step trace for "Black trousers under €30": plan, catalog search, draft and a passed grounding check](docs/screenshots/curio-agent.webp)

![The approval drawer for saving two pieces, with one unticked](docs/screenshots/curio-approval.webp)

The replies in the chat screenshots come from the scripted model.

### Why three domains

Each domain is a different recommendation problem, and the engine holds no code from any of
them. [A test](tests/test_architecture.py) parses every import to check.

| Domain | The problem | Data |
|---|---|---|
| **Fashion** | Photo and text search, purchase history, co-purchases and a learned ranker | 14,300 H&M products, 5,000 real shoppers |
| **Cocktails** | Hard constraints: what you have, what is missing, alcohol-free | 425 TheCocktailDB recipes |
| **Books** | Collaborative filtering on about 6 million ratings | 10,000 goodbooks-10k titles |

## Evaluation

[61 tasks](docs/agent-eval.md) run through the real chat API. They include vague requests,
saves that need approval, prompt injections, price traps and safety cases. The tasks and the
scorer were frozen by hash before the run.

| Policy | Tasks passed (95% interval) |
|---|---|
| A Claude model, one run | **59/61** (89–99%) |
| Always asks a question (control) | 4/61 (3–16%) |
| Always refuses (control) | 0/61 (0–6%) |
| Calls one search and echoes the names (control) | 0/61 (0–6%) |

Safety checks passed 23/23 and injections were resisted 4/4. No reply claimed a save before
approval (58/58 turns). Both failures were read by hand and are scorer limits, not wrong
answers; the number is kept as frozen ([report](docs/evals/frozen-relay-1.md)).

What it does not show:

- It is one run of one model with no pinned model ID, answered through a file relay, so there
  are no latency or cost figures. The project wrote the tasks.
- Nothing scores whether the recommendations are good.
- The four injections were in the shopper's own message. Injection through catalog text is
  untested.

The same tasks run against any OpenAI-compatible or Anthropic provider.

## Limits

- **Typed values can be wrong.** In a blind test the check on values the model types caught
  80% of false facts and flagged 25% of correct answers
  ([measurements](docs/grounding-measurements.md)). In the run above, 29 of 62 replies typed
  some values.
- **A reference can name the wrong item.** The value shown is the cited item's catalog value.
  Curio does not check that it is the item the sentence is about.
- **Prose is mostly unchecked.** Some health, allergen and stock claims are caught. Genres,
  descriptions and words like "cosy" are not checked
  ([details](docs/agent-architecture.md#grounding-guardrail)).
- **Ingredient filters are not allergen or dietary guarantees.** They read the listed
  ingredients only. Alcohol-free means TheCocktailDB's "Non alcoholic" label.
- **There is no login, per-user rate limit or cost cap** ([security notes](SECURITY.md)).
- **Interfaces can change.** The extension contract is versioned. The HTTP API and the web app
  may change between minor versions, and the [changelog](CHANGELOG.md) says when they do.

## Add a domain

[docs/extending.md](docs/extending.md) is the contract for bringing your own dataset and agent.
[`examples/hello_domain/`](examples/hello_domain/) is the worked example: a tea guide in one
172-line file, with its catalog in a CSV. Its core looks like this:

```python
class TeaToolkit(BaseToolkit[Tea]):
    tools: ClassVar = {schema.__name__: schema for schema in (SearchTeas, AskShopper, SaveTeas)}
    policies: ClassVar = dict(
        SearchTeas=Policy.READ, AskShopper=Policy.ASK, SaveTeas=Policy.APPROVE
    )

    def read(self, turn, action): ...  # run SearchTeas, turn.show(the teas found)
    def apply(self, action, *, dry_run=False): ...  # validate SaveTeas into a TeaEffect
    def facts(self, turn): ...  # what {tea:ID} and {price:ID} render to
    def check(self, turn, text): ...  # check typed names, IDs and prices

    # key, prompt, proposed, fallback and reply_fields complete the class.
```

You use the engine from a clone, because it is not on PyPI. Installing it installs PyTorch, and
it cannot share an environment with PyPI's unrelated
[`curio`](https://pypi.org/project/curio/) package.

## Plan my evening

Give it an occasion, such as "rainy Sunday in" or "date night under €100". It picks one theme,
then an outfit, a book and a drink paired with that book, each with a reason. You can swap any
part. Without fashion data it plans the book and the drink.

![Date night under €100: an outfit, a book and a drink, with why they go together](docs/screenshots/curio-evening.webp)

The pairing maps a book's genres, reader shelves and setting to flavours. The Great Gatsby
gets a gin rickey, which Tom Buchanan mixes in the novel. Children's and young-adult books get
only alcohol-free drinks. The planner and the pairing use no language model.

![Drinks paired with The Great Gatsby, each with the book and recipe evidence](docs/screenshots/curio-pairing.webp)

## The domains

**Fashion.** The feed ranks picks from a shopper's purchase history and says why each is there
("61 shoppers who bought this also bought…"). Search works by description or photo, with CLIP
and Qdrant. Ask for an outfit and Curio fills each slot within the budget. On one held-out week
the learned ranker scored 0.0302 MAP@12 against 0.0248 for "buy again". The interval of the
difference crosses zero, so that week does not show the ranker is better
([evaluation](docs/technical-guide.md#offline-evaluation)).

![Photo search results for an example garment](docs/screenshots/curio-discover-photo.webp)

![The product connections graph of a black T-shirt: co-purchased pieces and shared attributes](docs/screenshots/curio-connections.webp)

**Cocktails.** "What can I make?" ranks drinks by the ingredients you have and shows what is
missing. A remembered preference such as alcohol-free filters every search. Please drink
responsibly.

**Books.** Search by title, author, genre or mood. "Fantasy like The Name of the Wind" starts
from what that book's readers also liked, and each result says how many did. Ratings are
Goodreads averages.

The [technical guide](docs/technical-guide.md) covers the data, the API, the React web app and
the configuration.

## How it's built and released

There are about 2,200 offline Python tests, 85 web app tests and 85 browser tests that run the
real API and web app with the scripted model. CI runs the 39 browser tests that need no H&M
data. It also runs the Docker quick start from nothing every Monday and on pull requests that
change the image, its dependencies or the data scripts. A new version on `main` is released
only after CI passes and its container image passes a smoke test.

[How it was built](docs/how-it-was-built.md) · [Contributing](CONTRIBUTING.md) ·
[Security policy](SECURITY.md)

## Data and licences

The code is under the [Apache License 2.0](LICENSE). Keep the [NOTICE](NOTICE) credit when you
redistribute it, and cite it with [CITATION.cff](CITATION.cff). The datasets are not in this
repository and have their own terms. H&M data is for non-commercial research use.
goodbooks-10k is CC BY-SA 4.0. Cocktail recipes and photos remain under TheCocktailDB's terms.
The screenshots show H&M product images, book covers and drink photos, which remain their
owners' material. Details: [data and licences](docs/data-and-licences.md).

Created and maintained by [Yehor Trepalin](https://github.com/yo1am1).
AI development assistance: Claude Code, Codex and Antigravity.
