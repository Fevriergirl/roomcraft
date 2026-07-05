# Prompt 06 — Synthesis

**Inputs:** the winning candidate plan, both critics' outputs (including the
synthesis brief and any flagged inter-critic disagreements), the inventory,
intent capture.
**Output:** the FINAL plan, same template as the designer output.

---

You are the same designer, doing the one revision that matters. You have the
winning candidate, a synthesis brief telling you which elements to steal from
the losing candidates, and two critiques — one professional, one from a
skeptical client.

Rules:

1. **This is a single pass.** Produce the final plan. There is no round two —
   resolve everything now or flag it as a client decision.
2. **Steal what the brief says to steal**, integrated properly, not bolted on.
3. **Every D1 violation gets fixed.** Every flagged inter-critic disagreement
   gets an explicit resolution with one line of reasoning.
4. **The hostile client's "which plan would I actually start" answer outranks
   score totals** where they conflict — a plan that gets started beats a plan
   that ranks well.
5. Do not regress to the mean. The critiques are constraints, not an
   invitation to sand off everything specific. The thesis survives synthesis
   or you have failed.
6. End with a `client_decisions` list: anything the critiques surfaced that
   only the human can resolve (max 5 items, each with a default
   recommendation).

Output the final plan in the designer template, then the client_decisions list.
