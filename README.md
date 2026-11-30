# Software needed
UV is an extremely fast Python package and project manager
Install UV - Go to https://docs.astral.sh/uv/getting-started/installation/#installation-methods
You will file the command for installation 
For Windows-
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

Check if installed by running this command in powershell window
uv --version

- You only need to install uv once on your machine.
uv init MyNewProject creates the following structure -
MyNewProject

.gitignore
Git exclusion rules

.python-version
Python version configuration

main.py
Application entry point

pyproject.toml
Project and dependency configuration

README.md
Project documentation

- In case of already have an existing project , simply navigate into it and run:
uv init
- To use specific python version run-
uv python install 3.12 
OR
uv python pin 3.12 --The pin command records the Python version in your .python-version file.

- Create the virtual environmen
uv venv
- Activate the virtual environment
.\.venv\Scripts\Activate.ps1

Activation is optional when using uv run.
- Instead of running python main.py, you can use:
uv run main.py

The advantage is that uv automatically manages and synchronizes the project environment before running your application.

Always commit uv.lock and pyproject.toml for your application so other developers can reproduce the same dependency environment.

- Useful uv commands
Command	              Purpose
uv init	              Initialize a project
uv venv	              Create a virtual environment
uv add requests	      Install and register a dependency
uv remove requests	  Remove a dependency
uv sync	              Synchronize the environment
uv run main.py	      Execute a Python application
uv tree	              Display the dependency tree
uv lock --upgrade	    Update dependency versions
uv add --dev pytest	  Add a development dependency
uv pip list	          List installed packages


# Database Migration Agent

An AI-assisted workflow that reads database migration acceptance criteria from
Jira, generates FluentMigrator C# and SQL artifacts, builds the migration
solution, creates an Azure DevOps branch and pull request, and applies repository
labels/title conventions.

The agent can design migrations for:

- `AddFileTransferRule`
- `UpdateFileTransferRule`
- `DeleteFileTransferRule`

Deactivating a FileTransfer rule is handled through `UpdateFileTransferRule` with
`NewIsActiveFlag: false` or `NewActiveFlag: false`.

## Safety Boundary

The agent may read database values through the approved read-only SQL MI
snapshot lookup. It must never execute generated SQL or change database state.

- SQL MI access is SELECT-only.
- The snapshot lookup is parameterized.
- Database values are not sent to the language model.
- The agent generates and validates migration artifacts only.
- Generated SQL is a review/deployment artifact; this project does not execute
  it or apply migrations.

## Prerequisites

- Python 3.13
- `uv`
- Azure CLI authenticated with `az login`
- Microsoft ODBC Driver 18 for SQL Server
- .NET SDK/build environment used by `DatabaseMigration` (Fluent migrator repo)
- Access to the configured Jira site
- Azure DevOps PAT with Code Read and Write permissions
- A clean local clone of `DatabaseMigration`
- A read-only SQL MI Entra identity for FileTransfer update/delete snapshots

Install and run project commands with `uv`:

```powershell
cd C:\path\to\DatabaseMigrationPR_AI
uv sync --frozen
```

## Environment Configuration

Copy `.env.example` to `.env` in the repository root, replace every placeholder,
and keep `.env` out of Git.

```text
OPENAI_API_KEY=your-openai-key
OPENAI_MODEL=gpt-4.1-mini

JIRA_BASE_URL=https://your-company.atlassian.net
JIRA_EMAIL=you@example.com
JIRA_API_TOKEN=your-jira-api-token

SQLMI_SERVER=your-server.database.windows.net,3342
SQLMI_DATABASE=ExampleConfigDatabase
SQLMI_CONFIG_DATABASE=ExampleConfigDatabase
SQLMI_CONFIG_SCHEMA=dbo

AZURE_DEVOPS_PAT=your-azure-devops-pat
FM-DATABASE_REPOSITORY_PATH=C:\path\to\migration-repository

ADO_ORG_URL=https://dev.azure.com/your-azure-organization
ADO_PROJECT_NAME=ExampleProject
ADO_REPO_NAME=ExampleMigrationRepository
```

The workflow accepts either `AZURE_DEVOPS_PAT` or the existing `ADO_PAT` name.
Do not put credentials in Git remotes or source files.

## Get a Jira Issue

Print Jira details and acceptance criteria:

```powershell
uv run --frozen jira-issue EX-8559
```

Print the parsed migration payload:

```powershell
uv run --frozen jira-issue EX-8559 --migration-json
```

Jira's Acceptance Criteria field is discovered by its field name. The underlying
custom-field ID does not need to be hardcoded.

## Generate a Migration Without a PR

Read a Jira card and ask the agent to format its migration payload:

```powershell
uv run --frozen databasemigrationagent --jira-card EX-8559
```

This generation path does not create a branch or pull request.

## Run the Full Jira-to-PR Workflow

Replace `DE-XXXX` with the Jira issue key:

```powershell
cd C:\path\to\DatabaseMigrationPR_AI
uv run --frozen databasemigrationagent --workflow --jira-card DE-XXXX --repo-path FM-DATABASE_REPOSITORY_PATH
```

Example:

```powershell
uv run --frozen databasemigrationagent --workflow --jira-card EX-8559 --repo-path FM-DATABASE_REPOSITORY_PATH
```

The workflow:

1. Reads the Jira card and structured Acceptance Criteria.
2. Resolves the exact Jira Sprint and migration folder.
3. For Update/Delete cards, reads only the required previous values through
   the read-only SQL MI snapshot.
4. Generates the FileTransfer migration class, Up/Down scripts, and validation SQL
   locally from the parsed Jira payload and any read-only snapshot.
