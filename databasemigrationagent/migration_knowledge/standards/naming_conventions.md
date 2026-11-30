# Migration Naming Conventions

## Migration ID

Migration IDs must be generated using the following format:

```text
yyyyMMddHHmmssfff
```

Example:

```text
20260925110452107
```

Migration IDs must be unique.
The application supplies the current local timestamp in `yyyyMMddHHmmssfff`
format for each generation request. Use that exact value for the new migration
ID. Dates in the examples below are historical and must not be reused.

---

## Jira Ticket Format

Jira ticket keys must be converted:

```text
EX-8177
```

to

```text
EX_8177
```

---

## Migration Name Format

Format:

```text
V{MigrationId}_{JiraKey}_{Description}
```

Example:

```text
V20260925110452107_EX_8177_FileTransfer_ExampleProduct
```

---

## Description Rules

Description should:

- Use underscores instead of spaces
- Contain only letters, numbers and underscores
- Avoid special characters
- Clearly identify the purpose of the migration

Good:

```text
FileTransfer_ExampleProduct
Add_Datasource_Source_Quality
FieldMapping_ExampleProvider
```

Bad:

```text
FileTransfer-ExampleProduct
Example Product Migration
Fix Stuff
```

---

## Migration Class Name

Migration class name must be identical to migration name.

Example:

```csharp
public class V20260925110452107_EX_8177_FileTransfer_ExampleProduct
```

---

## Script File Names

Up and Down script names must match the migration name.

Example:

```text
V20260925110452107_EX_8177_FileTransfer_ExampleProduct.sql
```

---

## Sprint Folder Naming

Sprint names from Jira must be normalized.

The Jira Sprint field value is the source of truth for the sprint name. A
normalized folder name is a separate repository alias, not a sprint value.
Build the folder from the sprint number and only the first letter of the sprint
name. Never append the full sprint name or derive the sprint number from the
Jira issue key.

Examples:

| Jira Sprint | Folder |
|------------|---------|
| EX 20 - Alpha | EX20_A |
| EX 21 - Beta | EX21_B |
| EX 24 - Gamma | EX24_G |

Format:

```text
INT{SprintNumber}_{FirstLetterOfSprintName}
```