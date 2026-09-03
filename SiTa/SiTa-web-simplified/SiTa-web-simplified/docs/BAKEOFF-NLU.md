# NLU model bake-off, 2 August 2026

Answers one question: **which model backs the availability parser, and on what evidence.**

The previous choice did not deserve the confidence placed in it. Gemini 2.5 Flash Lite was
picked on **five cases** in one sitting. The older M1 bake-off tested local models only,
and its test sentences were invented by us (`"saya bisa Senin jam 10"`), which is not how
lecturers write.

Script: `apps/api/scripts/bakeoff.py`. Raw results are deliberately **not** in git.

> **A fuller Indonesian write-up of the 12 August run lives outside the repo**, at
> `LAPORAN-BAKEOFF-MODEL.md` in the parent directory. It carries the per-case failure
> examples and the recommendation with its trade-offs; this file stays the team record.

## How it was tested

**Data.** 40 sentences drawn at random from 242 real lecturer answers that **the rules
parser failed on**. That is the population this model actually serves; easy sentences never
reach it.

**Period 1 to 31 August 2026.** A full month, not one sidang week. The corpus spans several
real periods and most of its sentences carry bare day numbers (`"15-19 tidak bisa"`). The
first run used 3 to 14 August, so a model that **correctly** returned nothing for a date
outside the period was penalised for it. The first run's numbers were discarded.

**Four measures**, two of which need no hand labelling:

| | Meaning |
|---|---|
| parsed | produced a usable entry |
| **inverted** | produced the opposite of the sentence's direction, measured against the rules parser's own direction detector |
| unstable | same sentence run twice, different answer |
| seconds | 183 lecturers are waiting |

Ranking uses `parsed − 2 × inverted`. An inverted answer is penalised double because it is
worse than no answer at all: no answer asks the lecturer to repeat themselves, an inverted
one gets stored, confirmed by a tired lecturer, and then acted on.

## Results

40 sentences, 2 runs per model, real total cost **$0.485** (including the discarded first
run).

| model | parsed | inverted | unstable | seconds | score | input price /M |
|---|---:|---:|---:|---:|---:|---:|
| anthropic/claude-haiku-4.5 | 19/40 | 1 | 0 | 3.24 | **17** | $1.000 |
| google/gemini-2.5-flash-lite | 20/40 | 2 | 1 | 1.38 | 16 | $0.100 |
| google/gemini-2.5-flash | 17/40 | 1 | 0 | 0.99 | 15 | $0.300 |
| qwen/qwen3.7-flash | 19/40 | 2 | 3 | 11.95 | 15 | $0.030 |
| openai/gpt-5-mini | 14/40 | 0 | 3 | 5.32 | 14 | $0.250 |

Dropped after the first run:

| model | reason |
|---|---|
| z-ai/glm-4.7-flash | its answers changed on **10 of 60** sentences when run twice. A parser nobody can reproduce is a parser nobody can review |
| deepseek/deepseek-chat | slower and weaker than the rest on every measure |

## Decision: stay on Gemini 2.5 Flash Lite

Not because it won, but because **the difference is meaningless while the cost is not.**

Haiku leads by one point. One point on 40 sentences is one sentence, which is inside the
noise. For that it charges **10 times** more per input token and is **2.3 times slower**.
With 183 lecturers waiting on a reply, that does not pay for itself.

Full Flash is actually **worse than Lite** at this job, 17 against 20. Paying triple buys
nothing.

## A finding that matters more than the ranking

**Even the best model parses only half.** 20 of 40. Not one model cleared 50 percent on
the hard sentences.

That means the choice of model barely matters, and chasing a more expensive one is chasing
the wrong thing. What actually handles the remainder is already in the system: **ask the
lecturer again, with a clear date.**

It also shifts the balance on item 17 of changelog v4.2. The arithmetic:

```
rules handle             ~75 percent of answers
remainder to the model   ~25 percent
model succeeds on        ~50 percent of that remainder
net model contribution   ~12 percent of all lecturer answers
```

Twelve percent. That is what is being traded for sending lecturer sentences to a cloud API,
and the sentences that defeat the rules are the most personal ones: pregnancy bedrest,
doctor's appointments, family ceremonies.

**The case for `NLU_OFFLINE=1` got stronger after this measurement, not weaker.** Turning
the model off removes 12 percent, not half the system.

## One property possibly worth more than the ranking

**gpt-5-mini is the only model with zero inversions.** It answers least often (14), but it
never answers in the wrong direction.

