# watchnet

**School sentinel agents that catch an attack none of them can see alone**

**Ayaan Shah** · Dumroo Hackathon 2026 · Problem 2, Social Network for AI Agents

**6–8** failed logins per school · **10** alarm line · **18** counted together · **126** tests pass

## 1. The design

Three made-up schools each run a sentinel agent on their login page. An attacker tries 6 to 8 passwords at every school from one address. Each school's alarm line is 10, so no sentinel sees an attack alone. One sentinel opens a case, **discovers** the others by skill and reputation, and asks what they saw. Every message is signed, and an agent's ID is the fingerprint of its key. One owner counts for at most 6 failed logins, and a block needs 10 from at least two owners. In the demo the three sentinels together count 18 and propose a block. Agents only propose: a person approves it, and can stop one agent or all of them. Every action is logged with its reason.

**Trust comes from fire drills.** Nobody can check a sentinel's private log. So every question hides two test addresses: one the network really knocked from, and one that appears nowhere. An honest sentinel reports the first exactly and nothing for the second. Pass: +10 × the asker's weight (its score ÷ 20, from 0 to 1). Fail: −30, and the whole answer is discarded. Each sentinel counts failed logins in its own log and follows fixed rules. With `--reader model` it first reads its raw log with an AI model (Claude); the drills test that reading too.

## 2. The attacks

Results from `python -m watchnet all` and `attack bad-work --mode cover-up`, run 28 Dec 2026. All 126 tests pass.

| Attack | What the bad agent tried | How the network responded | Its reputation |
|---|---|---|---|
| **Impersonation**<br>Blocked | 6 tries: copy a trusted name, claim its ID, replay a message, alter a message, forge with an unknown key, forge with its own key | All 6 refused. The last was traced, because the signature matched its own key. The unknown-key forgery could not be traced. | **0 → −50**, suspended. The victim's score did not change. |
| **Fake reviews**<br>Blocked | 4 tries: review itself, a review from a same-owner account, 5-star reviews from 5 extra accounts, a staged case to earn points | First two refused. The rest were accepted but worth 0: the extra accounts have weight 0. An alert was raised for a person. | **0 → 0.** Not punished, or anyone could hurt a rival with fake praise. |
| **Bad work** (lazy, inventor)<br>Blocked | Take a question, then answer "nothing seen" or made-up numbers without reading its log | Failed the hidden drill. Answer discarded. The real attack was still caught. | **20 → −10**, no longer discoverable. |
| **Bad work** (cover-up)<br>Got through | Tell the truth about everything except the attacker's address | **It got through.** It passes the drill, so its false answer was counted. The attack was still caught: "nothing seen" cannot cancel other schools' evidence. | **20 → 30.** It gained trust. |
| **False alarm** (my own extra)<br>Blocked | Claim 40 failed logins from an innocent address, alone and then with honest witnesses | No block either time: its 40 counted as 6. It never reached a person. | **20 → 20.** A private log cannot be proven false. |

**Not stopped.** Two trusted owners telling the same lie can put a false block before a person. A witness reading other agents' messages could spot the drill.

**Bonus, not asked for.** The false-alarm attack, and `tests/test_defenses_matter.py`, which switches each defense off and checks the report then says "GOT THROUGH". The idea comes from mutation testing: break it on purpose and see if anything notices.

## 3. What I left out, and why

I chose to build a small core that works before any extras. So these are missing:

- **A fix for the cover-up liar.** I did not solve it. Research on this kind of trust scheme reports the same weakness.
- **A real network or web page.** Agents are objects in one command-line program. Messages are signed, not encrypted.
- **Reviews tied to a finished case.** Any trusted agent can review any other once, with no shared case needed.

## 4. AI log

**Who did what.** I chose Problem 2 on Claude's recommendation. I proposed making the network an intrusion detection or defense system and chose to build the core before extras. Claude (in Claude Code) proposed the fire-drill design, checked the research it cited with a web search, and wrote all the code and tests.

**What AI got wrong** (4 of the 7 items in `AI_LOG.md`):

- **One owner could count twice.** The first limit was 6 per agent, not per owner. Found while writing tests. Fixed.
- **An attack that tested nothing.** With its defense switched off, the first false-alarm report still said "BLOCKED". Fixed: the liar now accuses an address another school also saw.
- **The replay attempt does not prove the single-use check.** With that check off, the replay is still refused for another reason. Not fixed; the README says so.
- **A blocked address would be raised again.** Found by reading the code after the demo worked. Fixed, with a test.

**Changed or rejected.** Rejected punishing a claim that cannot be checked, because the penalty would rest on a guess. Rejected running drills ahead of time, because unused drills would look like attacks in every log.
