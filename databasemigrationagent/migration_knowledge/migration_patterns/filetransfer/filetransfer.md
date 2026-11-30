# FileTransfer

For exact SQL column types and nullability, see [table_schemas.md](./table_schemas.md).

For a complete add-rule migration specification and SQL template, see [add_filetransfer_rule.md](./add_filetransfer_rule.md).
For delete-rule behavior and the history-table backup requirement, see
[delete_filetransfer_rule.md](./delete_filetransfer_rule.md).
For a deactivation example, use
[EX_8411_deactivate_ExampleSource_filetransfer.md](./examples/EX_8411_deactivate_ExampleSource_filetransfer.md);
that is part of the Update rule workflow and is separate from a delete migration.

## Overview

FileTransfer is an internal file ingestion and movement framework developed by the Data Engineering team using Azure Data Factory (ADF).

FileTransfer runs multiple times throughout the day and copies files from source locations to destination locations according to metadata stored in the DataConfig database.

If an expected file is not available when checked, FileTransfer continues checking during future executions until the file becomes available.

## Database Execution Boundary

The migration agent may read database values through its approved read-only
snapshot query and design SQL scripts for review. It must never execute or
submit generated validation, Up, or Down SQL, or otherwise change database
state. The database identity used by the agent must have SELECT-only
permissions. Script execution and deployment are outside this agent's workflow.

## Configuration Tables

### FileTransferRules

Stores file movement rules.

```sql
SELECT *
FROM ExampleConfigDatabase.dbo.FileTransferRules
```

### FileLocations

Stores reusable source and destination locations.

```sql
SELECT *
FROM ExampleConfigDatabase.dbo.FileLocations
```

## Relationship

FileTransferRules references FileLocations to identify:

- Source location
- Destination location

A FileTransfer rule defines:

- What file to search for
- Where to search
- Where to move it
- How often it is expected
- Whether the rule is active

## Supported Frequencies

- Daily
- Weekly
- Monthly

Quarterly files should generally use Monthly frequency until quarterly scheduling support exists.

## Scenario: Add FileTransfer Rule

### Purpose

Create a new FileTransfer configuration that moves files from a source location to a destination location.

### Typical Jira Request

Example:

Add FileTransfer rule for Source quality files.

Move files from DE SFTP to Blob storage.

### Required Inputs

| Field | Required |
|---------|---------|
| RuleName | Future enhancement |
| DatasourceName | Yes |
| Pattern | Yes |
| SourceLocation | Yes |
| SourcePath | Yes |
| DestinationLocation | Yes |
| DestinationPath | Yes |
| Frequency | Yes |
| ActiveFlag | Yes |
| RollbackStrategy | Yes |

### Example Acceptance Criteria

`RuleName` is retained for migration documentation and future enhancement. It is not currently a column in `FileTransferRules`.

```yaml
MigrationType: AddFileTransferRule

Action: Create

RuleName: DE Source Daily Zip File

DatasourceName: DE Source Daily

Pattern: Daily_CED_DE_*.zip

SourceLocation: sftpLocal

SourcePath: /Drive2/incoming/DE/Source/IN

DestinationLocation: blobLocal

DestinationPath: /Drive2/incoming/DE/Source/IN

Frequency: Daily

ActiveFlag: true

RollbackStrategy: DeleteInsertedRule
```

## Migration Rules

### Up Script Requirements

The Up script must:

- Reject an existing Add rule with the same stable business key instead of
  silently skipping the insert. A skipped insert would make the Down script
  unable to distinguish a pre-existing row from one created by the migration.
- Prevent duplicate rules
- Reuse existing FileLocations records
- Follow existing FluentMigrator standards

For an Add migration, check for the duplicate business key and throw before
inserting:

```sql
IF EXISTS (...)
    THROW 50003, 'Equivalent FileTransferRule already exists.', 1;

INSERT ...
```

### Down Script Requirements

The Down script must completely reverse the change.

Typical pattern:

