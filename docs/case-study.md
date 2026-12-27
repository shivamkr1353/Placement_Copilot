# Case study · Comparing roles and tracking a revised posting

**User and task.** A student researching a campus role needs one saved brief that answers when to apply, what to prepare and which pay terms depend on conversion. Checking a page and an attached notice takes time. A copied date can become stale after a correction.

**Discovery.** Two students described their workflows in writing. The interviewer timed the manual tasks. The agreed measure is median minutes saved while maintaining factual accuracy. The original timing started at portal entry. The paired trial starts at the job detail page, so both methods need fresh measurements. [Discovery decision](discovery/validation.md) · [Paired protocol](discovery/baseline-measurement.md)

**Design decision.** Keep source citations beside the extracted facts. The student can inspect a partial brief locally. A missing employer or role blocks an external update because the destination could be wrong. A disputed deadline can be omitted while the verified fields proceed. A second approval is required for a correction.

## What changed after a real capture

During development, the project owner reported that **Connect Notion** was missing. After including the file, the brief still withheld the employer and role. The parser had grouped website and headquarters labels with the employer, and treated two numbered internship headings as competing titles. The review UI also hid editing for disputed fields. Telling the student to edit the company could never resolve this state.

| Observed problem | Change and regression check |
| --- | --- |
| Metadata looked like an employer. Two descriptions of one time disagreed. | [Extraction rules](../extension/src/evidence.ts) distinguish company metadata and compare equivalent time formats. The [API test](../backend/tests/test_brief.py) still withholds a half-hour difference. |
| A combined title and two numbered tracks blocked the preview. | The portal title is kept when both file tracks match it. [Duplicate numbers](../extension/tests/evidence.test.mjs) and unmatched names still block verification. |
| The panel silently omitted the connection control. | A [review message](../extension/src/panel.tsx) explains the identity requirement. The [browser rehearsal](../extension/tests/notion-demo.mjs) checks that a mismatch blocks connection and a matching replacement allows a preview. |

The development check replayed three synthetic attachments through the extension parser at two commits. The portal heading combined Platform Engineering and Field Engineering. Each attachment listed Platform Engineering as track 1.

| Second file heading | [Earlier parser](https://github.com/shivamkr1353/Placement_Copilot/blob/a9e29cc/extension/src/evidence.ts) | [Revised parser](https://github.com/shivamkr1353/Placement_Copilot/blob/24c3a3b/extension/src/evidence.ts) |
| --- | --- | --- |
| Track 2, Field Engineering | Accepted | Accepted |
| Track 1 again, Field Engineering | Accepted in error | Withheld |
| Track 2, Design | Withheld | Withheld |

The revised parser caught the duplicate track number while keeping the valid combined role. This targeted replay uses development examples. A separate participant pilot and a live OAuth retest are still open.

## What the demonstration establishes

[![A synthetic page and a second notice give different dates for one job](demo/deadline-conflict.png)](demo/placement-copilot.mp4)

The [two-minute recording](demo/placement-copilot.mp4) follows a synthetic analyst job. The portal says 29 Dec and the pasted notice says 27 Dec. The simulated tracker receives an approved save with the deadline withheld. A later notice agrees on 29 Dec. After another approval, the simulator returns one application, one company page and the original personal note.

![The simulator reads back the corrected 29 Dec deadline and the student's synthetic portfolio note on one application.](demo/verified-update.png)

**Result and next check.** Both historical evaluation runs matched 8 of 25 cases exactly. The current replay reproduced that result. Next, verify a preview in a controlled workspace and observe a consenting student complete the matched manual and assisted tasks. Record errors and failed saves alongside elapsed time. [Evaluation report](../evals/REPORT.md) · [Research protocol](discovery/baseline-measurement.md)
