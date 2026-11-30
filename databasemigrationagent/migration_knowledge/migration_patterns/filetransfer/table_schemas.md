# FileTransfer Table Schemas

## config.FileTransferRules

Stores the file movement and processing configuration for a FileTransfer rule.

| Column | SQL Type | Required | Purpose |
|---|---|---|---|
| ID | int identity | Yes | Primary key; generated automatically |
| DataSourceID | int | No | Datasource associated with the rule |
| IsActiveFlag | bit | No | `1` active, `0` inactive |
| ProcessOrder | int | No | Legacy field; retain at `10` for now |
| DeleteSourceFiles | bit | No | `1` move/delete source file, `0` copy and retain source |
| FrequencyID | int | No | `2` daily, `3` weekly, `4` monthly, `5` hourly |
| Schedule | varchar(10) | No | Daily: time `HHmm`; weekly: `1` Sunday to `7` Saturday; monthly: day of month; hourly: minute `mm` (default `00`) |
| SourceFileLocationID | int | Yes | Foreign key to `FileLocations.FileLocationID` |
| SourcePath | varchar(255) | No | Directory searched for source files |
| Pattern | varchar(255) | No | File name pattern, commonly containing wildcards |
| DestinationFileLocationID | int | Yes | Foreign key to `FileLocations.FileLocationID` |
| DestinationPath | varchar(255) | No | Destination directory or SharePoint path |
| ArchiveFileLocationID | int | No | Optional archive location foreign key |
| ArchiveFlag | bit | No | `1` archive, `0` do not archive |
| ArchivePath | varchar(255) | No | Optional archive directory |
| ArchiveFilename | varchar(255) | No | Optional archive file name |
| FileCount | int | No | Number of files moved by the latest execution |
| StakeholderName | varchar(255) | No | Business stakeholder name |
| StakeholderEmail | varchar(255) | No | Stakeholder email |
| NotificationEmail | varchar(255) | No | Notification recipient |
| Notes | varchar(255) | No | Human-readable rule notes |
| NextMoveDatetime | datetime | No | Reserved next-move timestamp |
| LastMoveDateTime | datetime | No | Timestamp of the latest successful move |
| LastRunDateTime | datetime | No | Timestamp of the latest rule execution |
| CreatedDateTime | datetime | Yes | Rule creation timestamp |
| CreatedBy | varchar(255) | Yes | Rule creator |
| UpdatedDateTime | datetime | Yes | Latest rule update timestamp |
| UpdatedBy | varchar(255) | Yes | Latest rule updater |

```sql
CREATE TABLE [FileTransferRules]
(
    [ID] [int] IDENTITY(1,1) NOT NULL,
    [DataSourceID] [int] NULL,
    [IsActiveFlag] [bit] NULL,
    [ProcessOrder] [int] NULL,
    [DeleteSourceFiles] [bit] NULL,
    [FrequencyID] [int] NULL,
    [Schedule] [varchar](10) NULL,
    [SourceFileLocationID] [int] NOT NULL,
    [SourcePath] [varchar](255) NULL,
    [Pattern] [varchar](255) NULL,
    [DestinationFileLocationID] [int] NOT NULL,
    [DestinationPath] [varchar](255) NULL,
    [ArchiveFileLocationID] [int] NULL,
    [ArchiveFlag] [bit] NULL,
    [ArchivePath] [varchar](255) NULL,
    [ArchiveFilename] [varchar](255) NULL,
    [FileCount] [int] NULL,
    [StakeholderName] [varchar](255) NULL,
    [StakeholderEmail] [varchar](255) NULL,
    [NotificationEmail] [varchar](255) NULL,
    [Notes] [varchar](255) NULL,
    [NextMoveDatetime] [datetime] NULL,
    [LastMoveDateTime] [datetime] NULL,
    [LastRunDateTime] [datetime] NULL,
    [CreatedDateTime] [datetime] NOT NULL,
    [CreatedBy] [varchar](255) NOT NULL,
    [UpdatedDateTime] [datetime] NOT NULL,
    [UpdatedBy] [varchar](255) NOT NULL
);
```

