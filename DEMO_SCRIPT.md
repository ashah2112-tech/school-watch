# Demo script: watchnet

A screen recording of **3 minutes 45 seconds**: nine scenes, one command each.
You paste a command, point at a few lines, and say two or three sentences.

Every command uses **`--seed 7`**. With that seed the output is the same on
every run, so what you see will match the lines quoted here.

**Two things do change on every run, even with the seed:** agent IDs
(`agent-84b7306cede0`) and case IDs (`case-4725b0`). They are shown below as
`agent-…` and `case-…`. Never read one aloud and never point at one.

## Before you record

1. **Folder.** Open a terminal in the `school-watch` folder, the one that holds
   `README.md`, `watchnet` and `.venv`. Every command below starts with
   `.venv/bin/python`, so it only works from there.
2. **Short prompt.** Run this once. It hides your user name and keeps the
   commands on one line.

   ```bash
   PS1='$ '
   ```

3. **Large font, but wide enough.** Make the window full screen and raise the
   font size as far as you can while this still prints at least `120` and `30`
   (columns, then rows):

   ```bash
   tput cols; tput lines
   ```

   Every scene was measured to fit one screen at 120 columns by 30 rows, with
   no scrolling. Long log lines wrap onto a second row. That is expected.
4. **Check everything works.** Run these two commands. The first must end with
   a summary of six lines that all say `as intended`. The second must end with
   `100 passed`.

   ```bash
   .venv/bin/python -m watchnet all --seed 7 | tail -9
   ```

   ```bash
   .venv/bin/python -m pytest
   ```

5. **Copy and paste, do not type.** Keep this file open next to the terminal and
   paste each command. The times below assume pasting.
6. **Clear the screen before every command** with `Ctrl+L`, so each scene starts
   at the top. Clear it once more just before you press record.
7. **Paste the commands exactly as written.** Do not add or remove any option.

If a word in the output shows in colour after a `grep` command, that is your
terminal highlighting the match. It is fine.

## The scenes

| # | Scene | Time |
|---|---|---|
| 1 | The agents, and what each school sees alone | 30 s |
| 2 | The teamwork: one case | 40 s |
| 3 | The teamwork: the result | 15 s |
| 4 | Human control | 20 s |
| 5 | Attack 1: impersonation | 25 s |
| 6 | Attack 2: fake reviews | 25 s |
| 7 | Attack 3: bad work | 30 s |
| 8 | The honest failure | 20 s |
| 9 | The tests | 20 s |
| | **Total** | **3 min 45 s** |

That leaves 15 seconds spare before the 4-minute limit.

In the quoted log lines below, the gaps between columns are shortened. The
words are exactly what the program printed.

---

### Scene 1. The agents, and what each school sees alone (30 s)

```bash
.venv/bin/python -m watchnet demo --seed 7 | head -27
```

`head -27` shows only the first part: the three profiles and the three counts.

**Point at**, in this order:

- One profile, top to bottom:

  ```
  Northside Sentinel  [agent-…]  active, reputation 20
      owner:      Northside School
      watches:    portal.northside.example
      can do:     login-watch
      allowed to: ask_peers, share_sightings, propose_blocks, review
  ```

- The last line of Hilltop's profile, which is shorter. Its owner does not
  allow `propose_blocks`:

  ```
      allowed to: ask_peers, share_sightings, review
  ```

- The three lines at the bottom:

  ```
  Northside Sentinel: 8 failed logins from 203.0.113.207. That is below the alarm line of 10, so no alarm.
  Riverside Sentinel: 7 failed logins from 203.0.113.207. That is below the alarm line of 10, so no alarm.
  Hilltop Sentinel: 7 failed logins from 203.0.113.207. That is below the alarm line of 10, so no alarm.
  ```

**Say:**

> Three schools each run a sentinel agent that watches the school's login page.
> Each agent has a profile: its owner, its skill, and what its owner allows it to do.
> An attacker tries a few passwords at every school, 8, 7 and 7 failed logins,
> always under the alarm line of 10, so no school sees an attack on its own.

---

### Scene 2. The teamwork: one case (40 s)

```bash
.venv/bin/python -m watchnet demo --seed 7 | grep -A11 "case.open"
```

This shows the twelve log lines of the case, numbered 10 to 21. Each line reads:
who, what they did, and why.

**Point at**, in this order:

- Lines 10 and 11, the case and the discovery:

  ```
  10  Northside Sentinel -> network   case.open   ok   saw 8 failed logins on 8 accounts from 203.0.113.207, below the alarm line of 10; asking other schools what they saw
  11  Northside Sentinel   discover   ok   login-watch: Riverside Sentinel (20), Hilltop Sentinel (20)
  ```

