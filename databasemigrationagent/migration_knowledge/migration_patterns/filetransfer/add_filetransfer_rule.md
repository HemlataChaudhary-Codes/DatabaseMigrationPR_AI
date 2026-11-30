# Add FileTransfer Rule

## Purpose

Create a new FileTransfer rule that moves matching files from a source location to a destination location on a defined schedule.

Use this specification only for `MigrationType: AddFileTransferRule`.

## Required Inputs

| Field | Required | Description |
|---|---|---|
| RuleName | Future enhancement | Human-readable migration or rule name; not currently a `FileTransferRules` column |
| DatasourceName | Yes | Exact `ExampleConfigDatabase.dbo.DataSources.Name` value |
| Pattern | Yes | File-name pattern matched by FileTransfer |
| SourceLocation | Yes | `LocationName` of the source `FileLocations` record |
| SourceLocationType | Yes | Source `LocationType`, commonly `sftp` |
| SourcePath | Yes | Directory searched for source files |
| DestinationLocation | Yes | `LocationName` of the destination `FileLocations` record |
| DestinationLocationType | Yes | Destination `LocationType`, commonly `sftp`, `blob`, or `sharepoint` |
| DestinationPath | Yes | Destination directory or SharePoint path |
| Frequency | Yes | Daily, Weekly, Monthly, or Hourly |
| Schedule | Yes, except Hourly defaults to `00` | Scheduling value interpreted according to Frequency |
| ProcessOrder | No | Retain the legacy field at `10` |
| DeleteSourceFiles | No | Defaults to `0`; use a supplied value when specified |
| Notes | No | Insert the exact Jira Notes value when supplied; otherwise use `NULL` |
| MigrationAuthor | No | Use `AI_dbmigration_agent` for audit fields |
| ActiveFlag | No | Defaults to `1` |
| RollbackStrategy | Yes | Defaults to `DeleteInsertedRule` |

`RuleName` is retained in acceptance criteria and migration documentation. It may be used for migration naming or future table support, but it must not be inserted into `config.FileTransferRules` unless a `RuleName` column is formally added to the database schema.

When Jira provides `Notes`, preserve its exact text in the `FileTransferRules.Notes` value. Escape apostrophes for a SQL string literal. Use `NULL` only when Jira does not provide Notes.

## Acceptance Criteria Format

```yaml
MigrationType: AddFileTransferRule

Action: Create

RuleName: DE_Source_Daily_Zip

DatasourceName: DE Source Daily

Pattern: Daily_CEP_DE_*.zip

SourceLocation: sftpExternal

SourceLocationType: sftp

SourcePath: /outgoing/DE

DestinationLocation: blobLocal

DestinationLocationType: blob

DestinationPath: Drive2/incoming/Source/Source/Monthly

Frequency: Monthly

Schedule: "14"

ActiveFlag: true

RollbackStrategy: DeleteInsertedRule
```

## Frequency Mapping

| Frequency | FrequencyID | Schedule meaning and format | Example |
|---|---:|---|---|
| Daily | 2 | Time of day, 24-hour `HHmm` | `0600`, `1430` |
| Weekly | 3 | Day of week: `1` Sunday through `7` Saturday | `1` through `7` |
| Monthly | 4 | Day of month | `14` |
| Hourly | 5 | Minute within each hour, `mm`; defaults to `00` | `00`, `30` |

`FrequencyID` determines the interval; `Schedule` determines when the rule runs within that interval. Preserve `Schedule` as a string in the `varchar(10)` column. Do not truncate it, convert it to an integer, or omit leading zeros. Do not infer a Daily, Weekly, or Monthly schedule when one is missing.

## Required Defaults

Unless explicitly overridden:

| Column | Default |
|---|---|
| IsActiveFlag | `1` |
| ProcessOrder | `10` (legacy field; retain for now) |
| DeleteSourceFiles | `0` |
| ArchiveFileLocationID | `NULL` |
| ArchiveFlag | `0` |
| ArchivePath | `NULL` |
| ArchiveFilename | `NULL` |
| FileCount | `0` |
| StakeholderName | `NULL` |
| StakeholderEmail | `NULL` |
| NotificationEmail | `NULL` |
| Notes | Exact Jira value when supplied; otherwise `NULL` |
| NextMoveDatetime | `NULL` |
| LastMoveDateTime | `GETDATE()` |
| LastRunDateTime | `NULL` |
| CreatedDateTime | `GETDATE()` |
| UpdatedDateTime | `GETDATE()` |
| CreatedBy | `AI_dbmigration_agent` |
| UpdatedBy | `AI_dbmigration_agent` |

## Duplicate Business Key

Before insertion, verify that no equivalent rule exists using all stable configuration fields. If one exists, fail clearly and do not insert or skip it. A skipped insert would make the Down script unable to distinguish a pre-existing row from one created by this migration.

- `DataSourceID`
- `SourceFileLocationID`
- `SourcePath`
- `Pattern`
- `DestinationFileLocationID`
- `DestinationPath`

Do not use `RuleName` for duplicate detection because the table does not currently contain that column.

## Up Script Template

Do not include `USE [DataConfig]` in the Up, Down, or validation SQL. The
`IConfigDatabaseMigration` implementation selects the configuration database.