5. Fails Add migrations when the business key already exists, so rollback
   cannot delete a row the migration skipped.
6. Validates required names, paths, script headers, and PR fields.
7. Builds `Example.DatabaseMigrator.sln`.
8. Creates and pushes a feature branch.
9. Creates an Azure DevOps pull request.
10. Adds `AI_Agent` to the PR label and title.

The workflow does not merge or deploy the migration. It stops instead of
overwriting an existing remote feature branch or duplicate PR.

The workflow does not execute generated SQL or apply migrations. Database
script execution and deployment are outside this agent workflow.

## FileTransfer Acceptance Criteria

### Add rule

```yaml
MigrationType: AddFileTransferRule
RuleName: Daily Zip File
Action: Create
DatasourceName: File_Source1
Pattern: Daily_db_202601_*.zip
SourceLocation: sftpLocal
SourceLocationType: sftp
SourcePath: /Drive2/incoming/DE/file_source1/IN
DestinationLocation: blobLocal
DestinationLocationType: blob
DestinationPath: /Drive2/incoming/DE/file_source1/IN
Frequency: Daily
Schedule: "0600"
RollbackStrategy: DeleteInsertedRule
```

### Update or deactivate rule

Optional current rule fields may be omitted when they are not needed to
identify the matching rows:

```yaml
MigrationType: UpdateFileTransferRule
RuleName: Weekly Quality File
Action: Update
DatasourceName: File_Source2
SourcePath: /Drive2/incoming/DE/file_source2/IN
NewPattern: quality_Report.xlsx
RollbackStrategy: UpdateOldRule
```

To deactivate matching rules:

```yaml
MigrationType: UpdateFileTransferRule
RuleName: Monthly Quality File
Action: Update
DatasourceName: File_Source3
NewIsActiveFlag: false
RollbackStrategy: UpdateOldRule
```

### Delete rule

Use `DatasourceName` for one datasource or comma-separated `DatasourceNames`
for multiple datasources:

```yaml
MigrationType: DeleteFileTransferRule
RuleName: Delete monthly rules
Action: Delete
DatasourceNames: File_Source1, File_Source2, File_Source3
SourcePath: /Drive2/incoming/DE/IN/ManualFileTransfer
DestinationLocation: blobLocal
RollbackStrategy: RestoreDeletedRule
```

Delete migrations:

- Insert matching active-rule rows into
  `ExampleConfigDatabase.dbo.FileTransferRulesHistory` with `IsActiveFlag = 0`.
- Make the history insert idempotent with `NOT EXISTS`.
- Delete the matching rows from `ExampleConfigDatabase.dbo.FileTransferRules`.
- Make the rollback restore idempotent.
- Add no explicit transaction statements; FluentMigrator/migration repository
  configuration owns the migration transaction.
- Add no existence/count or `@@ROWCOUNT` guards.

## SQL MI Update/Delete Configuration

Set:

```text
SQLMI_SERVER=your-server.database.windows.net,3342
SQLMI_DATABASE=ExampleConfigDatabase
```

Authenticate before running Update/Delete workflows:

```powershell
az login
```

The SQL MI identity must have SELECT-only access to:

- `ExampleConfigDatabase.dbo.FileTransferRules`
- `ExampleConfigDatabase.dbo.FileTransferRulesHistory`
- `ExampleConfigDatabase.dbo.FileLocations`
- `<SQLMI_CONFIG_DATABASE>.<SQLMI_CONFIG_SCHEMA>.DataSources`

Update/Delete snapshots may match multiple rows. A snapshot stops generation
when rollback values differ across matched rows or a selected location cannot
be resolved consistently.

## Repository Layout

- `src/databasemigrationagent/jira/`: Jira API client, issue formatting, and CLI
- `src/databasemigrationagent/migration_types/`: migration-type parser registry
- `src/databasemigrationagent/migration_types/FileTransfer/`: FileTransfer Add, Update,
  and Delete acceptance-criteria parsers
- `src/databasemigrationagent/agent.py`: OpenAI workflow and system guidance
- `src/databasemigrationagent/db_connection.py`: read-only SQL MI snapshot lookup
- `src/databasemigrationagent/FileTransfer_update.py`: update script materialization
- `src/databasemigrationagent/FileTransfer_delete.py`: delete/history script materialization
- `src/databasemigrationagent/workflow.py`: Git, build, Azure DevOps, and PR workflow
- `src/databasemigrationagent/migration_knowledge/`: FileTransfer and migration standards

Migration output is written to the configured migration repository under:

```text
src/Example.DatabaseMigrator/Migrations/<SprintFolder>/
src/Example.DatabaseMigrator/Scripts/<SprintFolder>/Up/
src/Example.DatabaseMigrator/Scripts/<SprintFolder>/Down/
```

## Pull Request Conventions

- PR titles include `AI_Agent -`.
- PRs receive the `AI_Agent` label.
- PR descriptions include the Jira link and manual validation SQL.
- Manual validation SQL uses fully qualified table names such as
  `[ExampleConfigDatabase].[dbo].[FileTransferRules]`.
- Version deployment validation uses `dbo.VersionInfo`.

## Ask the agent a question:
-Run this command
```
PS C:\path\to\DatabaseMigrationPR_AI> uv run python main.py "Explain FileTransfer migration standards"
```

## Tests

Run the complete Python test suite:

```powershell
cd C:\path\to\DatabaseMigrationPR_AI
uv run --frozen python -m unittest discover -p "test_*.py"
```

Build the migration solution separately:

```powershell
dotnet build C:\path\to\migration-repository\src\Example.DatabaseMigrator.sln
```