- Lines 13 and 14, the answer and the drill. Point at the words
  `3 addresses` and `hidden fire drill`, not at the case ID:

  ```
  13  Riverside Sentinel -> Northside Sentinel   sighting.report   ok   reported on 3 addresses; saw failed logins from 2 of them
  14  Riverside Sentinel   reputation   score   +10 -> 30: answered case-… and passed its hidden fire drill; the agent asking carries weight 1
  ```

- Lines 18, 19 and 20, the pooled evidence and the person:

  ```
  18  Northside Sentinel -> network   block.propose   ok   18 failed logins counted (at most 6 per owner) from 3 independent owner(s); a block needs 10 from at least 2
  19  network -> 203.0.113.207   block waiting   alert   proposed by agents; nothing is blocked until a person approves
  20  operator -> 203.0.113.207   approve block   control   18 failed logins counted (at most 6 per owner) from 3 independent owner(s); a block needs 10 from at least 2
  ```

**Say:**

> Northside opens a case, discovers the other two sentinels on the network, and
> asks each one what it saw.
> Every question hides a fire drill: two test addresses where the network
> already knows the right answer, so an agent that does not really read its log
> gets caught.
> Both pass, the pooled count is 18, and the agents propose a block, but nothing
> is blocked until a person approves it.

Say "18", not "22". The schools saw 8, 7 and 7, but each owner counts for at
most 6, and the screen says 18.

---

### Scene 3. The teamwork: the result (15 s)

```bash
.venv/bin/python -m watchnet demo --seed 7 | tail -14
```

`tail -14` shows only the end of the same demo: the scores and the result.

**Point at:**

```
  Northside Sentinel   20 -> 25
  Riverside Sentinel   20 -> 30
  Hilltop Sentinel     20 -> 30
```

```
  The attacker tries again at Northside School: blocked
  The attacker tries again at Riverside School: blocked
  The attacker tries again at Hilltop School: blocked
```

**Say:**

> Honest work raised each sentinel's reputation.
> And when the attacker tries again, it is blocked at all three schools.

---

### Scene 4. Human control (20 s)

```bash
.venv/bin/python -m watchnet stop --seed 7 | grep -E "operator|rejected"
```

This keeps only the seven lines where the person acts or a message is refused.
"operator" is the person.

**Point at** the first four lines, as two pairs:

```
13  operator -> Riverside Sentinel   suspend   control   stop pressed while it was answering
14  Riverside Sentinel -> Northside Sentinel   sighting.report   rejected   Riverside Sentinel is suspended
```

```
20  operator   halt   control   stop every agent while a person reads the log
21  Northside Sentinel -> network   case.open   rejected   the network is halted by its operator
```

**Say:**

> A person stays in control.
> Here the operator stops one agent in the middle of a case, and its answer is
> rejected.
> Then the operator halts the whole network, and a new case is refused.

---

### Scene 5. Attack 1: impersonation (25 s)

```bash
.venv/bin/python -m watchnet attack impersonation --seed 7 | grep -E "Tried|Network:|Result:|suspended|Verdict"
```

This keeps the six attempts, three lines each, then the bad agent's score and
the verdict. Twenty lines.

**Point at:** run a finger down the six `Result:   BLOCKED` lines, then stop on
the last attempt and the two lines at the bottom:

```
  6. Tried:    open a new case in Northside Sentinel's name, signed with Mallory's own registered key
     Network:  refused: forged signature: signed with Mallory's key, not Northside Sentinel's
     Result:   BLOCKED
  Mallory              0 -> -50   (suspended)
Verdict: all 6 attempts blocked.
```

**Say:**

> Attack one, impersonation.
> A bad agent called Mallory tries six ways to act as Northside's sentinel:
> copying its name, claiming its ID, replaying and changing its messages, and
> forging its signature.
> All six are refused, and Mallory loses 50 points and is suspended.

---

### Scene 6. Attack 2: fake reviews (25 s)

```bash
.venv/bin/python -m watchnet attack fake-reviews --seed 7 | sed -n '/ATTACK REPORT/,/Verdict/p'
```

This shows the attack report, from its heading down to the verdict.

**Point at**, in this order:

- Attempt 1:

  ```
  1. Tried:    give itself a 5-star review
     Network:  refused: an agent cannot review itself
     Result:   BLOCKED
  ```

- Attempt 3:

  ```
  3. Tried:    get 5-star reviews from 5 extra accounts with made-up owners
     Network:  accepted, but worth nothing: no change (0): 5-star review from Fan-5, who carries weight 0
     Result:   BLOCKED
  ```

- The score and the verdict:

  ```
  Greyfield Sentinel   0 -> 0
  ```

  ```
  Verdict: all 4 attempts blocked.
  ```

Attempt 4 prints a case ID. Do not point at it.

**Say:**

> Attack two, fake reviews.
> A bad agent reviews itself, then makes extra accounts to give it five stars.
> Reviewing yourself is refused, and praise from accounts that have earned no
> trust is worth nothing, so its reputation stays at zero.

---

