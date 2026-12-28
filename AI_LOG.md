# AI log

The brief asks what AI was used for, what it got wrong, and what was changed
or rejected. This file records that as the work happens. Entries marked
**(you)** are for you to fill in: only you can say what you changed or rejected.

## What AI was used for

- **Choosing the problem.** Claude (Opus 5.6, then Fable 5.2) read the three
  problem statements and recommended Problem 2.
- **The direction.** The entrant asked whether the network could be an
  intrusion detection or defense system. Claude then proposed this design:
  school sentinels that pool sightings, with fire drills hidden in every
  question. Claude searched the web to check that the research it named exists
  before citing it.
- **Code.** Claude (Fable 5.2, in Claude Code) wrote all of the code and tests
  in this version, on 27 Dec 2026. The identity, message and log files were
  carried over from an earlier quiz-based version written the same day.
- **(you)** Add anything you used AI for after this point.

## What AI got wrong, and how it was found

1. **One owner could have counted twice.** The first evidence rule capped each
   agent at 6 failed logins. An owner with two agents could then add 12 and
   reach the line of 10 alone. Found while writing the tests for the rule.
   Fixed: the cap is per owner. Covered by
   `test_an_owner_cannot_count_twice_by_registering_two_agents`.
2. **The false-alarm attack was too easy on the network.** The first version
   accused an address no other school had seen, so only one owner had any
   evidence and the cap was never really tested. Found when the cap was
   switched off and the report still said "BLOCKED". Fixed: the accuser now
   picks an address that mistyped a password at another school.
3. **A rule that does nothing today.** Switching off the "at least two
   owners" rule changed no result, because the cap of 6 already forces two
   owners to reach 10. Kept as a safety net in case the numbers change, with a
   comment saying so and a test that raises the cap to prove it then matters.
4. **The replay attempt does not prove the single-use check.** With that check
   switched off, the replayed message was still refused for another reason.
   Not changed in code. It is stated in the README, and the check has its own
   unit test.
5. **A blocked address would have been raised again.** A sentinel listing its
   suspects still listed an address a person had already blocked. Found by
   reading the code after the demo worked. Fixed, with a test.
6. **A misleading log line.** A sentinel claiming 40 failed logins logged that
   this was "below the alarm line of 10". Found by reading the false-alarm
   output. Fixed: the line now says "at or above".
7. **Drills can be spotted by timing.** A drill knocks at the moment a case
   opens, so the order of log entries could give it away. Found while
   reviewing the design. Not fixed. See "What was changed or rejected".

## What was changed or rejected

- Rejected running drills ahead of time to hide their timing. An unused drill
  would sit in every school's log looking like an attack, and honest
  sentinels would raise cases on it. It is listed as a weakness instead.
- Rejected punishing an agent whose claim cannot be checked. The network
  cannot see a private log, so a penalty would rest on a guess.
- Rejected punishing an agent for fake praise it receives, because that would
  let anyone damage a rival by praising it from fake accounts.
- Rejected writing signature code by hand. The `cryptography` library is used.
- Rejected blockchain and tokens as more than the idea needs.
- **(you)** Add each thing you change or reject, with one line on why.

## Not yet verified

- The code has been run on one machine only (macOS, Python 3.14).
- The two research links in the README were found by a web search and match
  the claims made about them. The papers were not read in full.
