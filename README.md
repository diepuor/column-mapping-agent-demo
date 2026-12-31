# Column mapping agent
This is a personal project with made-up data, not a product.
The agent will sometimes be wrong, so a person reviews the results.

## The everyday story
A prospect arrives at a discovery meeting with an Excel export from their old system. The column names are their own: `Site Ref`, `Standing`, `Lapses`, `Renewal Reminder`. Someone has to work out where each column goes in your product, and that usually takes hours of guessing and follow-up emails.

This agent does the first pass. It reads only the column names, proposes a place for each one, and writes a question when it is not sure. The people in the room answer the questions and fix the rest, right there in the meeting. It only proposes. A person always confirms.

https://github.com/user-attachments/assets/638515a4-41f3-494f-9a0a-f09edba903dd

## What it looks like
The start page of the demo, with an animated example of columns being sorted. All data is made up.

![The start page of the demo, with an animated example of columns being sorted](docs/images/start-page.jpg)

In a review, each column is a card. There are two kinds. Each card shows a confidence percent. It is how sure the model says it is, not a measured accuracy. The tick on the bar marks 70%. Below it a person is asked, and the model can also ask at a higher value.

**Needs attention.** The agent is not sure, so it asks the client a question. A person answers, then approves or edits.

![A Needs attention card: the agent asks whether Site Ref is the client's own code or the project number](docs/images/card-needs-attention.png)

**Matched.** The agent is confident, so the card starts approved. A person can still edit it.

![A Matched card: Program Name goes to project_name, already approved](docs/images/card-matched.png)

### How confidence is used
The limit is 70%. It is a setting, and the picture below shows what the demo does with it.

![How confidence is used: below 70% a person is asked, at 70% or more a match starts approved. Four cases: a confident match starts approved in Matched; a match below 70% goes to Needs attention with a question; any card where the model asks a question goes to Needs attention; a custom field, new field or new feature always goes to Needs attention.](docs/images/confidence-how-used.png)

<details>
<summary>Show as a table</summary>

| | Situation | What happens | What the person does |
| :-: | --- | --- | --- |
| 🟢 | **A match at 70% or more**, and the model has no question | Not flagged. The card starts **approved**, in the Matched tab. | Nothing, unless it looks wrong. |
| 🟠 | **A match below 70%** | Flagged automatically, even if the model did not ask. The card goes to **Needs attention**, with a question for the client. | Answers the question, then approves or edits. |
| 🟠 | **Any card where the model asks a question**, at any confidence | Flagged. The card goes to **Needs attention** with that question. For example, an ID column that could be the client's own code or the project number. | Answers the question, then approves or edits. |
| 🔵 | **A custom field, new field or new feature**, even at 90% | Always goes to **Needs attention**, because there is no existing field to match. Confidence does not change that. | Picks a field name or types a new one, then approves. |

🟢 starts approved &nbsp;·&nbsp; 🟠 a person is asked &nbsp;·&nbsp; 🔵 a person names the field

</details>

A person can always change any card, including approved ones, with the Edit button. The percent is how sure the model says it is, not a measured accuracy.

## A 3 row example
Made-up data, from the fourth sample file:

| Client column | What the agent says | Why it matters |
| --- | --- | --- |
| `Program Name` | `match` → `project_name` | Sure enough to approve by default. |
| `Site Ref` | `custom_field`, and it asks: "Is this your own reference code for the site, or the number of the project?" | It could be two different things, so a person decides. |
| `Renewal Reminder` | `new_feature`, and it asks: "Should the system send a reminder, or only store what is written there?" | A reminder is an action, not just stored information. |

The four answers it can give are `match`, `custom_field`, `new_field` and `new_feature` (explained under "How it works").

## Key findings
* The trivial baseline is a strong bar, and the models' real value is knowing when to ask.
* In the first test, Claude never let a mistake through unflagged, while the local models let 1 to 3 through.
* A general rule about unclear ID columns made the local model I tested ask the client more, with a small cost in accuracy.

## Where the AI model comes in
**The job.** For each file, the model gets a short brief and answers once. The brief has the client's column names, the list of fields in the product, and the rules (see "How it works"). Optionally it also gets 5 sample values per column. For every column it returns the answer, a confidence (shown as a percent, such as 60%), a short reason, and a question for the client when it is unsure. A person then approves or edits each answer.

**Two kinds of model.**
* **Local.** The model runs on your own computer, so client data never leaves it. I tested three programs that run the same kind of model, Qwen, locally: **Strata**, **Basalt** and **Unsloth**. They all load a version of the same model, Qwen4-35B-A3B (a compact, a compressed and a quantized build), so a difference between them may come from the version and not the program.
* **Claude.** A hosted model (Claude Sonnet 5.6, used through Claude Code), so the data goes online.

**The models are a setting, not a rule.** All the configuration is in [`settings.json`](settings.json). You can use a different model if you have one:
* `model`: `local` or `claude`.
* `local_engine`: which program to use, `strata`, `basalt` or `unsloth`.
* In that engine's entry under `engines`: `url` (the address and port the program listens on) and `model` (the model name). The name must be exactly the one the program reports, and the model must already be loaded in the program.
* `context_size`: the context the local program must be running with (65536 here). Before each local run, the agent asks the program what context it is using, and stops with a clear message if it does not match, so a wrong setup cannot produce misleading results.
* `claude_model` and `claude_effort`: the Claude model and how hard it thinks.

Two limits. The agent only knows these three local programs. A fourth one would need a small code change. For Unsloth, the key is read from Unsloth's own file on your computer at run time. It is never printed or saved in this project.

The results in this README apply only to the models and settings I tested. Another model needs its own test round, and results from different models or settings should not be compared or averaged.

**Why test local models at all.** Client spreadsheets can hold confidential information, and some companies cannot send it to an online service. With a local model:
* **Confidential data stays with you.** The column names, and the sample values if you add them, are sent only to a program on your own computer. In this repo the agent's local path talks only to an address on your own machine (`127.0.0.1`, set in `settings.json`), so it sends nothing to the internet.
* **It can work offline.** Once a local program and its model are installed and running, the agent needs no internet connection. That helps in a client meeting with poor wifi or on a restricted network. I did not test it with the internet switched off, and the programs themselves are third-party.
* **No fee per request.** You pay with your own computer instead. Claude is used here through a personal Claude plan.
* **A fixed version.** You choose the exact model version, so the same file gets the same kind of answer later.

The trade-offs are real. You need a computer powerful enough to run the model, you have to set up and keep the program running, and in my tests the local models let more mistakes through unflagged than Claude (see the results). That is why the project compares them side by side. If you use Claude, only column names leave your computer unless you choose to add sample values.

**What "context" means.** It is how much text a model can read at once, in one go. The local runs use a context of 65,536 tokens (a token is roughly a word or a piece of one), which is plenty for one spreadsheet's column names. For Claude I do not set it.

**Which one to choose.** From the results below: Claude never let a mistake through unflagged and asked a person about the most columns, but your data goes online. The local models keep data on your computer, but let 1 to 3 mistakes through unflagged in the first test. With sample values added, the local models got more columns right than with names only.

**How to use it.** You need no model to try the demo (see below). To run the agent on your own file, choose the model in `settings.json` and see "How to run it" at the end: you need Python, plus either Claude Code with a signed-in account or one of the three local programs already running.

## Try the demo
The demo is a set of web pages made from saved results. Nothing runs in your browser and no model is called.

1. Get the files. On the repository page click **Code**, then **Download ZIP**, and unzip it. Or clone the repository.
2. Double-click `docs\index.html` (use Chrome or Edge).
3. Click **Try it**, pick one of the four made-up client files, and review it: approve or edit each column, then export your choices as CSV.
4. Open **Our fields** to see the fields the agent matches against. You can rename, add or remove fields. This changes your review only. It does not re-run the agent.

GitHub shows `.html` files as code, so the pages cannot be opened straight from the repository page.

## The scenario
The scenario is made up. It is inspired by the kind of discovery work I did mapping client spreadsheets to enterprise software. All the data is fake: the schema, the clients and the parcels.

## Product decisions I made
* **Four buckets, not two.** "Fits a field" or "does not fit" is too blunt. A column that does not fit can be internal tracking only, a missing field, or an action, and each leads to a different follow-up.
* **A reporting rule decides what needs a real field.** A field printed on reports sent to others needs a real field. Information used only for internal tracking can be a custom field.
* **A person always confirms.** The agent only proposes, so a wrong answer never goes through on its own.
* **Flag a column when the model asks or its confidence is below 70%.** This is how the agent says "check this one". Confidence is how sure the model says it is. It is not a measured accuracy.
* **Column names only by default.** It is the more private choice. Sample values are optional.
* **`record_id` is never taken from a client file.** The system creates it.
* **I chose the answer keys and the test rules.** The agent code never reads the answer key, so the agent cannot read the test answers.

## How it works
* **The four buckets.** `match` means the column fits an existing field. `custom_field` is extra information used only for internal tracking. `new_field` needs a real field that does not exist yet. `new_feature` is an action, where something has to happen.
* **Headers only by default.** For privacy, the model gets only the column names. You can choose to add 5 sample values per column. A local model keeps this data on your computer. Claude receives it online.
* **Reporting rule.** A field printed on reports sent to others needs a real field. Information used only for internal tracking can be a custom field.
* **Reportable fields.** A list of the fields that reports use today is the source of truth. The model uses it to judge what kind of information gets reported.
* **Identifier rule.** When it cannot tell whether an ID column is the client's own reference or the project number, the model gives its best guess and asks the client.
* **Human in the loop.** A column is flagged for a person when the model asks for help or its confidence is below 70%.

## Results
Each number is an average of 3 runs. "Mistakes not flagged" matters most: it counts wrong answers that no person would be asked to check.
Versions used: Strata app 0.2.44 and engine 0.1.83, Basalt 0.10.0, Unsloth 0.1.9.42-beta, Claude Sonnet 5.6 through Claude Code 2.1.358. Tested on Windows only.
### First test: 3 files, 51 columns, before the identifier rule
The trivial baseline is not a model. It is what you would score by getting every match right and calling everything else `custom_field`.
| Setup | Sent to the model | Right bucket (of 51) | Right field (of 36) | Mistakes not flagged | Columns flagged |
| --- | --- | --- | --- | --- | --- |
| Trivial baseline | no model | 43 | 36 | 8 | 0 |
| Strata (local) | Names only | 42.0 | 36.0 | 2.0 | 10.3 |
| Strata (local) | Names and values | 44.3 | 36.0 | 2.0 | 9.3 |
| Basalt (local) | Names only | 41.3 | 36.0 | 2.0 | 11.0 |
| Basalt (local) | Names and values | 45.3 | 36.0 | 2.0 | 10.3 |
| Unsloth (local) | Names only | 43.0 | 36.0 | 3.0 | 9.0 |
| Unsloth (local) | Names and values | 45.0 | 36.0 | 1.0 | 13.0 |
| Claude (online) | Names only | 41.0 | 36.0 | 0.0 | 15.0 |
| Claude (online) | Names and values | 42.7 | 36.0 | 0.0 | 13.3 |
The baseline is a high bar for buckets. With column names only, no model beat it on right bucket (Unsloth tied it). Claude did not beat it with or without sample values. The local models beat it only with sample values, by 1.3 to 2.3 buckets. The difference is that the baseline never asks for help, so all its mistakes go unnoticed.

**How to read this:** a higher "right bucket" is better, and a lower "mistakes not flagged" is better. "Columns flagged" is how often the model asked a person. A model that asks more is safer, even when its "right bucket" score is lower.

### The identifier rule: before and after
I added the rule, then tested it on a fourth file that the models had not seen. I ran this test on Basalt and Claude. Each cell reads "before to after".
**Fourth file (new)**
| Setup | Sent to the model | Unsure columns flagged (of 3) | Mistakes not flagged | Right bucket (of 18) | Columns flagged |
| --- | --- | --- | --- | --- | --- |
| Basalt (local) | Names only | 1.0 to 3.0 | 2.0 to 0.0 | 16.0 to 15.7 | 2.0 to 6.0 |
| Basalt (local) | Names and values | 1.0 to 2.7 | 3.0 to 1.0 | 14.0 to 14.3 | 2.0 to 5.7 |
| Claude (online) | Names only | 3.0 to 2.7 | 0.0 to 0.0 | 17.3 to 16.0 | 8.0 to 8.0 |
| Claude (online) | Names and values | 3.0 to 2.7 | 0.0 to 0.0 | 17.7 to 17.0 | 7.7 to 7.3 |

**How to read this:** the rule worked if "unsure columns flagged" went up and "mistakes not flagged" went down. Basalt did both. Claude already asked about the unsure columns, so it had little to gain.

**First 3 files (to check nothing broke)**
| Setup | Sent to the model | Right bucket (of 51) | Mistakes not flagged | Columns flagged |
| --- | --- | --- | --- | --- |
| Basalt (local) | Names only | 41.3 to 41.3 | 2.0 to 0.3 | 11.0 to 12.3 |
| Basalt (local) | Names and values | 45.3 to 43.0 | 2.0 to 0.0 | 10.3 to 12.0 |
| Claude (online) | Names only | 41.0 to 40.7 | 0.0 to 0.0 | 15.0 to 15.0 |
| Claude (online) | Names and values | 42.7 to 42.3 | 0.0 to 0.7 | 13.3 to 12.3 |

**How to read this:** this table is a safety check. Small drops in "right bucket" and any rise in "mistakes not flagged" are the cost of the rule.

On the new file, the rule helped Basalt: it asked about more of the unsure columns and made fewer mistakes without flagging them. It did not help Claude, which already did this and slipped slightly.
It also had a cost. On the first 3 files with values, Basalt lost about 2 right buckets, and Claude went from no unflagged mistakes to less than 1 per run.

## Limits
* The data is small: 3 fake files plus 1 unseen file.
* The local runs use temperature 0, so 3 runs are close to one sample.
* The 3 local engines run different versions or compressed formats of the Qwen model. A difference may come from the model version and not the engine.
* I wrote the identifier rule knowing what the fourth file would test.
* The answer keys are my own decisions. The key for the fourth file was drafted with help from Claude, which is also one of the models tested, and reviewed by me.
* Claude Code built the fake files, and Claude is also one of the models tested.
* The demo pages show one saved Claude run for each file. They are for exploring the idea, not new test results.

## How I used AI
I decided the design, the rules and the answer keys. Claude Code wrote the code. I reviewed each change. One script edit skipped that step by mistake. I found it, reviewed it afterwards, and added a rule to stop it happening again. The agent code never reads the answer key. Only `score.py` does, after the runs.

## How to run it
You need Python (tested with 3.15, other recent versions may work but are not checked). Commands are for Windows. Open a terminal in the project folder, then run:
```
python -m venv .venv
.venv\Scripts\pip install openpyxl
```
`settings.json` as shipped uses Claude (`"model": "claude"`). So you need Claude Code with a signed in account. To use a local model instead, change it to `"local"` and start one of the three local engines first (see "The models are a setting, not a rule"). Then map one file:
```
.venv\Scripts\python mapping_agent.py samples\client_a_maple_demo.xlsx
```
The run prints the result and saves a review page in `reports\`. Open that page in Chrome or Edge. To score the saved results without calling a model:
```
.venv\Scripts\python score.py --saved
```
To rebuild the demo pages in `docs\` from the saved results:
```
.venv\Scripts\python make_report.py --site
```