For a system whose worst failure is seating a lecturer at a defence they said they could
not attend, "rarely answers but never inverts" may be worth more than "often answers but
sometimes inverts". That is a decision for the admin rather than the team, and it has not
been taken.

For now the polarity guard in `app/nlu/model.py` already rejects an answer whose direction
contradicts its sentence, so part of that risk is covered on our side.

## Not yet tested

Local models through Ollama (`qwen3-4b`, `q25-7b`, `l32-3b`, `q25-3b` are installed on the
dev machine). That is what CLAUDE.md principle 1 requires, and running them on CPU is slow
but free. **If any of them matches 20/40, the cloud question answers itself** without
needing a written decision from anyone.

---

# Admin bot backend bake-off, 3 August 2026

A different job, so the results above do not carry over. The NLU fallback turns a sentence
into dates; the admin bot backend reads the admin's intent, picks one tool out of 18, calls
it with the right arguments, then relays the result without adding anything.

Script: `apps/api/scripts/bakeoff_admin.py`. It uses **our real tool definitions**, taken by
introspection so it always matches what the bot actually has rather than a copy that has
drifted.

## Data

15 admin messages, several taken verbatim from the 31 July transcripts where the bot
answered wrongly. Two runs per model. Real cost **$0.061**.

## Results

| model | correct | no tool | unstable | seconds | input price /M |
|---|---:|---:|---:|---:|---:|
| **google/gemini-3.1-flash-lite** | **15/15** | 0 | 0 | **1.77** | $0.250 |
| z-ai/glm-4.7-flash (in use then) | 14/15 | 1 | **3** | 4.67 | $0.060 |
| deepseek/deepseek-v4-flash | 11/15 | 1 | **5** | 4.16 | $0.090 |
| google/gemini-2.5-flash-lite | 6/15 | 9 | 0 | 2.30 | $0.100 |

The first number for `gemini-2.5-flash-lite` was 0/15, and **the ruler was wrong**: that
model namespaces its tool names (`default_api.susun_jadwal`) while the comparison demanded
an exact match. Corrected, it scores 6/15. Still poor, but 0 was an accusation that was not
true.

## Second run: 40 cases, 3 runs each (3 August)

The first run was not enough to decide anything, and that showed the moment the numbers
were examined. Instability of 3 in 15 has a 95 percent confidence interval of **7 to 45
percent**, and 0 in 15 has **0 to 20 percent**. They overlap, so the first run's
recommendation to switch rested on nothing.

Repeated for two models only, 40 admin messages, 3 runs. Cost **$0.129**.

| model | correct | no tool | unstable | seconds | per call |
|---|---:|---:|---:|---:|---:|
| google/gemini-3.1-flash-lite | **40/40** | 5 | **0** | **1.39** | $0.001075 |
| z-ai/glm-4.7-flash | 38/40 | 7 | 3 | 2.59 | $0.000317 |

The "no tool" column is not an error count: 5 of the 40 cases deliberately need no tool
("halo", "terima kasih", "besok cuaca bagaimana"). Gemini declined exactly those five; GLM
declined seven, and two of those should have called a tool.

**GLM's instability turned out to be 7.5 percent, not 20.** The first run's figure was a
small-sample artefact. And the intervals **still overlap** (2.6 to 19.9 against 0 to 8.8),
so even 40 cases do not separate the two statistically.

## Decision: switch to gemini-3.1-flash-lite, and the reason is not statistics

What decided it was not how many GLM got wrong, but **which ones**:

```
"approve"  ->  ['setujui_jadwal', 'status', 'lihat_jadwal']
```

Three runs, three different tools, for an unambiguous one-word command. And one of them is
`setujui_jadwal`, the gate to messaging 183 lecturers.

```
"kenapa beban dosen tersebut bisa 8 ?"  ->  called no tool at all
```

That is exactly the question that failed on 31 July, and the `jelaskan` tool now exists and
is described in the tool list. GLM still sometimes fails to call it.

**What must not be used as a reason:** 40/40 against 38/40. Two cases out of 40 prove
nothing, and claiming otherwise is precisely the mistake that once rested the Gemini 2.5
Flash Lite choice on five cases.

## The cost, with the assumptions that were never measured

The ratio is solid: **3.39 times more expensive**, measured directly from tokens used. The
absolute value is not solid at all, because it depends on three things nobody has measured
on our bot: admin turns per period, model calls per turn, and how fast conversation history
grows.

