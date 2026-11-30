# FileTransfer Migration Example: EX-8177 ExampleSource1

## Migration Overview

| Field | Value |
|---|---|
| Jira Card ID | EX-8177 |
| Migration Name | `V20260925110452107_EX_8177_FileTransfer_ExampleSource1` |
| Migration Type | `AddFileTransferRule` |
| Action | `Create` |
| Business Goal | Move weekly file from the SFTP location to Blob storage. |

## Rule Configuration

| Field | Required Value |
|---|---|
| RuleName | `EX_8177_FileTransfer_ExampleSource1` |
| DatasourceName | `File Source1` |
| Pattern | `*MA_REPORT_20260101_*.XLSX` |
| Frequency | `Weekly` |
| SourceLocation | `sftpLocal` |
| SourceLocationType | `sftp` |
| DestinationLocation | `blobLocal` |
| DestinationLocationType | `blob` |
| SourcePath | `/Drive2/incoming/DE/FileSource1` |
| DestinationPath | `/Drive2/incoming/DE/FileSource1/Weekly` |
| Schedule | `5` |
| Notes | `File Source1 weekly file` |

## Acceptance Criteria

```yaml
MigrationType: AddFileTransferRule

Action: Create

RuleName: EX_8177_FileTransfer_ExampleSource1

DatasourceName: File Source1

Pattern: "*MA_REPORT_20260101_*.XLSX"

SourceLocation: sftpLocal

DestinationLocation: blobLocal

Frequency: Weekly

ActiveFlag: true
```

## File Matching

- The rule must match files whose names contain `MA_REPORT_20260101_`.
- Matching file names must end with `.XLSX`.
- The wildcard pattern may match one or more characters before and after the fixed name segment.
- Files are checked according to the weekly FileTransfer schedule.

## Location Mapping

| Purpose | Location Name | Location Type |
|---|---|---|
| Source | `sftpLocal` | `sftp` |
| Destination | `blobLocal` | `blob` |

Resolve source and destination location IDs by looking up `LocationName` and `LocationType` in `ExampleConfigDatabase.dbo.FileLocations`. Do not hardcode location IDs in the migration script.

## Implementation

Resolve the datasource and location IDs dynamically. Insert the rule only when the same pattern and destination are not already associated with the datasource.

```sql
DECLARE @DataSourceID INT =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'File Source1'
);

DECLARE @SourceFileLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpLocal'
);

DECLARE @DestinationFileLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
);

IF NOT EXISTS
(
    SELECT 1
    FROM FileTransferRules
    WHERE Pattern = '*MA_REPORT_20260101_*.XLSX'
      AND DestinationFileLocationID = @DestinationFileLocationID
      AND DataSourceID = @DataSourceID
)
BEGIN
    INSERT INTO FileTransferRules
    (
        DataSourceID,
        IsActiveFlag,
        ProcessOrder,
        DeleteSourceFiles,
        FrequencyID,
        Schedule,
        SourceFileLocationID,
        SourcePath,
        Pattern,
        DestinationFileLocationID,
        DestinationPath,
        ArchiveFileLocationID,
        ArchiveFlag,
        ArchivePath,
        ArchiveFilename,
        FileCount,
        Notes,
        NextMoveDatetime,
        LastMoveDateTime,
        LastRunDateTime,
        CreatedDateTime,
        CreatedBy,
        UpdatedDateTime,
        UpdatedBy
    )
    VALUES
    (
        @DataSourceID, -- DataSourceID
        1, -- IsActiveFlag
        10, -- ProcessOrder
        0, -- DeleteSourceFiles
        3, -- FrequencyID
        5, -- Schedule
        @SourceFileLocationID, -- SourceFileLocationID
        '/Drive2/incoming/DE/FileSource1', -- SourcePath
        '*MA_REPORT_20260101_*.XLSX', -- Pattern
        @DestinationFileLocationID, -- DestinationFileLocationID
        '/Drive2/incoming/DE/FileSource1/Weekly', -- DestinationPath
        NULL, -- ArchiveFileLocationID
        0, -- ArchiveFlag
        NULL, -- ArchivePath
        NULL, -- ArchiveFilename
        0, -- FileCount
        'File Source1 weekly file', -- Notes
        NULL, -- NextMoveDatetime
        GETDATE(), -- LastMoveDateTime
        GETDATE(), -- LastRunDateTime
        GETDATE(), -- CreatedDateTime
        'useremail', -- CreatedBy
        GETDATE(), -- UpdatedDateTime
        'useremail' -- UpdatedBy
    );
END
```

## Validation

Before creating the rule:

- Confirm that datasource `File Source1` exists.
- Confirm that the `sftpLocal` source location exists.
- Confirm that the `blobLocal` destination location exists.
- Confirm that a rule named `EX_8177_FileTransfer_ExampleSource1` does not already exist.
- Confirm that `*MA_REPORT_20260101_*.XLSX` is the intended file pattern.

## Rollback

Delete the inserted record from `ExampleConfigDatabase.dbo.FileTransferRules` for:

```sql
DECLARE @DataSourceID INT =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'File Source1'
);

DECLARE @DestinationFileLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
);

DELETE FROM ExampleConfigDatabase.dbo.FileTransferRules
WHERE Pattern = '*MA_REPORT_20260101_*.XLSX'
  AND DestinationFileLocationID = @DestinationFileLocationID
  AND DataSourceID = @DataSourceID;
```