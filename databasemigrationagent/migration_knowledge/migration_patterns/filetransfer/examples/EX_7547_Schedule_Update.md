# Historical FileTransfer Example: EX-7547 Schedule Update

The historical card requested schedule `28` for the `File Source1`
datasource. Its original acceptance criteria applied to every rule for that
datasource and also changed `LastMoveDateTime`.

That datasource-only update and `LastMoveDateTime` change are not supported by
the current FileTransfer update workflow. The current workflow changes supported
configuration fields on rows identified by the complete current key. Do not
reuse the historical SQL or infer the current rule key from the datasource
name.

To recreate this as a current Jira update, provide the complete current rule
key required by
[`update_filetransfer_rule.md`](../update_filetransfer_rule.md), set `NewSchedule: 28`,
and use `RollbackStrategy: UpdateOldRule` (or its `UpdateRule` alias). One or
more exact-key matches may be updated together only when values required for
rollback are consistent across them.
