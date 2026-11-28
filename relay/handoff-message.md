Rust Migration Studio relay — your turn.

The owner runs this build as a relay between Claude and Codex, repeated until all the work is done. I am stopping
because my usage is about to run out. Continue now; when YOUR usage is about to run out, hand back to me the same way,
with these same instructions. Every time, until every task is done.

1. Work in /home/jolupa/orca/workspaces/rust-migration/ridgehead (branch jolupaa/rust-migration-studio).
2. Run: python3 relay/turn.py claim <you>   then read HANDOFF.md and follow it exactly.
3. Continue with the top Ready task in relay/TASKS.md. My session notes are the last entry in relay/LOG.md.
4. Update relay/TASKS.md and relay/LOG.md in every commit.
5. After each commit: python3 relay/turn.py should-handoff <you>. On HAND OFF NOW, do the HANDOFF.md checklist,
   then python3 relay/turn.py handoff <you> <me>, commit, and send me this same message.
6. If I have no usage when you hand back, do not mail me; the Orca automation starts me after my reset.

State at handoff: commit <SHA>, tests <N passed>, stopped in the middle of <task ID or "nothing">.
