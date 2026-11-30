# Migration Standards

## General Rules

Every migration must include:

- Up script
- Down script
- Rollback strategy
- Jira reference

---

## Up Script Requirements

Up scripts must be idempotent.

Running the migration multiple times must not create duplicate records.

For every `INSERT ... VALUES` statement, put each value on its own line and add
an inline comment naming its corresponding column. Keep comments in the same
order as the insert columns:

```sql
INSERT INTO [dbo].[Example] (FirstColumn, SecondColumn)
VALUES
(
    1, -- FirstColumn
    N'Example' -- SecondColumn
);
```

Preferred pattern:

```sql
IF NOT EXISTS (...)
BEGIN
    INSERT ...
END
```

---

## Update Requirements

Updates should only occur when necessary.

Preferred pattern:

```sql
UPDATE ...
WHERE ...
```

Avoid unnecessary updates.

---

## Delete Requirements

Hard deletes should be avoided unless explicitly requested.

Preferred approach:

```sql
UPDATE
SET IsActiveFlag = 0
```

When supported by the application.

---

## Down Script Requirements

Down scripts must reverse all changes made by the Up script.

Examples:

### Insert

Up:

```sql
INSERT INTO ...
```

Down:

```sql
DELETE FROM ...
```

### Update

Up:

```sql
UPDATE ...
```

Down:

```sql
UPDATE ...
```

Restore original values.

### Disable

Up:

```sql
UPDATE
SET IsActiveFlag = 0
```

Down:

```sql
UPDATE
SET IsActiveFlag = 1
```

---

## Lookup IDs

Do not hardcode environment-specific IDs.

Preferred:

```sql
DECLARE @DataSourceID INT =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'Datasource Name'
);
```

Preferred:

```sql
DECLARE @SourceFileLocationID INT =
(
    SELECT FileLocationID
    FROM config.FileLocations
    WHERE LocationType = 'sftp'
      AND LocationName = 'sftpLocal'
);
```

Avoid:

```sql
DECLARE @DataSourceID INT = 1211
```

---

## Audit Columns

When creating records:

```sql
CreatedDateTime = GETDATE()
UpdatedDateTime = GETDATE()
```

CreatedBy and UpdatedBy should use the migration author when possible.

---

## Validation Checklist

Before approving a migration:

- Migration name follows standards
- Up script exists
- Down script exists
- Up script is idempotent
- Rollback is supported
- No hardcoded IDs
- Related lookups exist
- Migration follows existing patterns

---

## VersionInfo Deployment Validation

Every pull request must include a deployment-validation query that confirms the
migration ran. The `Description` value is exactly the migration class name:

```sql
SELECT [Version], [AppliedOn], [Description]
FROM [dbo].[VersionInfo]
WHERE [Description] = N'{MigrationClassName}';
```

Add this query as a separate validation section in the PR description. Do not
include a `USE` statement; `IConfigDatabaseMigration` selects the database.

---

## FileTransfer Specific Rules

When creating FileTransferRules:

- Resolve DataSourceID from Datasources table
- Resolve FileLocationID from FileLocations table
- Use IF NOT EXISTS
- Prevent duplicate rules
- Use existing FileLocations whenever possible

Typical business key:

```sql
Pattern +
DataSourceID +
DestinationFileLocationID
```

Use the same business key in rollback logic.

## Configuration Records

Prefer:

```sql
UPDATE IsActiveFlag = 0
```

instead of:

```sql
DELETE
```

when disabling existing configuration records.

Deletion should be reserved for rollback of newly inserted records.