```sql
DECLARE @DataSourceID INT =
(
    SELECT DataSourceID
    FROM [ExampleConfigDatabase].[dbo].[DataSources]
    WHERE Name = 'DE Source Daily'
);

DECLARE @SourceFileLocationID INT =
(
    SELECT FileLocationID
    FROM [config].[FileLocations]
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpExternal'
);

DECLARE @DestinationFileLocationID INT =
(
    SELECT FileLocationID
    FROM [config].[FileLocations]
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
);

DECLARE @SourcePath VARCHAR(255) = '/outgoing/DE';
DECLARE @Pattern VARCHAR(255) = 'Daily_CEP_DE_*.zip';
DECLARE @DestinationPath VARCHAR(255) = 'Drive2/incoming/Source/Source/Monthly';
DECLARE @FrequencyID INT = 4;
DECLARE @Schedule VARCHAR(10) = '14';
DECLARE @ProcessOrder INT = 10;
DECLARE @DeleteSourceFiles BIT = 0;
DECLARE @ArchiveFlag BIT = 0;
DECLARE @FileCount INT = 0;
DECLARE @MigrationAuthor VARCHAR(255) = 'AI_dbmigration_agent';

IF @DataSourceID IS NULL
    THROW 50000, 'DataSource not found.', 1;

IF @SourceFileLocationID IS NULL
    THROW 50001, 'Source FileLocation not found.', 1;

IF @DestinationFileLocationID IS NULL
    THROW 50002, 'Destination FileLocation not found.', 1;

IF EXISTS
(
    SELECT 1
    FROM [config].[FileTransferRules]
    WHERE DataSourceID = @DataSourceID
      AND SourceFileLocationID = @SourceFileLocationID
      AND SourcePath = @SourcePath
      AND Pattern = @Pattern
      AND DestinationFileLocationID = @DestinationFileLocationID
      AND DestinationPath = @DestinationPath
)
    THROW 50003, 'Equivalent FileTransferRule already exists; refusing to insert a duplicate.', 1;

INSERT INTO [config].[FileTransferRules]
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
        StakeholderName,
        StakeholderEmail,
        NotificationEmail,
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
        @ProcessOrder, -- ProcessOrder
        @DeleteSourceFiles, -- DeleteSourceFiles
        @FrequencyID, -- FrequencyID
        @Schedule, -- Schedule
        @SourceFileLocationID, -- SourceFileLocationID
        @SourcePath, -- SourcePath
        @Pattern, -- Pattern
        @DestinationFileLocationID, -- DestinationFileLocationID
        @DestinationPath, -- DestinationPath
        NULL, -- ArchiveFileLocationID
        @ArchiveFlag, -- ArchiveFlag
        NULL, -- ArchivePath
        NULL, -- ArchiveFilename
        @FileCount, -- FileCount
        NULL, -- StakeholderName
        NULL, -- StakeholderEmail
        NULL, -- NotificationEmail
        NULL, -- Notes
        NULL, -- NextMoveDatetime
        GETDATE(), -- LastMoveDateTime
        NULL, -- LastRunDateTime
        GETDATE(), -- CreatedDateTime
        @MigrationAuthor, -- CreatedBy
        GETDATE(), -- UpdatedDateTime
        @MigrationAuthor -- UpdatedBy
    );
```

## Down Script Template

Delete only the rule inserted by this migration. Use the same resolved datasource, locations, paths, and pattern as the Up script.

```sql
DECLARE @DataSourceID INT =
(
    SELECT DataSourceID
    FROM [ExampleConfigDatabase].[dbo].[DataSources]
    WHERE Name = 'DE Source Daily'
);

DECLARE @SourceFileLocationID INT =
(
    SELECT FileLocationID
    FROM [config].[FileLocations]
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpExternal'
);

DECLARE @DestinationFileLocationID INT =
(
    SELECT FileLocationID
    FROM [config].[FileLocations]
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
);

DELETE FROM [config].[FileTransferRules]
WHERE DataSourceID = @DataSourceID
  AND SourceFileLocationID = @SourceFileLocationID
  AND SourcePath = '/outgoing/DE'
  AND Pattern = 'Daily_CEP_DE_*.zip'
  AND DestinationFileLocationID = @DestinationFileLocationID
  AND DestinationPath = 'Drive2/incoming/Source/Source/Monthly';
```

## Independent Validation Query

The validation query must use the same literal values and resolved lookups as the Up script.

```sql
SELECT *
FROM [config].[FileTransferRules]
WHERE DataSourceID =
(
    SELECT DataSourceID
    FROM [ExampleConfigDatabase].[dbo].[DataSources]
    WHERE Name = 'DE Source Daily'
)
AND SourceFileLocationID =
(
    SELECT FileLocationID
    FROM [config].[FileLocations]
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpExternal'
)
AND DestinationFileLocationID =
(
    SELECT FileLocationID
    FROM [config].[FileLocations]
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
)
AND SourcePath = '/outgoing/DE'
AND Pattern = 'Daily_CEP_DE_*.zip'
AND DestinationPath = 'Drive2/incoming/Source/Source/Monthly'
AND FrequencyID = 4
AND Schedule = '14'
AND ProcessOrder = 10
AND DeleteSourceFiles = 0
AND ArchiveFlag = 0
AND FileCount = 0;
```

## Pre-Generation Checklist

- Resolve the exact datasource name.
- Resolve source `LocationType` and `LocationName`.
- Resolve destination `LocationType` and `LocationName`.
- Confirm source and destination paths.
- Confirm the exact file pattern.
- Map the Frequency to `FrequencyID`.
- Format `Schedule` as `varchar(10)`.
- Confirm whether stakeholder or notification fields are requested.
- Confirm archive behavior.
- Confirm migration author and Jira reference.
- Confirm migration ID and sprint folder.
- Confirm the complete business key has no unintended duplicate.

## Required Deliverables

- FluentMigrator migration C# class
- Up SQL script
- Down SQL script
- Manual validation SQL
- Migration summary
- Pull request description
- Jira reference
- Rollback instructions
