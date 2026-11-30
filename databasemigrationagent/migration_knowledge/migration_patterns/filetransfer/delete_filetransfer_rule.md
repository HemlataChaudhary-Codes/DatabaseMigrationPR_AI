# Delete FileTransfer Rule

## Purpose

Delete one or more matching `config.FileTransferRules` rows while preserving an
inactive backup copy in `config.FileTransferRulesHistory`.

The agent may read database values and design SQL review artifacts only. It
must not execute generated SQL or change database state. Script execution and
deployment are outside this agent's workflow.

## Required Jira Acceptance Criteria

Every delete card should provide:

- `MigrationType: DeleteFileTransferRule`
- `RuleName`
- `Action: Delete`
- `DatasourceName` or `DatasourceNames`
- `RollbackStrategy`
- Optional current rule fields used to identify matching rows:
  `Pattern`, `SourceLocation`, `SourceLocationType`, `SourcePath`,
  `DestinationLocation`, `DestinationLocationType`, `DestinationPath`

Multiple rows may be deleted. Current fields should be supplied when needed to
disambiguate the intended rules, but omitted fields must not be invented or
added to the SQL `WHERE` clause. Missing selection fields are not blocking
issues when the supplied datasource and optional key fields clearly describe
the requested deletion.

Use comma-separated datasource names in `DatasourceNames`. Each comma may be
followed by whitespace, and names are trimmed before SQL generation. Do not
use semicolon separators for this field.

```yaml
MigrationType: DeleteFileTransferRule
RuleName: Delete ExampleProvider rules
Action: Delete
DatasourceNames: DE SourceName5, DE SourceName5 Medicare Advantage, DE SourceName5 Financial Attribution Monthly, DE SourceName5 FFV, DE SourceName5 FA Monthly FFV
SourcePath: /Drive2/incoming/DE/IN/ManualFileTransfer
DestinationLocation: blobLocal
RollbackStrategy: RestoreDeletedRule
```

```yaml
MigrationType: DeleteFileTransferRule
RuleName: SourceName5 Quality Measures File
Action: Delete
DatasourceName: Source Name5
SourcePath: /Drive2/incoming/DE/IN/PCOR
Pattern: Care_Opportunity_Report.xlsx
RollbackStrategy: RestoreDeletedRule
```

## Delete Matching Rules

Resolve the datasource and matching rule rows using the supplied current-key
fields. Location names/types must be resolved through `config.FileLocations`;
do not hardcode `FileLocationID` values.

For each matching row, insert a history backup before deleting it. The history
backup must:

- Set `[FileTransferRulesID]` to the original `[FileTransferRules].[ID]`.
- Copy the original datasource, schedule, paths, pattern, file count,
  stakeholder, notification, notes, timestamps, and audit values.
- Expand the source location using `SourceFileLocationID`.
- Expand the destination location using `DestinationFileLocationID`.
- Expand the archive location using `ArchiveFileLocationID` when present.
- Set `[IsActiveFlag] = 0` explicitly. This denotes the deleted backup as
  inactive regardless of the source rule's previous active state.
- Set history `UpdatedDateTime` and `UpdatedBy` using the migration execution
  values or preserve the source audit values exactly, according to repository
  standards.

The history copy is a backup/soft-delete record. Do not copy a raw location ID
into history; use the corresponding location URL/type/auth/port fields.

## Required SQL Shape

Use set-based SQL with a join to the related location and datasource records:

```sql
INSERT INTO [ExampleConfigDatabase].[dbo].[FileTransferRulesHistory]
(
    [FileTransferRulesID],
    [DataSourceID],
    [IsActiveFlag],
    [ProcessOrder],
    [DeleteSourceFiles],
    [FrequencyID],
    [Schedule],
    [SourceType],
    [SourceURL],
    [SourcePath],
    [Pattern],
    [SourcePortNumber],
    [SourceAuthType],
    [SourceLoginUser],
    [SourceLoginKVSecretName],
    [SourceConcurrentsftpConn],
    [DestinationType],
    [DestinationURL],
    [DestinationPath],
    [DestinationPortNumber],
    [DestinationAuthType],
    [DestinationLoginUser],
    [DestinationLoginKVSecretName],
    [ArchiveFlag],
    [ArchiveURL],
    [ArchivePath],
    [ArchiveFilename],
    [ArchiveLoginUser],
    [ArchiveLoginKVSecretName],
    [FileCount],
    [StakeholderName],
    [StakeholderEmail],
    [NotificationEmail],
    [Notes],
    [NextMoveDatetime],
    [LastMoveDateTime],
    [LastRunDateTime],
    [CreatedDateTime],
    [CreatedBy],
    [UpdatedDateTime],
    [UpdatedBy]
)
SELECT
    r.[ID],                                      -- FileTransferRulesID
    r.[DataSourceID],                            -- DataSourceID
    0,                                           -- IsActiveFlag
    r.[ProcessOrder],                            -- ProcessOrder
    r.[DeleteSourceFiles],                       -- DeleteSourceFiles
    r.[FrequencyID],                             -- FrequencyID
    r.[Schedule],                                -- Schedule
    source.[LocationType],                       -- SourceType
    source.[LocationURL],                        -- SourceURL
    r.[SourcePath],                              -- SourcePath
    r.[Pattern],                                 -- Pattern
    source.[PortNumber],                         -- SourcePortNumber
    source.[AuthType],                           -- SourceAuthType
    source.[LoginUser],                          -- SourceLoginUser
    source.[LoginKVSecretName],                  -- SourceLoginKVSecretName
    source.[ConcurrentsftpConn],                 -- SourceConcurrentsftpConn
    destination.[LocationType],                  -- DestinationType
    destination.[LocationURL],                   -- DestinationURL
    r.[DestinationPath],                         -- DestinationPath
    destination.[PortNumber],                    -- DestinationPortNumber
    destination.[AuthType],                      -- DestinationAuthType
    destination.[LoginUser],                     -- DestinationLoginUser
    destination.[LoginKVSecretName],             -- DestinationLoginKVSecretName
    r.[ArchiveFlag],                             -- ArchiveFlag
    archive.[LocationURL],                       -- ArchiveURL
    r.[ArchivePath],                             -- ArchivePath
    r.[ArchiveFilename],                         -- ArchiveFilename
    archive.[LoginUser],                         -- ArchiveLoginUser
    archive.[LoginKVSecretName],                 -- ArchiveLoginKVSecretName
    r.[FileCount],                               -- FileCount
    r.[StakeholderName],                         -- StakeholderName
    r.[StakeholderEmail],                         -- StakeholderEmail
    r.[NotificationEmail],                       -- NotificationEmail
    r.[Notes],                                   -- Notes
    r.[NextMoveDatetime],                        -- NextMoveDatetime
    r.[LastMoveDateTime],                        -- LastMoveDateTime
    r.[LastRunDateTime],                         -- LastRunDateTime
    r.[CreatedDateTime],                         -- CreatedDateTime
    r.[CreatedBy],                               -- CreatedBy
    r.[UpdatedDateTime],                         -- UpdatedDateTime
    r.[UpdatedBy]                                -- UpdatedBy
FROM [ExampleConfigDatabase].[dbo].[FileTransferRules] AS r
JOIN [ExampleConfigDatabase].[dbo].[DataSources] AS ds
  ON ds.[DataSourceID] = r.[DataSourceID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS source
  ON source.[FileLocationID] = r.[SourceFileLocationID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS destination
  ON destination.[FileLocationID] = r.[DestinationFileLocationID]
LEFT JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS archive
  ON archive.[FileLocationID] = r.[ArchiveFileLocationID]
WHERE ds.[Name] = N'<DatasourceName>'
  -- Add only supplied current-key predicates.
  AND r.[SourcePath] = N'<SourcePath>'
  AND r.[Pattern] = N'<Pattern>'
  AND r.[DestinationPath] = N'<DestinationPath>';

DELETE r
FROM [ExampleConfigDatabase].[dbo].[FileTransferRules] AS r
JOIN [ExampleConfigDatabase].[dbo].[DataSources] AS ds
  ON ds.[DataSourceID] = r.[DataSourceID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS source
  ON source.[FileLocationID] = r.[SourceFileLocationID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS destination
  ON destination.[FileLocationID] = r.[DestinationFileLocationID]
WHERE ds.[Name] = N'<DatasourceName>'
  -- Use exactly the same supplied-key predicates as the history INSERT.
  AND r.[SourcePath] = N'<SourcePath>'
  AND r.[Pattern] = N'<Pattern>'
  AND r.[DestinationPath] = N'<DestinationPath>';
```

The backup `INSERT` and final `DELETE` must use the same target predicate set.
Make the history `INSERT` idempotent by excluding rule IDs that already have
an inactive history row. The `DELETE` remains safe because the active rule
table no longer contains already-deleted rule rows after a successful run.
Do not add explicit `BEGIN TRANSACTION` or `COMMIT TRANSACTION`; the migration
repository already executes generated migration SQL within a transaction.

## No Existence/Row-Count Guards

Delete scripts must not add pre-delete existence/count queries or `@@ROWCOUNT`
guards. The read-only snapshot may match multiple rows and the SQL can delete
all matching rows when the supplied key identifies them.

## Rollback

For `RollbackStrategy: RestoreDeletedRule`, Down restores from
`[ExampleConfigDatabase].[dbo].[FileTransferRulesHistory]`. The restored row should preserve
the backed-up rule data and audit values, resolve location IDs by name/type,
and remain inactive because history intentionally stores deleted backups with
`IsActiveFlag = 0`. If the Jira requirement is to restore an originally active
rule, require an explicit approved active-state override before generation;
the history insert currently overwrites original active state with `0`.

Down should remove or mark the matching history backup according to repository
conventions after the row is restored, without deleting unrelated history
records.
The restore `INSERT` must be idempotent. It must skip history rows whose
datasource, source path, pattern, and destination path already exist in
`config.FileTransferRules`, preventing duplicate restored rules on reruns.