| turns | calls/turn | growth/turn | GLM | Gemini | difference |
|---:|---:|---:|---:|---:|---:|
| 40 | 2 | 300 | $0.05 | $0.21 | $0.16 |
| 80 | 3 | 300 | $0.24 | $0.98 | $0.75 |
| 150 | 3 | 600 | $1.34 | $5.57 | $4.23 |
| 150 | 5 | 600 | $2.23 | $9.28 | $7.05 |

**$0.16 to $7.05, a 44-fold spread, entirely from assumptions.** What is actually measured:
18 tool definitions = 3,222 tokens re-sent on every call, persona 276 tokens, tool output 40
to 281 tokens.

The real number becomes available for free after one test session on Telegram: OpenRouter
records actual usage per day, and that is worth more than this entire table.

## Not yet tested

Local models, for both jobs. CLAUDE.md principle 1 requires it and four models are already
installed on the dev machine.

## A note on sources

The haimaker.ai page is marketing for their own endpoint, and its ranking is about coding
agents (SWE-bench), not this job. The Fox in the Box benchmark is much closer because it
measures tool calling inside an agent loop. Neither replaces measuring on your own tools:
`gemini-2.5-flash-lite` ranks 4th on that benchmark with 92 percent, while on our 18 tools
it managed 6/15.

---

## Rules parser coverage: one number, four methods (10 August 2026)

This figure was written differently in five places (72, 75, 82, 92, and 94 percent), and
three of them recorded no method at all. They can all be true. What differs is not the
parser but what is being counted.

| Figure | How it was measured | What it answers |
|---:|---|---|
| **81.8%** | All 951 answers, window 2023 to 2027 so no real date is clipped (`scripts/ukur_korpus.py`) | Raw parsing ability, whatever the period |
| **92%** | Each period measured against its own window | **The one that predicts production**, because real answers arrive for the period currently running |
| 75% | Estimate with `NLU_OFFLINE=1` | How much still gets handled with the model off |
| ~~72%~~, ~~94%~~ | no method recorded | Do not use |

**The rule from here on:** quote a figure with its method, or do not quote it. The same
lesson already cost weeks once, when coverage was reported as 68.8 percent when it was 78,
because it was measured with a window the dates could not fall inside. What got measured
that time was the harness, not the parser.


---

## Third run: 18 models, both jobs, against a hand-written answer key (12 August 2026)

Iqbal set a $2 budget and asked for it to be **spent**, not saved, with one question in
front: **is Pak Rifki's choice (Qwen3-32B) better than what runs now, and is there
anything better still inside Model Garden?** Since the decision is now full GCP, the
candidate list was restricted to models that exist in Model Garden, checked by Iqbal in
his own console.

Spent: **$1.659 of $2.00.** $0.589 on the availability parser across 18 models, $1.070 on
tool choice across 7.

### What changed in the harness, and it mattered more than the ranking

**Until this run, `bakeoff.py` never measured CORRECTNESS.** It measured whether a model
produced usable JSON, whether the answer held still when repeated, and whether the
direction was self-consistent. A model that invents dates confidently scored well on all
three. So 40 sentences were labelled by hand first: 19 that must be **refused** (they name
July or December, outside the test period), 10 with exact date sets, 4 recurring rules, 3
that must answer "free", and 4 marked ambiguous and excluded.

Half the set being refusals is not a flaw in the sample. The corpus spans several real
periods while one test is one month, and refusing correctly is the property that matters
most: a model that maps "13-14 Juli" onto August seats a lecturer on a day they never
named.

### Availability parser, 36 sentences scored