### Insert Requirements

For a new rule:

- Do not insert `ID`; it is identity-generated.
- Set `IsActiveFlag = 1` unless deactivation is explicitly requested.
- Retain `ProcessOrder = 10`; this legacy field is no longer in use.
- Set `DeleteSourceFiles = 0` and `ArchiveFlag = 0` unless otherwise specified.
- Set `FileCount = 0`.
- Set `LastMoveDateTime = GETDATE()` for a new rule unless the requirements specify another value.
- Set `CreatedDateTime = GETDATE()` and `UpdatedDateTime = GETDATE()`.
- Set `CreatedBy` and `UpdatedBy` to the migration author.
- Use `AI_dbmigration_agent` as the migration author.
- Resolve `DataSourceID`, `SourceFileLocationID`, and `DestinationFileLocationID` through lookup queries.
- Leave unused optional values as `NULL`.

## config.FileTransferRulesHistory

Stores a backup copy of a deleted `config.FileTransferRules` row. The history copy
is a denormalized record; location foreign keys are expanded to location
connection fields because the history table does not contain
`SourceFileLocationID`, `DestinationFileLocationID`, or
`ArchiveFileLocationID`.

| Column | SQL Type | Required | Purpose |
|---|---|---|---|
| ID | int identity | Yes | History primary key |
| FileTransferRulesID | int | No | Original `FileTransferRules.ID` |
| DataSourceID | int | No | Original datasource ID |
| IsActiveFlag | bit | No | Delete backup status; set to `0` |
| SourceType | varchar(50) | No | Source location type |
| SourceURL | varchar(100) | No | Source location URL |
| SourcePortNumber | int | No | Source location port |
| SourceAuthType | varchar(100) | No | Source authentication type |
| SourceLoginUser | varchar(100) | No | Source login user |
| SourceLoginKVSecretName | varchar(100) | No | Source Key Vault secret |
| SourceConcurrentsftpConn | int | No | Source concurrent connection count |
| DestinationType | varchar(50) | No | Destination location type |
| DestinationURL | varchar(100) | No | Destination location URL |
| DestinationPortNumber | int | No | Destination location port |
| DestinationAuthType | varchar(100) | No | Destination authentication type |
| DestinationLoginUser | varchar(100) | No | Destination login user |
| DestinationLoginKVSecretName | varchar(100) | No | Destination Key Vault secret |
| ArchiveFlag | bit | No | Archive enabled flag |
| ArchiveURL | varchar(100) | No | Archive location URL |
| ArchivePath | varchar(255) | No | Archive directory |
| ArchiveFilename | varchar(255) | No | Archive file name |
| ArchiveLoginUser | varchar(100) | No | Archive login user |
| ArchiveLoginKVSecretName | varchar(100) | No | Archive Key Vault secret |

The remaining history columns mirror the corresponding rule fields: scheduling,
paths, pattern, file count, stakeholder/notification values, notes, timestamps,
and audit fields.

