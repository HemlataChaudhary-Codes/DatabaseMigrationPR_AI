# FileTransfer Migration Example: EX-8411 Deactivate ExampleSource Rules

## Migration Overview

This historical example represents deactivation by updating `IsActiveFlag`.
It belongs to the `UpdateFileTransferRule` workflow; use `NewIsActiveFlag: false`
or `NewActiveFlag: false` for new acceptance criteria. It is not a delete
migration and must not insert a `FileTransferRulesHistory` backup.

| Field | Value |
|---|---|
| Jira Card ID | EX-8411 |
| Migration Name | `V20261029104640929_8411_deactivate_SourceName5_filetransfer` |
| Migration Type | `DeactivateFileTransferRule` |
| Action | `Deactivate` |
| Business Goal | Deactivate multiple SourceName5 MA FileTransfer rules. |
| Datasource | `DE SourceName5 MA` |

## Rule Configuration

| Field | Required Value |
|---|---|
| DatasourceName | `DE SourceName5 MA` |
| IsActiveFlag | `0` |

This migration does not target a single named rule. It targets all FileTransfer rules associated with the `DE SourceName5 MA` datasource.

## Acceptance Criteria

```yaml
MigrationType: DeactivateFileTransferRule

Action: Deactivate

DatasourceName: DE SourceName5 MA

IsActiveFlag: false
```

## Implementation

Resolve the datasource ID by name rather than hardcoding it:

```sql
UPDATE config.FileTransferRules
SET IsActiveFlag = 0
WHERE DataSourceID =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'DE SourceName5 MA'
);
```

The update must affect every rule whose `DataSourceID` matches the resolved datasource.

## Validation

Before applying the migration:

- Confirm that datasource `DE SourceName5 MA` exists.
- Resolve its `DataSourceID` by name.
- Identify all active rules that belong to the datasource.
- Confirm that deactivation is intended for every matching rule.

After applying the migration:

- Matching FileTransfer rules have `IsActiveFlag = 0`.
- No FileTransfer rule associated with `DE SourceName5 MA` remains active.
- The migration can be reversed for the affected rules.

## Rollback

Restore `IsActiveFlag = 1` only for the rules that were active when the migration ran:

```sql
UPDATE config.FileTransferRules
SET IsActiveFlag = 1
WHERE DataSourceID =
(
    SELECT DataSourceID
    FROM ExampleConfigDatabase.dbo.DataSources
    WHERE Name = 'DE SourceName5 MA'
);
```

Do not hardcode `DataSourceID`. When implementing the rollback, preserve the original active state of each rule if it could contain a mix of active and inactive records.
```