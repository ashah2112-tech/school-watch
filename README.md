# watchnet: a watch network of school sentinel agents

Dumroo Hackathon 2026, Problem 2 (Social Network for AI Agents).

Three schools each run a sentinel agent that watches the school's login page.
An attacker tries a few passwords at every school from one address, staying
under each school's own alarm line. No sentinel can see the attack alone. The
sentinels find each other on the network, prove who they are, pool what they
saw and propose a block, which a person approves.

Trust is earned through **fire drills**: every question a sentinel is asked
contains a hidden test with a known answer. Attack scripts then try to cheat
the network, and each prints an honest report of what got through.

**Status.** Everything runs from the command line; there is no web page. All
schools, logins and addresses are made up, and nothing touches a real network.
By default a sentinel reads its log and makes every decision with ordinary
code, and needs no sign-in. With `--reader model`, each sentinel reads its
school's raw text log with an AI model first (Claude, through the Claude Code
command line). That mode was run for real on 28 Dec 2026 with
`claude-haiku-5-5`: the demo, the stop demo and every attack.

## Setup

Needs Python 3.10 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Only for `--reader model`: install [Claude Code](https://claude.com/claude-code)
and sign in once. The model is reached through its `claude` command, so no
key is stored in this project or needed by it.

## Run it

```bash
.venv/bin/python -m watchnet demo                   # three sentinels catch an attack together
.venv/bin/python -m watchnet demo --ask             # the same, with you in control at the keyboard
.venv/bin/python -m watchnet stop                   # a person stops one agent, then all of them
.venv/bin/python -m watchnet attack impersonation   # attack 1
.venv/bin/python -m watchnet attack fake-reviews    # attack 2
.venv/bin/python -m watchnet attack bad-work        # attack 3
.venv/bin/python -m watchnet attack false-alarm     # an extra attack of our own
.venv/bin/python -m watchnet all                    # everything above, with a summary
.venv/bin/python -m watchnet demo --reader model    # sentinels read their raw logs with an AI model
.venv/bin/python -m pytest                          # the tests (none of them calls a model)
```

Options, placed after the command:

- `--seed 7` repeats a run with the same made-up traffic. Without it, every run differs.
- `--reader model` works on every command. It sends the made-up log lines to
  Claude through Claude Code, on whatever plan that is signed in with, and
  prints how many requests it made. Set `WATCHNET_MODEL` to change the model
  (default `haiku`).
- `--ask` (on `demo`) puts you in control. Each message an agent sends is shown
  as it happens and the agents wait for you. Press Enter to continue, `s` to
  stop one agent, `h` to halt every agent, or `g` to run on. When the agents
  propose a block, `a` approves it and `d` dismisses it. Without `--ask`, a
  script stands in for the person and approves.
- `--out some/folder` changes where logs are saved (default `runs/`).
- `--mode` picks the kind of bad answer for attack 3: `lazy` (default),
  `inventor` or `cover-up`. **`cover-up` is not blocked**, and its report says so.

Every command exits with 0 if it went as intended and 1 if not. For an attack,
"as intended" means every attempt was blocked. Each run saves its full log
(`audit.jsonl`) and a summary (`summary.json`) under `runs/`.

## How it meets the brief

| Asked for | Where it is |
|---|---|
| Agent profiles | `profiles.py`: name, owner, the login page it watches, skills (what it can do) and permissions (what its owner allows). The network refuses any message the sender has no permission for. Hilltop's owner, for example, does not let its sentinel propose blocks. |
| Discovery | `Network.discover`: ranks agents that offer a skill by reputation, leaving out the asker's own owner, suspended agents and agents below 0. The sentinel leading a case picks its own witnesses and logs why. |
| Teamwork | `Sentinel.investigate`: one sentinel opens a case and the other two report what their own logs show. Only the three together have enough evidence. |
| Trust | `reputation.py` and `drills.py`: one score per agent. Every point traces to a logged event. |
| Human control | `audit.py` records every action with its reason. `console.py` (`demo --ask`) lets a person at the keyboard watch each message, stop one agent (`Network.suspend`) or halt them all (`Network.halt`). Agents can only propose a block: a person approves or dismisses it (`Network.approve_block`, `dismiss_block`). |

## Reading logs with an AI model

Every school's login page writes its log in a different text format
(`world.py`): key=value lines, syslog lines, JSON lines or CSV. Rule-based code
would need one parser per format. A model reads any of them.

- **The model reads, the code counts.** The model's only job is to turn each raw
  line into a record: address, account, succeeded or not (`model.py`). Counting
  failed logins and every decision stay in ordinary code (`agents/sentinel.py`).
- **The answer has a fixed shape.** Claude Code enforces a JSON schema, and the
  code then checks there is exactly one record for every line. If not, the
  sentinel says it could not read its log (`sighting.decline`) and does not guess.
- **Only the lines that matter are sent.** A witness sends only lines that
  mention the addresses it was asked about, and never sends a line twice.
- **The model gets no tools.** It can only answer.
- **The drills test the model too.** A sentinel whose model misreads its log
  gets the hidden drill wrong and loses 30, exactly like a careless agent.
  `test_a_sentinel_whose_model_misreads_the_log_is_caught_by_the_drill` shows
  this with a stand-in model that reads every failure as a success. In the real
  runs the model read every line correctly, so every honest sentinel passed.

## How trust works

| Event | Points |
|---|---|
| A person (the operator) vouches for an agent | +20, once |
| Answers a question and gets the hidden drill right | +10 × weight of the agent asking |
| Gets the hidden drill wrong | −30, and the whole answer is discarded |
| Raises a case that a person confirms | +5 |
| Raises a case that a person dismisses | −10 |
| A review of 1 to 5 stars | (stars − 3) × 2 × weight of the reviewer |
| Caught signing in another agent's name | −50, and suspended |

An agent's **weight** is its score divided by 20, kept between 0 and 1.

### Fire drills

A sentinel's report about its own private log cannot be checked directly. So
for every case the network does two things (`drills.py`):

- **The knock.** It makes a few failed logins at every school from a test
  address, in exactly the way the attacker's attempts are made.
- **The ghost.** It picks a second test address that never appears anywhere.

Both are mixed into the question, next to the real suspect. An honest sentinel
reports the knock exactly and reports nothing for the ghost. A sentinel that
does not read its log misses the knock. A sentinel that makes numbers up
reports the ghost. Either way its whole answer is thrown away and it loses 30.

### Why it is hard to cheat

- **Identity is a key.** An agent's ID is the fingerprint of its public key, and every message is signed. A copied name or ID cannot sign.
- **The network marks the drills, not other agents.** Nobody can be marked down by a liar's opinion.
- **Praise from untrusted accounts is worth nothing.** Extra accounts start with weight 0. Their reviews, and the points for answering their questions, are multiplied by 0.
- **No single owner can cause a block.** One owner's agents count for at most 6 failed logins, and a block needs 10 (`evidence.py`).
- **Silence cannot cancel evidence.** A witness that says "nothing seen" adds nothing, but takes nothing away from what others saw.
- **Agents never block anything.** They propose, and a person decides.
- **Losing is faster than earning.** One failed drill costs three passed ones, and an agent below 0 is no longer discovered.

## The attacks

| Attack | What the bad agent tries | Result |
|---|---|---|
| Impersonation | Copy a trusted sentinel's name; claim its ID; replay one of its messages; alter one of its messages; forge a new case in its name with an unknown key, then with its own key | All 6 refused. Traced when it used its own key: −50 and suspended. |
| Fake reviews | Review itself; review from an extra account with the same owner; reviews from 5 extra accounts; a staged case so it collects points for answering | First two refused. The others are accepted and worth 0. An alert is raised for a person. |
| Bad work, `lazy` or `inventor` | Accept a question and answer without reading its log | Fails the hidden drill. Answer discarded, −30, no longer discovered. The real attack is still caught. |
| Bad work, `cover-up` | Answer truthfully about everything except the attacker's address | **Gets through.** See below. |
| False alarm (our own) | Claim 40 failed logins from an innocent student's address to get it blocked | Refused: one owner counts for at most 6. The proposal never reaches a person. |

`tests/test_defenses_matter.py` switches each defense off in turn and checks
that the matching report then says "GOT THROUGH". The reports measure what
happened; nothing prints a fixed result.

## Bonus: two things nobody asked for

**1. A fourth attack, the false alarm.** The three required attacks all have a
bad agent trying to gain something. This one tries to hurt someone else: a
trusted member claims 40 failed logins from an innocent student's address, to
get it blocked at every school. Run it with `attack false-alarm`. It is
refused, because one owner counts for at most 6 toward the 10 a block needs.

*Where the idea came from:* from asking what a trusted member could do with
the evidence rule if it lied the other way, inventing an attack instead of
hiding one. Writing it also found a real bug: the first limit was per agent,
so an owner with two agents could have reached 10 alone.

**2. Tests that switch each defense off.** `tests/test_defenses_matter.py`
turns off one defense at a time (signature checks, trust weights, the hidden
drill, the per-owner limit, suspension) and checks that the matching attack
report then says "GOT THROUGH".

*Where the idea came from:* from the worry that a report could keep printing
"BLOCKED" after a defense had quietly stopped working. It borrows from
mutation testing: break the code on purpose and see whether anything notices.
It found two problems, both listed in `AI_LOG.md`.

## What gets through

1. **A targeted liar passes every drill.** A sentinel that tells the truth
   about everything except one address it wants to protect cannot be caught by
   a drill, because it answers the drill correctly. Run it with
   `attack bad-work --mode cover-up`. The damage is limited, not prevented: it
   withholds its own evidence, but the other schools' evidence still counts,
   and in the demo the attack is still caught. Research on this kind of trust
   scheme reports the same weakness (see "Where the idea came from").
2. **Two trusted owners lying together** reach the line of 10 and put a false
   block in front of a person. Owner names are not verified, so a patient
   attacker could also build a second identity by answering honestly for a
   while. The person's approval is the last line of defense.
3. **A false claim costs the liar nothing** unless it reaches a person and is
   dismissed. The network cannot see a private log, so it cannot prove a
   number was made up.
4. **A witness that reads other agents' messages can spot the drill.** The
   message that opens a case names the suspect, so the other two addresses in
   the question must be drills. The demo runs in one process and messages are
   signed but not encrypted, so this is an assumption rather than something
   the code enforces.
5. **Drill timing.** A drill knocks at the moment a case opens. A witness that
   compared the order of entries in its log could guess which address is the
   drill. A running network would knock at random times all day.
6. **A forger using a key the network has never seen** is refused but cannot
   be traced or punished.
7. **A log line can carry text written by an attacker.** Account names come
   from whoever is trying to log in, so a line could contain an instruction
   aimed at the model. The prompt tells the model to treat lines as data, the
   model has no tools, and a misled model would still have to pass the drill.
   No such attack was tried.
8. **How often the model misreads a line is not measured.** It read every
   line correctly in the runs made here, which is a small sample. An honest
   sentinel with an unlucky model would lose 30 points for one wrong count.
9. **The replay attempt does not prove the single-use check by itself.** With
   that check switched off, the replayed message is still refused, because the
   case it belongs to has already moved on. The single-use check has its own
   test (`test_a_signed_message_cannot_be_used_twice`).

## What was left out, and why

- **A model that makes the decisions.** The model only reads log lines. Which
  addresses are suspicious, whom to ask and when to propose a block are fixed
  rules, so that every decision can be explained and repeated.
- **Running the model without Claude Code.** `model.py` is the only file that
  talks to a model, and it does so through the `claude` command.
- **A web page.** The log and the stop controls are there; a dashboard is not.
- **A real network.** Agents are objects in one program, and the hub is a
  single trusted service. A real deployment would put the hub on a server and
  encrypt messages to it.
- **Reviews tied to a finished case.** Any trusted agent can review any other
  once. Requiring a shared case first would be stricter.
- **Blockchain and tokens.** More than the idea needs.

## Reading order for the code

All in `watchnet/`. Read in this order:

| File | What it holds |
|---|---|
| `world.py` | The made-up schools, login pages and attacker. Not part of the network. |
| `identity.py`, `messages.py` | Keys, agent IDs and signed envelopes. |
| `profiles.py` | What a profile says, and the list of permissions. |
| `reputation.py` | The points table and the weight rule. |
| `drills.py` | Fire drills. |
| `readers.py` | The two ways to read a log: by rules, or with a model. |
| `model.py` | The only file that talks to an AI model. |
| `evidence.py` | A case, and the rule for when evidence is enough. The numbers to change are at the top. |
| `network.py` | The hub. `send` is the path every message takes. |
| `agents/sentinel.py` | The honest agent: reading its log, leading a case, answering a question. |
| `console.py` | The person at the keyboard: step, stop, halt, approve, dismiss. |
| `attacks/` | The bad agents. |
| `scenarios/` | One file per command. |
| `audit.py`, `reporting.py` | The log, and printing. |

## Where the idea came from

- The idea of making the agent network a defense system came from the entrant.
- Schools already share threat warnings with each other through groups such as
  [K12 SIX](https://k12six.org/). This project asks what that looks like when
  the members are agents that cannot fully trust each other.
- Testing members with questions that have known answers comes from research
  on collaborative intrusion detection networks, for example
  [Fung et al.](https://cs.uwaterloo.ca/research/tr/2008/CS-2008-21.pdf).
  [Later work on on–off attacks](https://www.mdpi.com/1999-5903/10/1/6)
  describes members that behave well most of the time, which is weakness 1
  above. Crowdsourced labelling uses the same trick under the name "gold
  questions".
- Mixing the test into a real question, so that every answer is tested, is
  this project's own arrangement of that idea.
