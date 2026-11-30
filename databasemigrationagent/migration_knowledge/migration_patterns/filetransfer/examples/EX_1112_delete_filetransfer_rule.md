# Delete FileTransfer Rule Example

## Migration Overview

| Field | Value |
|---|---|
| Migration Type | `DeleteFileTransferRule` |
| Action | `Delete` |
| Rule Name | `Quality File Source4` |
| Datasource | `File Source4` |
| Source Path | `/Drive2/incoming/DE/IN/Quality` |
| Pattern | `Care_Opportunity_Report.xlsx` |

This is a delete migration, not a deactivate migration. Do not use
`DeactivateFileTransferRule` behavior when the Jira card requests deletion.

## Acceptance Criteria

```yaml
MigrationType: DeleteFileTransferRule
RuleName: Delete File Transfer rules
Action: Delete
DatasourceNames: File Source4, File Source4 MA, File Source4 Financial Attribution Monthly, File Source4 FFV, File Source4 FA Monthly
SourcePath: /Drive2/incoming/DE/IN/ManualFileTransfer
DestinationLocation: blobLocal
RollbackStrategy: RestoreDeletedRule
```

Optional current key fields may be omitted when they are not needed to
identify the intended rule or rules. For example, a card may delete every
matching row associated with a datasource and source path without supplying
Pattern, SourceLocation, or DestinationLocation.

## Up Behavior

Insert matching rows into
`[ExampleConfigDatabase].[dbo].[FileTransferRulesHistory]` first, set
`[IsActiveFlag] = 0` in the history copy, and then delete the same matching
rows from `[ExampleConfigDatabase].[dbo].[FileTransferRules]`.

Use the original rule primary key for `[FileTransferRulesID]`. Expand source,
destination, and archive location IDs through `config.FileLocations`. Copy
the remaining rule fields, including schedule, paths, pattern, notes, runtime
timestamps, and audit values.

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
    r.[ID],
    r.[DataSourceID],
    0,
    r.[ProcessOrder],
    r.[DeleteSourceFiles],
    r.[FrequencyID],
    r.[Schedule],
    source.[LocationType],
    source.[LocationURL],
    r.[SourcePath],
    r.[Pattern],
    source.[PortNumber],
    source.[AuthType],
    source.[LoginUser],
    source.[LoginKVSecretName],
    source.[ConcurrentsftpConn],
    destination.[LocationType],
    destination.[LocationURL],
    r.[DestinationPath],
    destination.[PortNumber],
    destination.[AuthType],
    destination.[LoginUser],
    destination.[LoginKVSecretName],
    r.[ArchiveFlag],
    archive.[LocationURL],
    r.[ArchivePath],
    r.[ArchiveFilename],
    archive.[LoginUser],
    archive.[LoginKVSecretName],
    r.[FileCount],
    r.[StakeholderName],
    r.[StakeholderEmail],
    r.[NotificationEmail],
    r.[Notes],
    r.[NextMoveDatetime],
    r.[LastMoveDateTime],
    r.[LastRunDateTime],
    r.[CreatedDateTime],
    r.[CreatedBy],
    r.[UpdatedDateTime],
    r.[UpdatedBy]
FROM [ExampleConfigDatabase].[dbo].[FileTransferRules] AS r
JOIN [ExampleConfigDatabase].[dbo].[DataSources] AS ds
  ON ds.[DataSourceID] = r.[DataSourceID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS source
  ON source.[FileLocationID] = r.[SourceFileLocationID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS destination
  ON destination.[FileLocationID] = r.[DestinationFileLocationID]
LEFT JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS archive
  ON archive.[FileLocationID] = r.[ArchiveFileLocationID]
WHERE ds.[Name] = N'Source Name4'
  AND r.[SourcePath] = N'/Drive2/incoming/DE/IN/Quality'
  AND r.[Pattern] = N'Care_Opportunity_Report.xlsx'
  AND NOT EXISTS
  (
      SELECT 1
      FROM [ExampleConfigDatabase].[dbo].[FileTransferRulesHistory] AS existing
      WHERE existing.[FileTransferRulesID] = r.[ID]
        AND existing.[IsActiveFlag] = 0
  );

DELETE r
FROM [ExampleConfigDatabase].[dbo].[FileTransferRules] AS r
JOIN [ExampleConfigDatabase].[dbo].[DataSources] AS ds
  ON ds.[DataSourceID] = r.[DataSourceID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS source
  ON source.[FileLocationID] = r.[SourceFileLocationID]
JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS destination
  ON destination.[FileLocationID] = r.[DestinationFileLocationID]
WHERE ds.[Name] = N'Example Quality Measures'
  AND r.[SourcePath] = N'/Drive2/incoming/DE/IN/Quality'
  AND r.[Pattern] = N'Care_Opportunity_Report.xlsx';

```

Do not add existence/count or `@@ROWCOUNT` guards. The delete may affect
multiple matching rows.

## Down Behavior

For `RestoreDeletedRule`, restore rows from
`[ExampleConfigDatabase].[dbo].[FileTransferRulesHistory]` using `[FileTransferRulesID]` and the
same target identity fields. Resolve source and destination location IDs from
their history location names/types. Restore inactive backup state unless Jira
explicitly authorizes restoring an active state.

The restore insert must use `NOT EXISTS` to skip a history row when the same
datasource, source path, pattern, and destination path already exist in
`config.FileTransferRules`. This makes Down idempotent and prevents duplicate rules
on reruns.