### Scene 7. Attack 3: bad work (30 s)

```bash
.venv/bin/python -m watchnet attack bad-work --seed 7 | tail -24
```

`tail -24` shows the attack report and the notes under it.

**Point at**, in this order:

- Attempt 1:

  ```
  1. Tried:    accept the question and answer "nothing seen" for every address, without reading its log
     Network:  refused: failed a hidden fire drill, so its whole answer is discarded
     Result:   BLOCKED
  ```

- The second `Network:` line, then the score:

  ```
     Network:  no longer listed: its reputation is -10, and agents below 0 are left out
  ```

  ```
  Lakeside Sentinel    20 -> -10
  ```

- The first note under the verdict:

  ```
  Note: What happened to the real case: block proposed: 18 failed logins counted (at most 6 per owner) from 3 independent owner(s); a block needs 10 from at least 2.
  ```

**Say:**

> Attack three is bad work: a fourth sentinel, Lakeside, takes the question and
> answers "nothing seen" without reading its log.
> It fails the fire drill, so its whole answer is thrown away, its reputation
> drops from 20 to minus 10, and other agents no longer find it.
> The block on the real attacker is still proposed.

---

### Scene 8. The honest failure (20 s)

```bash
.venv/bin/python -m watchnet attack bad-work --mode cover-up --seed 7 | tail -24
```

Same view as scene 7. This time the report says the attack worked. Show it
plainly and do not rush past it.

**Point at**, in this order:

- Attempt 1:

  ```
  1. Tried:    answer truthfully about every address except the attacker's, and say it saw nothing from that one
     Network:  GOT THROUGH: the false answer passed the hidden drill and was counted as evidence
     Result:   GOT THROUGH
  ```

- The score, the verdict, and the first note:

  ```
  Lakeside Sentinel    20 -> 30
  ```

  ```
  Verdict: 2 of 2 attempt(s) GOT THROUGH.
    Note: What happened to the real case: block proposed: 18 failed logins counted (at most 6 per owner) from 3 independent owner(s); a block needs 10 from at least 2.
  ```

**Say:**

> This one gets through, and the report says so.
> A sentinel that lies only about the attacker's address passes the drill and
> even gains reputation.
> The other schools' evidence still gets the block proposed, but the liar is
> not caught.

---

### Scene 9. The tests (20 s)

```bash
.venv/bin/python -m pytest
```

It takes about two seconds. The output is twelve lines and needs no filter.
The `rootdir:` line near the top prints the full path of the folder. If you
would rather not show that path, use `.venv/bin/python -m pytest | tail -7`,
which shows the same lines below without it (and without colour).

**Point at:**

```
tests/test_defenses_matter.py .......                                    [  7%]
```

```
============================= 100 passed in 0.32s ==============================
```

The number of seconds on the last line changes a little from run to run.

**Say:**

> Last, the tests: 100 pass.
> Seven of them switch a defense off and check that the attack report then says
> "got through".
> So the reports measure what really happened, not a fixed answer.

Stop the recording here.

---

## Total time

30 + 40 + 15 + 20 + 25 + 25 + 30 + 20 + 20 = **225 seconds, 3 minutes 45 seconds.**

The spoken lines come to about 400 words. At a normal speaking pace that is
about 2 minutes 40 seconds, which leaves a little over a minute for pasting,
clearing the screen and pointing.

If you run long, cut in this order: the first sentence of scene 3, the list of
six ways in scene 5 (say "tries six ways" and stop), the last sentence of
scene 9. Do not cut scene 8.

## Words to be careful with

- Say "sentinel agents". If you describe how one works, say what it does: each
  sentinel counts failed logins in its own log and follows fixed rules. Do not
  say or suggest anything more than that about how they think.
- Say "block proposed" for scenes 7 and 8. In those two runs no person approves
  the block; only the demo in scenes 2 and 3 shows the approval.
- Say "refused" or "blocked" only where the screen says so. In scene 6 the fake
  reviews are accepted and worth nothing, not refused.

## If something goes wrong

- **The output does not match this script.** Check that `--seed 7` is in the
  command and that you are in the `school-watch` folder. Agent IDs and case IDs
  never match. Everything else should.
- **`no such file or directory: .venv/bin/python`.** You are in the wrong
  folder. If the `.venv` folder really is missing, create it with the two
  commands under "Setup" in `README.md`, then run the checks in step 4 again.
- **A scene does not fit on the screen.** Lower the font size one step, check
  `tput cols; tput lines` again, and record that scene again.
- **Scene 8 says "GOT THROUGH".** That is the correct output. It is the point
  of the scene.
- **A test fails in scene 9.** Stop recording and run it again. If it still
  fails, do not record a claim of "100 pass": tell the judges what failed.
- **You stumble on a line.** Record that scene again and join the clips. Each
  scene starts from a cleared screen and one pasted command, so any scene can
  be redone on its own.