```sql
CREATE TABLE [FileTransferRulesHistory]
(
    [ID] [int] IDENTITY(1,1) NOT NULL,
    [FileTransferRulesID] [int] NULL,
    [DataSourceID] [int] NULL,
    [IsActiveFlag] [bit] NULL,
    [ProcessOrder] [int] NULL,
    [DeleteSourceFiles] [bit] NULL,
    [FrequencyID] [int] NULL,
    [Schedule] [varchar](10) NULL,
    [SourceType] [varchar](50) NULL,
    [SourceURL] [varchar](100) NULL,
    [SourcePath] [varchar](255) NULL,
    [Pattern] [varchar](255) NULL,
    [SourcePortNumber] [int] NULL,
    [SourceAuthType] [varchar](100) NULL,
    [SourceLoginUser] [varchar](100) NULL,
    [SourceLoginKVSecretName] [varchar](100) NULL,
    [SourceConcurrentsftpConn] [int] NULL,
    [DestinationType] [varchar](50) NULL,
    [DestinationURL] [varchar](100) NULL,
    [DestinationPath] [varchar](255) NULL,
    [DestinationPortNumber] [int] NULL,
    [DestinationAuthType] [varchar](100) NULL,
    [DestinationLoginUser] [varchar](100) NULL,
    [DestinationLoginKVSecretName] [varchar](100) NULL,
    [ArchiveFlag] [bit] NULL,
    [ArchiveURL] [varchar](100) NULL,
    [ArchivePath] [varchar](255) NULL,
    [ArchiveFilename] [varchar](255) NULL,
    [ArchiveLoginUser] [varchar](100) NULL,
    [ArchiveLoginKVSecretName] [varchar](100) NULL,
    [FileCount] [int] NULL,
    [StakeholderName] [varchar](255) NULL,
    [StakeholderEmail] [varchar](255) NULL,
    [NotificationEmail] [varchar](255) NULL,
    [Notes] [varchar](255) NULL,
    [NextMoveDatetime] [datetime] NULL,
    [LastMoveDateTime] [datetime] NULL,
    [LastRunDateTime] [datetime] NULL,
    [CreatedDateTime] [datetime] NOT NULL,
    [CreatedBy] [varchar](255) NOT NULL,
    [UpdatedDateTime] [datetime] NOT NULL,
    [UpdatedBy] [varchar](255) NOT NULL
);
```

## FileLocations

Stores reusable SFTP, Blob, SharePoint, and other file connection definitions.

| Column | SQL Type | Required | Purpose |
|---|---|---|---|
| FileLocationID | int identity | Yes | Primary key; generated automatically |
| LocationType | varchar(50) | No | Location type such as `sftp`, `blob`, or `sharepoint` |
| LocationName | varchar(100) | Yes | Friendly lookup name |
| LocationURL | varchar(100) | Yes | Host, container, or site URL |
| PortNumber | int | No | SFTP port |
| AuthType | varchar(100) | No | Authentication type |
| LoginUser | varchar(100) | No | Login or service account |
| LoginKVSecretName | varchar(100) | No | Azure Key Vault secret name |
| ConcurrentsftpConn | int | No | Concurrent SFTP connection count |
| CreatedDateTime | datetime | Yes | Location creation timestamp |
| CreatedBy | varchar(255) | Yes | Location creator |
| UpdatedDateTime | datetime | Yes | Latest location update timestamp |
| UpdatedBy | varchar(255) | Yes | Latest location updater |

```sql
CREATE TABLE [FileLocations]
(
    [FileLocationID] [int] IDENTITY(1,1) NOT NULL,
    [LocationType] [varchar](50) NULL,
    [LocationName] [varchar](100) NOT NULL,
    [LocationURL] [varchar](100) NOT NULL,
    [PortNumber] [int] NULL,
    [AuthType] [varchar](100) NULL,
    [LoginUser] [varchar](100) NULL,
    [LoginKVSecretName] [varchar](100) NULL,
    [ConcurrentsftpConn] [int] NULL,
    [CreatedDateTime] [datetime] NOT NULL,
    [CreatedBy] [varchar](255) NOT NULL,
    [UpdatedDateTime] [datetime] NOT NULL,
    [UpdatedBy] [varchar](255) NOT NULL
);
```

### Lookup Pattern

Resolve locations using both `LocationType` and `LocationName`:

```sql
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
```

Do not hardcode `FileLocationID` values. Reuse an existing location record unless a separate location is intentionally required.

## Migration Constraints

- `SourceFileLocationID` and `DestinationFileLocationID` are required in `FileTransferRules`.
- `LocationName` and `LocationURL` are required in `FileLocations`.
- Audit columns are required on both tables.
- `Schedule` is a string even when it contains numeric scheduling values.
- Identity values must not be manually inserted.
