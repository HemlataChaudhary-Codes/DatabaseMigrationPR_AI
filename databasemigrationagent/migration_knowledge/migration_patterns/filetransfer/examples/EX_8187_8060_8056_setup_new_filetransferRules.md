# FileTransfer Migration Example: EX-8187, EX-8060, and EX-8056 New Rules

## Migration Overview

| Field | Value |
|---|---|
| Jira Card IDs | EX-8187, EX-8060, EX-8056 |
| Migration Name | `V20260819172730746_EX_8187_8060_8056_setup_new_fileTransferRules` |
| Migration Type | `AddFileTransferRule` |
| Action | `Create` and `Deactivate` |
| Business Goal | Add three FileTransfer rules and deactivate an existing File Source2 daily IP rule. |

This migration creates:

- A daily file rule for File Source3.
- A FileSource4 daily assign file rule.
- An File Source2 daily file rule.

It also deactivates the previous File Source2 daily file rule.

## Rule 1: file Source3 daily report

| Field | Required Value |
|---|---|
| Jira Card ID | EX-8060 |
| DatasourceName | `File Source3` |
| FrequencyID | `4` |
| Schedule | `2` |
| SourceLocation | `sftpLocal` |
| SourceLocationType | `sftp` |
| SourcePath | `/Drive2/incoming/DE/FileSource3/IN` |
| Pattern | `_Provider Recon*.xlsx` |
| DestinationLocation | `sharepointLocal` |
| DestinationLocationType | `sharepoint` |
| DestinationPath | `/Shared Documents/Management/REPORTING/FileSource3/Reconciliation` |

## Rule 2: FileSource4 Daily Assign

| Field | Required Value |
|---|---|
| Jira Card ID | EX-8056 |
| DatasourceName | `File Source4` |
| FrequencyID | `2` |
| Schedule | `0600` |
| SourceLocation | `sftpLocal` |
| SourceLocationType | `sftp` |
| SourcePath | `/Drive2/incoming/DE/FileSource4/IN` |
| Pattern | `EX_20260101_SAMPLE_*.xls` |
| DestinationLocation | `blobLocal` |
| DestinationLocationType | `blob` |
| DestinationPath | `Drive2/incoming/DE/FileSource4/Daily/Assign` |

## Rule 3: File Source2 MMR Daily

| Field | Required Value |
|---|---|
| Jira Card ID | EX-8187 |
| DatasourceName | `File Source2 Daily` |
| FrequencyID | `2` |
| Schedule | `0600` |
| SourceLocation | `sftpExternal` |
| SourceLocationType | `sftp` |
| SourcePath | `/Informatics/fromExternal` |
| Pattern | `*MEDICAL_MANAGEMENT_REPORT_*.xlsx` |
| DestinationLocation | `blobLocal` |
| DestinationLocationType | `blob` |
| DestinationPath | `Drive2/incoming/DE/FileSource2/Daily` |

## Acceptance Criteria

```yaml
MigrationType: AddFileTransferRule

Action: CreateAndDeactivate

Rules:
  - JiraCardID: EX-8060
    DatasourceName: File Source3
    Pattern: "_Provider Recon*.xlsx"
    SourceLocation: sftpLocal
    DestinationLocation: sharepointDE

  - JiraCardID: EX-8056
    DatasourceName: File Source4
    Pattern: "EX_20260101_SAMPLE_*.xls"
    SourceLocation: sftpLocal
    DestinationLocation: blobLocal

  - JiraCardID: EX-8187
    DatasourceName: File Source2
    Pattern: "*MEDICAL_MANAGEMENT_REPORT_*.xlsx"
    SourceLocation: sftpExternal
    DestinationLocation: blobLocal

Deactivate:
  DatasourceName: File Source2
  Pattern: "MA_dlycenus_*.xlsx"
  DestinationLocation: blobLocal
  IsActiveFlag: false
```

## Implementation

Resolve datasource and location IDs by name and type. Insert each rule only when the same pattern and destination are not already associated with the datasource.

