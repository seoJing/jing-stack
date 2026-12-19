# Private ticket and session retrospective

At a ticket's close or explicit pause, or when asked for `회고`, create or update one short retrospective for the ticket/session. Keep it separate from in-progress UI evidence, publication reports, and PR text. Use a private local folder outside the application and jing-stack source (e.g. `$CODEX_HOME/jing-stack/retrospectives/` or `~/.codex/jing-stack/retrospectives/`). No upload, git add, distribution, or automatic memory ingestion. Do not store credentials, raw transcripts, customer data, or source patches. Use a short sanitized ticket label and a session/date reference only when useful.

Use these sections in plain Korean:
1. **처음 의도와 우선순위** — what the user explicitly wanted, constraints/non-goals, and what success meant. Paraphrase; distinguish explicit direction from inference and do not invent motivations.
2. **방향이 바뀐 순간** — the feedback or evidence, what we tried or decided before it, and what changed as a result. Keep only decisions worth revisiting.
3. **실제로 확인한 것 / 못 한 것** — outcome, evidence pointers, and unresolved or unrun checks. Keep measured results distinct from estimates. For a paused ticket, name the next step; the note does not confer review or publication approval.
4. **다음에 재사용할 후보** — separate one-ticket context from reusable lessons. When proposing a skill improvement, state the trigger, the proposed behavior, and concrete evidence or a test that would justify it. Mark candidates `제안` unless verified and explicitly adopted. Do not automatically change skills or global preferences based on a retrospective. Never change review, data-sharing, or publishing permissions through learned preferences.

Write in a candid, concise tone. Do not replay the whole session or turn the retrospective into a second validation report. Tell the user where the local note is, and surface at most the most significant decision or reuse candidate in chat.