| Model | Correct | Invented | Inverted | Unstable | Seconds | In Model Garden |
|---|---:|---:|---:|---:|---:|:---:|
| **gemini-3.1-flash-lite** | **30** | 1 | 0 | 1 | 1.68 | yes |
| gemma-4-31b-it | 29 | **0** | 0 | 1 | 9.37 | yes |
| gemini-3.5-flash-lite | 29 | 1 | 0 | 1 | **1.29** | yes |
| mistral-medium-3 | 28 | 2 | 0 | 2 | 2.83 | yes |
| glm-5.2 | 28 | **0** | 0 | 3 | 3.55 | yes |
| grok-4.3 | 28 | **0** | 0 | 1 | 7.05 | yes |
| gemini-2.5-flash-lite *(incumbent)* | 27 | 1 | 0 | 2 | 1.30 | yes |
| kimi-k2 | 27 | **0** | 0 | 6 | 6.23 | yes |
| minimax-m2.5 | 25 | 0 | 0 | 8 | 7.45 | yes |
| nemotron-3-super-120b | 24 | 0 | 0 | 9 | 12.51 | yes |
| deepseek-v4-flash | 24 | 0 | 0 | 11 | 12.85 | yes |
| ling-3.0-flash | 24 | 2 | 0 | 5 | 7.32 | no |
| qwen3.5-9b | 19 | 0 | 0 | 0 | 12.59 | yes |
| **qwen3-32b** *(Pak Rifki's choice)* | **18** | **6** | 0 | **12** | 4.85 | yes |
| llama-4-scout | 16 | **12** | **2** | 13 | 2.22 | yes |
| nova-lite | 11 | 11 | 1 | 4 | 1.55 | no |
| hunyuan-a13b | 8 | **14** | 1 | 2 | 6.17 | no |
| mistral-small-3.1 | provider error | | | | 1.45 | yes |

### Tool choice, 52 real admin sentences, 29 tools

| Model | Correct | No tool | Unstable | Seconds |
|---|---:|---:|---:|---:|
| **gemini-3.1-flash-lite** *(incumbent)* | **52/52** | 4 | 1 | 1.83 |
| **gemma-4-31b-it** | **52/52** | 4 | 1 | 2.83 |
| **gemini-3.5-flash-lite** | **52/52** | 4 | **0** | **1.28** |
| minimax-m2.5 | 43/52 | 10 | 4 | 2.09 |
| qwen3-32b | 38/52 | 17 | 0 | 6.32 |
| gemini-2.5-flash-lite | 32/52 | 24 | 2 | 2.00 |
| mistral-medium-3 | 27/52 | 29 | 2 | 1.91 |

Not measured on tool choice, budget ran out: glm-5.2, grok-4.3, kimi-k2, and the models
that scored below 25 on parsing. **Not measured is not the same as lost**, and they are
recorded that way.

### What this says

**Qwen3-32B is not suitable for either job.** 18 of 36 on parsing, and worse than the
score suggests: it invented dates six times and gave a different answer on a third of the
sentences when asked twice. On tool choice, 38 of 52. Pak Rifki picked it before either
harness existed, so this is new evidence rather than a disagreement.

**Nothing beats the incumbent on tool choice, because 52/52 cannot be beaten, only
matched.** Three models match it, and one of them is interesting: **gemma-4-31b-it is
2.5x cheaper on input and 4x cheaper on output than gemini-3.1-flash-lite**, ties at
52/52, and invented nothing at all on the parsing test. Its cost is speed: 9.37 s per
sentence against 1.68, which is felt by 183 lecturers waiting.

**The two jobs want different things, and the numbers say so plainly.** Our parser model
scores 32/52 on tool choice; the tool-choice model scores highest of all on parsing. There
is no single number that ranks these models, and a model chosen for one job should not be
assumed for the other.

**No model inverted a direction except the three weakest.** That is the failure this
system fears most, and the shortlist is clean of it.

### The measurement trap, second time

Two models first scored **0/36**, and neither deserved it.

**Kimi K2 rejected all 80 calls** with `HTTP 400: does not support feature
structured-outputs`. Asked without `response_format`, the same model scores **27/36 with
zero inventions**. The zero measured our request format, not the model.

**Mistral Small 3.1 returns `finish_reason=error` with truncated JSON** in both modes.
That failure is real, and it belongs to the provider rather than to the prompt.

This is the second time this project has nearly published an artefact as a finding: an
exhausted API key once read as a model collapsing from 51/52 to 5/52. So the rule gets a
second half. Not only **a harness must never report a number it did not measure**, but
also **a suspicious zero must be dissected before it is reported.** A zero that arrives
with a 0.52 second response time is not a model giving up quickly, it is a request being
refused.

`panggil()` now retries once without JSON mode when a provider rejects it, so every model
is measured on the same question rather than on whether it speaks our dialect.

### What this does NOT establish

- **This measures models, not Vertex AI.** Prices and regional availability on Vertex
  differ and are not checked here
- **The prompt is the production one**, tuned for Gemini. Other models were tested with an
  instrument tilted slightly toward the incumbent, and that is worth stating
- **52/52 belongs to gemini-3.1-flash-lite through OpenRouter.** Any winner has to be
  measured again on Vertex before it is adopted
- Sample sentences quoted anywhere from this run are **paraphrased**. The corpus carries
  NIMs, student names, and medical reasons, and the answer key stores index numbers only
