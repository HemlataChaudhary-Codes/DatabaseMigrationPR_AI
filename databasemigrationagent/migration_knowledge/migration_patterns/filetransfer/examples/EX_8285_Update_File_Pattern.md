# Historical FileTransfer Example: EX-8285 Quality Measures Pattern Update

The historical card describes changing this pattern for the `Quality
Measures` datasource:

- Existing pattern: `*Care_Opportunity_Report*.xlsx`
- New pattern: `Patient_Care_Opportunity_Report*.xlsx`

Its original acceptance criteria did not include the full current rule key.
Do not infer or invent the missing source/destination locations or paths.

To run this update with the current workflow, Jira must provide the required
fields described in
[`update_filetransfer_rule.md`](../update_filetransfer_rule.md), including
`DatasourceName` and at least one supported `New<Field>` value. Optional
selection fields such as `Pattern`, `SourcePath`, `SourceLocation`,
`DestinationLocation`, and `DestinationPath` are included only when supplied.
Use `NewPattern` for the new value; other supported fields may also be supplied
with the `New` prefix. `RollbackStrategy: UpdateRule` is accepted. The SQL MI
snapshot may match one or more rows. If values that need rollback differ across
those rows, generation stops rather than inventing a rollback.

The old example SQL updated every matching row for a datasource. The current
workflow uses only the supplied current-key fields and does not add existence,
matched-row count, or `@@ROWCOUNT` guards.

This historical example is reference material only. The agent may read the
current rule and design scripts, but it must never execute SQL or apply the
migration.
