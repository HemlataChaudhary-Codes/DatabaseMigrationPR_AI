# Repository Structure

## Overview

Every migration consists of:

1. Migration class (.cs)
2. Up SQL script
3. Down SQL script

---

## Migration Class Location

Format:

```text
src.DatabaseMigrator/Migrations/{SprintFolder}/
```

Example:

```text
src.DatabaseMigrator/Migrations/INT24_X/
```

---

## Up Script Location

Format:

```text
src.DatabaseMigrator/Scripts/{SprintFolder}/Up/
```

Example:

```text
src.DatabaseMigrator/Scripts/INT24_X/Up/
```

---

## Down Script Location

Format:

```text
src.DatabaseMigrator/Scripts/{SprintFolder}/Down/
```

Example:

```text
src.DatabaseMigrator/Scripts/INT24_X/Down/
```

Use the existing `Migrations` and `Scripts` directories inside
`src.DatabaseMigrator`. Create a sprint subdirectory only when
it does not already exist.

---

## Namespace

Format:

```csharp
Example.DatabaseMigrator.Migrations.{SprintFolder}
```

Example:

```csharp
Example.DatabaseMigrator.Migrations.EX24_G
```

---

## Example

Migration:

```text
V20260925110452107_EX_8177_FileTransfer_ExampleProduct
```

Files:

```text
src.DatabaseMigrator/Migrations/EX24_G/
    V20260925110452107_EX_8177_FileTransfer_ExampleProduct.cs

src.DatabaseMigrator/Scripts/EX24_G/Up/
    V20260925110452107_EX_8177_FileTransfer_ExampleProduct.sql

src.DatabaseMigrator/Scripts/EX24_G/Down/
    V20260925110452107_EX_8177_FileTransfer_ExampleProduct.sql
```

---

## Migration Template

Every migration class must follow:

```csharp
using FluentMigrator;
using Example.DatabaseMigrator.Abstractions.Migrations;

namespace Example.DatabaseMigrator.Migrations.{SprintFolder}
{
    [Migration({MigrationId})]
    public class {MigrationName} : Migration, IConfigDatabaseMigration
    {
        public override void Up()
        {
            Execute.Script(
                "./Scripts/{SprintFolder}/Up/{MigrationName}.sql");
        }

        public override void Down()
        {
            Execute.Script(
                "./Scripts/{SprintFolder}/Down/{MigrationName}.sql");
        }
    }
}
```

## SQL Script Headers

The first line of both SQL scripts must use this comment format, with two spaces
after the colon and without the migration name's leading `V`:

```sql
-- Script:  20260925110452107_EX_8177_FileTransfer_ExampleProduct
```

The Down script must put `--DOWN SCRIPT` on its second line.
Leave one blank line after the comment line or block before the first SQL
statement in both scripts.