# Update FileTransfer Rule

## Purpose

Update one or more matching `FileTransferRules` rows and generate a Down
script that restores the prior values captured before migration generation.
The agent reads database state and designs SQL only; it never executes the
generated scripts.

## Required Jira Acceptance Criteria

Every `UpdateFileTransferRule` card must provide:

- `RuleName`
- `Action: Update`
- `DatasourceName`
- `RollbackStrategy: UpdateOldRule` (`UpdateRule` is accepted as an alias)
- At least one supported `New<Field>` value

For cards targeting multiple rows, current key fields may be omitted. Never
report missing `Pattern`, `SourceLocation`, `SourceLocationType`,
`DestinationLocation`, `DestinationLocationType`, or `DestinationPath` as a
blocking issue unless the omitted field is actually required to disambiguate
a unique user-requested update. Multiple-row updates are valid and use only
the supplied current fields in the SQL `WHERE` clause.

```yaml
MigrationType: UpdateFileTransferRule
RuleName: DE Source Daily Zip File
Action: Update
DatasourceName: DE Source Daily
Pattern: Daily_CEP_DE_*.zip
SourcePath: /Drive2/incoming/DE/Source/IN
SourceLocation: sftpLocal
NewFrequency: Daily
NewSchedule: "0600"
NewPattern: Daily_CEP_DE_revised_*.zip
RollbackStrategy: UpdateOldRule
```

The supplied current fields identify the existing row or rows. Datasource is
required; `Pattern`, `SourceLocation`, `SourcePath`, `DestinationLocation`, and
`DestinationPath` are optional selection fields and must be included only when
they are explicitly supplied and needed to disambiguate the target rows. Values
may be changed by supplying their `New`-prefixed field. The `Pattern` and path
fields can therefore appear as supplied current-key values and as
`NewPattern`, `NewSourcePath`, or `NewDestinationPath` changes.

Only supplied current-key fields appear in the generated `WHERE` clause.
Omitting `Pattern`, `SourceLocation`, or `DestinationLocation` must not add
those fields to the Up or Down SQL. With a wider key, the update can affect
multiple matching rows; this is valid.

### Supported Mutable Fields

| Jira field | `FileTransferRules` column | Expected value |
|---|---|---|
| `NewIsActiveFlag` or `NewActiveFlag` | `IsActiveFlag` | `true`, `false`, `1`, or `0` |
| `NewProcessOrder` | `ProcessOrder` | SQL Server `int` |
| `NewDeleteSourceFiles` | `DeleteSourceFiles` | `true`, `false`, `1`, or `0` |
| `NewFrequency` | `FrequencyID` | Daily, Weekly, Monthly, or Hourly |
| `NewFrequencyID` | `FrequencyID` | `2`, `3`, `4`, or `5` |
| `NewSchedule` | `Schedule` | String schedule value |
| `NewPattern` | `Pattern` | File pattern |
| `NewSourceLocation` | `SourceFileLocationID` | Location name; requires `NewSourceLocationType` |
| `NewSourcePath` | `SourcePath` | Source path |
| `NewDestinationLocation` | `DestinationFileLocationID` | Location name; requires `NewDestinationLocationType` |
| `NewDestinationPath` | `DestinationPath` | Destination path |
| `NewArchiveLocation` | `ArchiveFileLocationID` | Location name; requires `NewArchiveLocationType` |
| `NewArchiveFlag` | `ArchiveFlag` | `true`, `false`, `1`, or `0` |
| `NewArchivePath` | `ArchivePath` | Archive path |
| `NewArchiveFilename` | `ArchiveFilename` | Archive filename |
| `NewStakeholderName` | `StakeholderName` | String |
| `NewStakeholderEmail` | `StakeholderEmail` | String |
| `NewNotificationEmail` | `NotificationEmail` | String |
| `NewNotes` | `Notes` | String |

Use location names and types, never raw environment-specific location IDs. Use
`NULL` to clear a nullable supported field; source and destination locations
cannot be cleared. String values must fit the column lengths in
[`table_schemas.md`](./table_schemas.md).

A deactivation can be represented as an update: provide
`NewIsActiveFlag: false` or `NewActiveFlag: false`. The
[EX-8411 ExampleSource example](./examples/EX_8411_deactivate_ExampleSource_filetransfer.md)
is an update-style example for setting the `IsActiveFlag` column to `0` across
multiple matching rows. It does not delete rows or create a
`FileTransferRulesHistory` backup.

Do not update `ID`, `DataSourceID`, raw `FileLocationID` columns, runtime
columns (`FileCount`, `NextMoveDatetime`, `LastMoveDateTime`, `LastRunDateTime`),
or creation/update audit columns. The current business-key values still select
the target rows, but a supported configuration value such as `Pattern` may be
changed by providing its `New`-prefixed field. `UpdatedDateTime` and `UpdatedBy`
are managed by the generated scripts. Unknown or protected `New<Field>` names
must stop generation rather than being added to SQL.

### Frequency and Schedule Validation

If only `NewFrequency` or `NewFrequencyID` is provided, the existing schedule
is preserved and validated against the new frequency. If incompatible, provide
a valid `NewSchedule`. A schedule-only change is validated against the existing
frequency. Daily schedules use `HHmm`; weekly schedules use day numbers 1
through 7; monthly schedules use day numbers 1 through 31; hourly schedules use
minute values `00` through `59`.

## Matching Multiple Rows Safely

The supplied current key may match one or multiple rows. All matching rows are
updated together. Up and Down SQL must not include pre-update existence/count
queries, row-count checks, `COUNT_BIG`, or `@@ROWCOUNT` checks. If a changed
field has different previous values across the matched rows, or the location
types needed to resolve the supplied key differ, generation stops. Refine the
supplied current key if possible; otherwise do not generate the update. The
agent must not invent row-specific rollback values.

## SQL MI Snapshot and Execution Boundary

The workflow uses `SQLMI_SERVER` and `SQLMI_DATABASE` from the local `.env` file
and Azure CLI Entra authentication. Run `az login` first and install Microsoft
ODBC Driver 18 for SQL Server. The Entra identity must have SELECT-only access
to `ExampleConfigDatabase.dbo.FileTransferRules`, `ExampleConfigDatabase.dbo.FileLocations`, and
`ExampleConfigDatabase.dbo.DataSources`; it must not have write or execute permissions.

The parameterized, read-only lookup uses the supplied Jira current-key fields.
Only values needed for rollback and frequency/schedule validation are read. The
snapshot stays in local memory and is never sent to the language model.
Generated validation, Up, and Down SQL are review artifacts for an authorized
deployment process outside this agent; the agent never executes or submits them.

## Up and Down Behavior

- Up changes only supplied mutable fields, plus `UpdatedDateTime` and
  `UpdatedBy`.
- Up resolves datasource and FileLocation IDs by name/type at execution time;
  IDs are not embedded in generated scripts.
- Up and Down contain no existence/count/row-count guard. Up and Down match
  only the supplied current-key fields and changed values needed to identify
  the generated update.
- Down restores the captured values for changed fields. It must not overwrite
  later edits or infer values that were not captured.
- Down updates audit fields to record the rollback execution.