```sql
DELETE
FROM ExampleConfigDatabase.dbo.FileTransferRules
WHERE DataSourceID = @DataSourceID
  AND SourceFileLocationID = @SourceFileLocationID
  AND SourcePath = @SourcePath
  AND Pattern = @Pattern
  AND DestinationFileLocationID = @DestinationFileLocationID
  AND DestinationPath = @DestinationPath
```

### Validation Rules

Before creating a rule:

- Datasource exists
- Source location exists
- Destination location exists
- Rule does not already exist
- Pattern is valid

### Rollback Strategy

Create Rule:
    Delete inserted FileTransferRule record

Update Rule:
    Restore original values

Disable Rule:
    Restore ActiveFlag

## Expected Deliverables

Automation should generate:

- FluentMigrator Up()
- FluentMigrator Down()
- Migration Summary
- Pull Request Description which includes Sql script to test to manually run and test on database 

 
## Success Criteria

After deployment:

- Rule exists in FileTransferRules
- FileTransfer detects matching files
- Files move to destination
- Rollback succeeds

# Standard FileTransfer Defaults

Unless otherwise specified:

IsActiveFlag = 1

ProcessOrder = 10

DeleteSourceFiles = 0

ArchiveFlag = 0

FileCount = 0

LastMoveDateTime = GETDATE()

CreatedDateTime = GETDATE()

UpdatedDateTime = GETDATE()

CreatedBy = AI_dbmigration_agent

UpdatedBy = AI_dbmigration_agent

# Frequency Mapping

| Frequency | FrequencyID | Schedule |
|---|---:|---|
| Daily | 2 | Time of day in 24-hour `HHmm` format |
| Weekly | 3 | Day of week: `1` Sunday through `7` Saturday |
| Monthly | 4 | Day of month |
| Hourly | 5 | Minute within each hour in `mm` format; defaults to `00` |

`FrequencyID` selects the interval; `Schedule` selects when the rule runs within that interval. Preserve Schedule as a string, including leading zeroes. Do not guess missing Daily, Weekly, or Monthly schedules.

# FileLocations

## Purpose

The FileLocations table stores reusable connection definitions used by FileTransfer rules.

FileTransferRules references FileLocations using:

- SourceFileLocationID
- DestinationFileLocationID
- ArchiveFileLocationID

When creating a FileTransfer rule, do not hardcode FileLocationID values.

Always retrieve IDs using LocationType and LocationName.

Example:

```sql
DECLARE @SourceFileLocationID INT =
(
    SELECT FileLocationID
    FROM FileLocations
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpLocal'
);

DECLARE @DestinationFileLocationID INT =
(
    SELECT FileLocationID
    FROM FileLocations
    WHERE LocationType = 'blob'
      AND LocationName = 'blobLocal'
);
```

## Common Locations

### sftpLocal

Type:

```text
sftp
```

Used for:

```text
DE / Local SFTP connections
```

### blobLocal

Type:

```text
blob
```

Used for:

```text
Azure Blob storage destinations
```

## FileLocations Table Structure

| Column | Purpose |
|----------|----------|
| FileLocationID | Primary key |
| LocationType | sftp, blob, sharepoint |
| LocationName | Friendly name used by migrations |
| LocationURL | Host, site URL, or container |
| PortNumber | Used for sftp connections |
| AuthType | Used for sftp connections |
| LoginUser | Service account |
| LoginKVSecretName | Key Vault secret name |
| ConcurrentSftpConn | Concurrent transfer count |
| CreatedDateTime | Audit field |
| CreatedBy | Audit field |
| UpdatedDateTime | Audit field |
| UpdatedBy | Audit field |

## Migration Rules

When adding a FileTransferRule:

1. First confirm Source Location exists.
2. First confirm Destination Location exists.
3. Reuse existing FileLocations records whenever possible.
4. Create a new FileLocation only if an equivalent location does not already exist.
5. Resolve FileLocationIDs using lookup queries.

## Validation Checklist

Before generating a FileTransfer migration:

- Source Location exists
- Destination Location exists
- LocationType is valid
- LocationName is valid

Common values:

```text
sftpLocal
blobLocal
```