```sql
-- Rule 1: file Source3  provider reconciliation
DECLARE @fileSource3DataSourceID INT =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'File Source3'
);

DECLARE @fileSource3SourceLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpLocal'
);

DECLARE @fileSource3DestinationLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'sharepoint'
      AND LocationName = 'sharepointLocal'
);

IF NOT EXISTS
(
    SELECT 1
    FROM config.FileTransferRules
    WHERE Pattern = '_Provider Recon*.xlsx'
      AND DestinationFileLocationID = @fileSource3DestinationLocationID
      AND DataSourceID = @fileSource3DataSourceID
)
BEGIN
    INSERT INTO ExampleConfigDatabase.dbo.FileTransferRules
    (
        DataSourceID, IsActiveFlag, ProcessOrder, DeleteSourceFiles,
        FrequencyID, Schedule, SourceFileLocationID, SourcePath,
        Pattern, DestinationFileLocationID, DestinationPath,
        ArchiveFileLocationID, ArchiveFlag, ArchivePath, ArchiveFilename,
        FileCount, StakeholderName, StakeholderEmail, NotificationEmail,
        Notes, NextMoveDatetime, LastMoveDateTime, LastRunDateTime,
        CreatedDateTime, CreatedBy, UpdatedDateTime, UpdatedBy
    )
    VALUES
    (
        @file Source3DataSourceID, -- DataSourceID
        1, -- IsActiveFlag
        10, -- ProcessOrder
        0, -- DeleteSourceFiles
        4, -- FrequencyID
        2, -- Schedule
        @fileSource3SourceLocationID, -- SourceFileLocationID
        '/Drive2/incoming/DE/FileSource3/IN', -- SourcePath
        '_Provider Recon*.xlsx', -- Pattern
        @fileSource3DestinationLocationID, -- DestinationFileLocationID
        '/Shared Documents/Management/REPORTING/FileSource3/Reconciliation', --DestinationPath
        NULL, -- ArchiveFileLocationID
        0, -- ArchiveFlag
        NULL, -- ArchivePath
        NULL, -- ArchiveFilename
        0, -- FileCount
        NULL, -- StakeholderName
        NULL, -- StakeholderEmail
        NULL, -- NotificationEmail
        NULL, -- Notes
        NULL, -- NextMoveDatetime
        GETDATE(), -- LastMoveDateTime
        GETDATE(), -- LastRunDateTime
        GETDATE(), -- CreatedDateTime
        'useremail', -- CreatedBy
        GETDATE(), -- UpdatedDateTime
        'useremail' -- UpdatedBy
    );
END

-- Rule 2: FileSource4 daily assign
DECLARE @fileSource4DataSourceID INT =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'File Source4 Daily Assign'
);

DECLARE @fileSource4SourceLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpLocal'
);

DECLARE @fileSource4DestinationLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
);

IF NOT EXISTS
(
    SELECT 1
    FROM config.FileTransferRules
    WHERE Pattern = 'EX_20260101_SAMPLE_*.xls'
      AND DestinationFileLocationID = @fileSource4DestinationLocationID
      AND DataSourceID = @fileSource4DataSourceID
)
BEGIN
    INSERT INTO ExampleConfigDatabase.dbo.FileTransferRules
    (
        DataSourceID, IsActiveFlag, ProcessOrder, DeleteSourceFiles,
        FrequencyID, Schedule, SourceFileLocationID, SourcePath,
        Pattern, DestinationFileLocationID, DestinationPath,
        ArchiveFileLocationID, ArchiveFlag, ArchivePath, ArchiveFilename,
        FileCount, StakeholderName, StakeholderEmail, NotificationEmail,
        Notes, NextMoveDatetime, LastMoveDateTime, LastRunDateTime,
        CreatedDateTime, CreatedBy, UpdatedDateTime, UpdatedBy
    )
    VALUES
    (
        @fileSource4DataSourceID, -- DataSourceID
        1, -- IsActiveFlag
        10, -- ProcessOrder
        0, -- DeleteSourceFiles
        2, -- FrequencyID
        0600, -- Schedule
        @fileSource4SourceLocationID, -- SourceFileLocationID
        '/Drive2/incoming/DE/FileSource4/IN', -- SourcePath
        'EX_20260101_SAMPLE_*.xls', -- Pattern
        @fileSource4DestinationLocationID, -- DestinationFileLocationID
        'Drive2/incoming/DE/FileSource4/Daily/Assign', -- DestinationPath
        NULL, -- ArchiveFileLocationID
        0, -- ArchiveFlag
        NULL, -- ArchivePath
        NULL, -- ArchiveFilename
        0, -- FileCount
        NULL, -- StakeholderName
        NULL, -- StakeholderEmail
        NULL, -- NotificationEmail
        NULL, -- Notes
        NULL, -- NextMoveDatetime
        GETDATE(), -- LastMoveDateTime
        GETDATE(), -- LastRunDateTime
        GETDATE(), -- CreatedDateTime
        'useremail', -- CreatedBy
        GETDATE(), -- UpdatedDateTime
        'useremail' -- UpdatedBy
    );
END

-- Rule 3: File Source2 MMR daily
DECLARE @FileSource2DataSourceID INT =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'File Source2'
);

DECLARE @FileSource2LocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpExternal'
);

DECLARE @FileSource2DestinationLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
);

IF NOT EXISTS
(
    SELECT 1
    FROM config.FileTransferRules
    WHERE Pattern = '*MEDICAL_MANAGEMENT_REPORT_*.xlsx'
      AND DestinationFileLocationID = @fileSource2DestinationLocationID
      AND DataSourceID = @fileSource2DataSourceID
)
BEGIN
    INSERT INTO ExampleConfigDatabase.dbo.FileTransferRules
    (
        DataSourceID, IsActiveFlag, ProcessOrder, DeleteSourceFiles,
        FrequencyID, Schedule, SourceFileLocationID, SourcePath,
        Pattern, DestinationFileLocationID, DestinationPath,
        ArchiveFileLocationID, ArchiveFlag, ArchivePath, ArchiveFilename,
        FileCount, StakeholderName, StakeholderEmail, NotificationEmail,
        Notes, NextMoveDatetime, LastMoveDateTime, LastRunDateTime,
        CreatedDateTime, CreatedBy, UpdatedDateTime, UpdatedBy
    )
    VALUES
    (
        @fileSource2DataSourceID, -- DataSourceID
        1, -- IsActiveFlag
        10, -- ProcessOrder
        0, -- DeleteSourceFiles
        2, -- FrequencyID
        0600, -- Schedule
        @fileSource2SourceLocationID, -- SourceFileLocationID
        '/Informatics/fromExternal', -- SourcePath
        '*MEDICAL_MANAGEMENT_REPORT_*.xlsx', -- Pattern
        @fileSource2DestinationLocationID, -- DestinationFileLocationID
        'Drive2/incoming/DE/FileSource2/Daily', -- DestinationPath
        NULL, -- ArchiveFileLocationID
        0, -- ArchiveFlag
        NULL, -- ArchivePath
        NULL, -- ArchiveFilename
        0, -- FileCount
        NULL, -- StakeholderName
        NULL, -- StakeholderEmail
        NULL, -- NotificationEmail
        NULL, -- Notes
        NULL, -- NextMoveDatetime
        NULL, -- LastMoveDateTime
        NULL, -- LastRunDateTime
        GETDATE(), -- CreatedDateTime
        'auseremail', -- CreatedBy
        GETDATE(), -- UpdatedDateTime
        'auseremail' -- UpdatedBy
    );
END

-- Deactivate the previous File Source2 IP daily rule
UPDATE x
SET IsActiveFlag = 0
FROM config.FileTransferRules x
WHERE Pattern = 'IP_dlycenus_*.xlsx'
  AND DestinationFileLocationID = @fileSource2DestinationLocationID
  AND DataSourceID = @fileSource2DataSourceID;
```

## Validation

Before applying the migration:

- Confirm all three datasource records exist.
- Confirm `sftpLocal`, `sharepointLocal`, `blobLocal`, and `sftpExternal` locations exist.
- Confirm that none of the three target rule combinations already exist.
- Confirm that the File Source2 IP rule pattern belongs to the File Source2 daily datasource.
- Confirm that the intended File Source2 IP rule should be deactivated.

After applying the migration:

- The file Source3 rule uses the SharePoint destination and monthly frequency.
- The FileSource4 rule uses the Blob destination and daily frequency.
- The File Source2 MMR rule uses the File Source2 SFTP source and Blob destination.
- The existing File Source2 IP rule has `IsActiveFlag = 0`.

## Rollback

The provided script has no down script. A safe rollback must:

- Delete only the three rule records inserted by this migration.
- Re-activate the File Source2 IP rule only if it was active before the migration.
- Preserve original values and avoid deleting pre-existing records.
