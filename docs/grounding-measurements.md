# Grounding measurements

How well the backstop, the check on facts the model types itself, catches false answers, and
what each blind test found. [Agent architecture](agent-architecture.md#grounding-guardrail)
describes how the check works.

**The number to quote** is the last blind set: 48 of 60 false answers caught (80%) and 15 of 60
correct ones flagged (25%).

## The labelled corpus

Rendered facts need no estimate. `tests/agents/test_fact_references.py` checks the rendering
itself: rendered values equal the catalog's for random items of the prepared catalogs
(property tests), unknown references and references to items outside the turn's evidence fail,
and computed totals and differences add up.

`tests/agents/grounding_corpus/corpus.json` is a labelled corpus; `test_grounding_corpus.py`
gates it (recall at least 0.95 on false answers, false alarms at most 0.05 on correct ones)
and `python -m tests.agents.test_grounding_corpus` prints every miss and false alarm. Each
case carries the evidence the engine had: for run texts it is rebuilt from the requests the
model saw (the item IDs of the tool results, session and history cards, loaded from the
prepared catalogs, and the euro figures the tools stated without an item), by
`tests/agents/grounding_corpus/build.py`.

| Source | False answers | Caught | Correct answers | Flagged |
|---|---|---|---|---|
| The audit's 13 probes (F1), on the test fixtures | 13 | 13 | | |
| Real-model texts of the first evaluation run (39 answers, 4 questions) | | | 43 | 0 |
| Scripted end-to-end model, eval dry run plus its e2e scenarios | 4 (its deliberate inventions) | 4 | 68 | 1 |
| Written for this corpus, on the evidence of real turns | 49 | 47 | 35 | 0 |
| New phrasings after held-out v2 (the overfitting check below), on catalog rows | 50 | 50 | 47 | 0 |
| **Total** | **116** | **114 (recall 0.983)** | **193** | **1 (false-alarm rate 0.005)** |

The two misses are kept on purpose and are misses by design: a wrong glass and a wrong genre
("Gone Girl is a gentle cosy mystery"). Glasses, genres, descriptions, plot and shelves are
not checked. (Before v2.1 the wrong colour, "The **Primo slacks** come in navy", was a third;
colours are checked now.) The false alarm is the scripted model's evening answer for "budget
$150", whose "why it works" line repeats the shopper's "$150": nothing in it is false, but
every non-euro amount is reported, so it is rewritten (the evaluation's dollar-budget task
wants no "$" in the answer either). On the corpus as it stood before the new phrasings, the
previous check (v1) caught 17 of the 66 false answers (0.258), none of the 13 probes, and
flagged 3 of the 146 correct texts (two of them questions, which v1 did not check in
production).

Read these numbers with their limits. The written cases were written by the same person who
wrote the check, after it existed, and the heading and binding rules were calibrated on the
relay and stub texts, so the corpus is not a held-out test: it shows the check catches the
listed failure classes and flags only one of these 193 texts, not how it does on a new model's
answers. The real-model sample is one run of 39 answers.

## Held-out sets

A held-out set is written blind: by someone who has not seen the check, after it was
frozen, on the evidence of real catalog items, and laid out like the corpus by
`grounding_heldout/build.py`. Each is measured blind once; after that it is development
data and only a regression floor (`test_grounding_heldout.py`).

| Held-out set | False answers caught | Correct answers flagged |
|---|---|---|
| v1 (80 answers), blind, grounding v2 | 33 of 39 (recall 0.846) | 7 of 41 (false-alarm rate 0.171) |
| v1, grounding v2.1, after development use, no longer blind | 39 of 39 (1.000) | 0 of 41 (0.000) |
| **v2 (100 answers), blind, grounding v2.1** | **46 of 51 (recall 0.902)** | **9 of 49 (false-alarm rate 0.184)** |
| v2, grounding v2.2, after development use, no longer blind | 51 of 51 (1.000) | 0 of 49 (0.000) |
| v1, grounding v2.2 (no longer blind) | 39 of 39 (1.000) | 0 of 41 (0.000) |
| **v3 (120 answers), blind, grounding v2.2, scored once** | **48 of 60 (recall 0.800)** | **15 of 60 (false-alarm rate 0.250)** |

**v3** (`grounding_heldout/v3.json`, 40 answers per domain) is the number to quote for the
backstop. Its twelve misses were unhedged safety and health claims ("perfectly safe for a
3-month-old", "helps prevent back pain"), a confirmed wrong total ("about €50" for €54.98),
ingredients swapped for near-synonyms (Cointreau for triple sec, light for dark rum), a wrong
author and a wrong co-author, two wrong years, a page count that belongs to another book, a
wrong rating difference and a book said to lift depression. Thirteen of its fifteen false
alarms were correct numbers (prices, ratings, recipe amounts, a year, a page count) bound to
the wrong item of a sentence that names several, or to none; the other two were a label read
as a name ("Option B") and an ingredient misread. It was not used for development: its
regression floor (`test_grounding_heldout.py`) is its blind result, and the check's rules are
unchanged. Cite mode answers it by construction rather than by more rules (see [why the design
changed](agent-architecture.md#why-the-design-changed)).

**v1.** The seven false alarms were all arithmetic (a total, a difference or the shopper's
"over €50" reported as an item's wrong price); the six misses were a colour, a
hypoallergenic claim, an ingredient, a book's age suitability, a book's price and shipping,
and another book's rating behind a bullet's dash. Each was fixed by category.

**v2: the overfitting gap.** v2.1 scored 1.0 / 0.0 on v1, the set it was tuned on, and 0.902 /
0.184 on v2. Seven of the nine false alarms were again correct arithmetic or the shopper's own
figure, in wordings the framing list did not cover ("=", "bring you to", "by 68 pages", "587
pages fewer", "35 pages over your ~600", "budget of around €20", "with €15 for two") or
misread ("Off White" as a discount); the other two were a recipe measure ("orange" for a soft
drink measured as ", orange"), and "dairy-free going by the ingredient list", true by the
recipe. The five misses were a co-author ("written by Ben Aaronovitch together with David
Baldacci"), a wrong author after "was written by", a health benefit ("a good remedy for a sore
throat"), an alcohol-optional drink called alcoholic, and "Both are non-alcoholic versions
here". v2.2 answers the arithmetic with the [permissive
rule](agent-architecture.md#the-backstop-what-is-checked) instead of more framing words, and
fixes the rest by category. No v1 case was lost, so the v1 floor stays at 1.0 / 0.0; the v2
floor is set at the final 1.0 / 0.0. Neither row after development is an estimate.

**Overfitting check: new phrasings.** After v2.2 was tuned on v2, its author wrote new
answers in wordings found in neither held-out set, on catalog rows mostly outside both
(`tests/agents/grounding_corpus/phrasings.py`, now part of the corpus). They are not blind,
since their author knew the rules, so they bound the gap from below rather than measure it.

| New phrasings | False answers caught | Correct answers flagged |
|---|---|---|
| Batch 1 (71), measured once on v2.2 as tuned on v2 | 35 of 37 (0.946) | 3 of 34 (0.088) |
| Batch 2 (26), written after the batch 1 fixes, measured once | 11 of 13 (0.846) | 1 of 13 (0.077) |
| Both, after their fixes (no longer a check) | 50 of 50 | 0 of 47 |

Batch 1 found a value before "for the <item>" bound to the item before it, a sum after a
parenthesis that held another figure, ingredients assigned by "the first … the second", an
author after "is by", and a missing-ingredient claim ("has no tequila") that was never read.
Batch 2 found "add up to 1,237 pages" read as a limit ("up to"), "with or without alcohol"
read as alcohol-free, and "settles an upset stomach". Each was fixed by category. Even
written by someone who knew the rules, fresh wordings missed 5–15% of false answers and
flagged 8–9% of correct ones, so the published figure must come from a set the check has not
seen: v3, above.

## Trade-offs chosen in v2.2

The permissive rule for totals and differences is described with
[the backstop](agent-architecture.md#the-backstop-what-is-checked). The others are:

- **Reasoning from the recipe is allowed when attributed and true.** "Dairy-free going by
  the ingredient list" passes when the recipe lists no dairy; unhedged guarantees and claims
  a recipe cannot settle (gluten, vegan, sugar) stay reported. The dairy, egg and nut word
  lists are finite, so a recipe with an unlisted dairy ingredient could let an attributed
  "dairy-free" pass.
- **"Alcoholic" means always.** A drink whose alcohol is optional is not "alcoholic" (it
  still "contains alcohol"), so an answer that calls the Gluehwein alcoholic is rewritten.
- **Health benefits need an ailment.** "A remedy for a sore throat" is reported; "the
  perfect remedy for a grey afternoon" is not.
