# pr-review-map: risks with several fixes

## 1. Brief

> in the pr-review-map skill, I feel like I'm repeating myself — […] aren't those 2 the same?
> (the brief's Risks list and the "Decisions for you" cards, where three of four decisions restated a risk)

> risks and decisions are independent

> ah I get it now, risks are generic, needs fix, accept and so on, and decisions are more precise, right?

> (on the recommendation below, which the user asked for) I like it

## 2. Decisions

1. A finding is in one place only: a risk or a decision, never both. Risks and decisions are independent.
2. A risk that can be fixed in only one way stays as today: OK · Needs fix · Question.
3. A risk that can be fixed in several ways stays one item in the Risks list, with its severity and rank. Instead
   of "Needs fix" it offers the named fixes: OK · Fix: <option> … · Question (recommended by the agent, accepted by the user).
4. The recommendation and the cost of each option open in a detail under that risk line.
5. It is answered once and counted once, as a risk, in the progress line.
6. Decisions ("Decisions for you", "Author's choices") hold only trade-offs that are not risks.
7. `review` mode works the same way as `self`.

## 3. Assumptions — confirm

- **OK is always offered** on a risk with several fixes, even when every option is a fix. Reason: accepting a risk
  as it is is always an answer the reader can give.
- **The recommended fix is marked on its button** ("Recommended: Close"), as decision cards do today. Reason: keeps
  the recommendation visible without opening the detail.
- **Choosing a named fix counts as "Needs fix"** everywhere: `self` gate Not ready, `review` gate Request changes,
  listed under "Needs fix" / "Request changes" in Copy fix brief, Copy review, and Copy for GitHub, with the chosen
  fix named. Reason: a chosen fix is work still to do.
- **Copy PR description** names the chosen fix after the risk ("→ Close"), else the recommended one, as it does for
  decisions today. Reason: same rule as decisions.
- **Overlay key `n`** on a risk with several fixes picks the recommended fix; the other fixes are chosen with the
  buttons. Reason: one key per verdict stays simple.
- **A chosen fix is stored by its label, not its position**, and earlier verdicts (`ok`, `fix`, `q`) on existing
  pages stay valid. Reason: a reworded or reordered risk must not silently change the reader's answer.

## 4. Out of scope

- Changing how decisions that are not risks are rendered or answered.
- Changing the risk severity rubric or the 7-risk limit.
- A hint for what Question does (discussed; a separate small fix).

## 5. Changes
