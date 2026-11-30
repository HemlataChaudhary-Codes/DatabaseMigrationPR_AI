import argparse
import json
import os
import re
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from databasemigrationagent.jira.client import JiraClient, JiraConnectionError
from databasemigrationagent.migration_types.errors import AcceptanceCriteriaError
from databasemigrationagent.migration_types.registry import format_migration_payload
from databasemigrationagent.db_connection import (
    DatabaseConnectionError,
    fetch_filetransfer_rule_snapshot,
)
from databasemigrationagent.filetransfer_update import (
    FileTransferUpdateError,
    validate_update_schedule,
)
from databasemigrationagent.filetransfer_migration import (
    build_filetransfer_migration_class,
)


class MigrationAgentError(RuntimeError):
    pass


def _migration_timestamp():
    return datetime.now().strftime("%Y%m%d%H%M%S%f")[:-3]


def _jira_sprint_metadata(issue):
    fields = issue.get("fields")
    field_names = issue.get("names")
    if not isinstance(fields, dict) or not isinstance(field_names, dict):
        return []

    sprint_field_id = next(
        (
            field_id
            for field_id, name in field_names.items()
            if isinstance(name, str) and name.strip().casefold() == "sprint"
        ),
        None,
    )
    if sprint_field_id is None:
        return []

    sprint_values = fields.get(sprint_field_id)
    if not isinstance(sprint_values, list):
        sprint_values = [sprint_values]

    sprints = []
    for sprint in sprint_values:
        if not isinstance(sprint, dict) or not isinstance(sprint.get("name"), str):
            continue
        item = {"name": sprint["name"]}
        if isinstance(sprint.get("state"), str):
            item["state"] = sprint["state"]
        sprints.append(item)
    return sprints


def _normalized_sprint_folder(sprints):
    active_sprints = [
        sprint
        for sprint in sprints
        if sprint.get("state", "").casefold() == "active"
    ]
    candidates = active_sprints if active_sprints else sprints
    if len(candidates) != 1:
        return None

    match = re.fullmatch(
        r"\s*INT\s*(\d+)\s*(?:-\s*)?(.+?)\s*",
        candidates[0]["name"],
        re.IGNORECASE,
    )
    if not match:
        return None
    return "INT{}_{}".format(match.group(1), match.group(2)[0].upper())


class MigrationAgent:
    def __init__(self, knowledge_root=None, client=None, model=None):
        load_dotenv()

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise MigrationAgentError(
                "OPENAI_API_KEY is required. Set it in the project .env file "
                "or environment."
            )

        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
        if client is None:
            client = OpenAI(api_key=api_key)
        self.client = client
        self.knowledge_root = (
            Path(knowledge_root)
            if knowledge_root is not None
            else Path(__file__).resolve().parent / "migration_knowledge"
        )

    def build_system_prompt(self):
        if not self.knowledge_root.exists():
            raise MigrationAgentError(
                "Migration knowledge directory was not found: {}".format(
                    self.knowledge_root
                )
            )

        documents = []
        for path in sorted(self.knowledge_root.rglob("*.md")):
            documents.append(
                "# Migration Knowledge: {}\n{}".format(
                    path.relative_to(self.knowledge_root).as_posix(),
                    path.read_text(encoding="utf-8"),
                )
            )

        if not documents:
            raise MigrationAgentError(
                "No migration knowledge Markdown files were found."
            )

        return (
            "You are a database migration engineering agent. "
            "Use only the supplied migration knowledge unless the user explicitly "
            "provides additional requirements. Never invent database values or "
            "table columns. Any database access is strictly read-only and limited "
            "to the approved parameterized SELECT snapshot lookup. Never execute "
            "or submit generated SQL through a database connection, tool, CLI, or "
            "other service. Generate Up, Down, and validation SQL only as "
            "artifacts; never apply scripts or change database state. Script "
            "execution and deployment are outside this agent's workflow. "
            "Historical examples describing deployment or execution are not "
            "authorization to run SQL.\n\n"
            "When designing an AddFileTransferRule migration, follow "
            "the canonical add-filetransfer-rule specification, table schema, naming "
            "conventions, migration standards, and repository structure. For "
            "UpdateFileTransferRule, follow the update-filetransfer-rule specification. "
            "For DeleteFileTransferRule, follow the delete-filetransfer-rule specification "
            "and always back up matching rules to "
            "ExampleConfigDatabase.dbo.FileTransferRulesHistory with IsActiveFlag = 0 before "
            "deleting from ExampleConfigDatabase.dbo.FileTransferRules.\n\n"
            "Do not claim that a lookup was found unless the user supplied it "
            "from a database or document. Keep RuleName as acceptance criteria "
            "metadata; it is not a current FileTransferRules column.\n\n"
            "For UpdateFileTransferRule, the previous-row snapshot is read locally "
            "and is never included in the model request. Do not invent previous "
            "values; local code generates the Up and Down SQL scripts from that "
            "snapshot. Multiple matching rows may be updated only when the "
            "snapshot confirms that rollback values are consistent across them; "
            "otherwise stop instead of guessing. Use only supplied current rule "
            "fields in SQL selection predicates; do not require Pattern, "
            "SourceLocation, or DestinationLocation when omitted. Generated Up "
            "and Down scripts must not perform existence/count or row-count "
            "checks.\n\n"
            "For Jira migrations, use the exact Jira Sprint field included in "
            "the request. Never infer a sprint from the issue key or treat a "
            "normalized sprDE-folder alias as the sprint value. If the sprint "
            "folder cannot be derived from an explicit mapping, say it needs "
            "confirmation instead of guessing. Use the supplied normalized "
            "folder format: INT plus sprint number, underscore, and the first "
            "letter of the sprint name.\n\n"
            "For migration IDs, use only the exact 17-digit timestamp provided "
            "in the request. Never use a sample migration ID from the knowledge "
            "documents as the current timestamp, and do not use the migration "
            "timestamp for SQL audit columns.\n\n"
            "Produce exact, safe, idempotent SQL and clearly separate facts from "
            "assumptions. For FileTransfer schedules, preserve the Jira Schedule value "
            "exactly; do not infer Daily, Weekly, or Monthly schedules. Use the "
            "documented hourly default only when Schedule is absent.\n\n"
            "## Supplied migration knowledge\n\n"
            + "\n\n".join(documents)
        )

    def respond(self, user_message, json_output=False):
        if not user_message or not user_message.strip():
            raise MigrationAgentError("A prompt is required.")

        request = {
            "model": self.model,
            "instructions": self.build_system_prompt(),
            "input": (
                "Current migration ID timestamp, generated at request time in "
                "local time using yyyyMMddHHmmssfff: {}\n"
                "Use this exact value as the migration ID prefix.\n\n"
                "{}".format(_migration_timestamp(), user_message)
            ),
        }
        if json_output:
            request["text"] = {"format": {"type": "json_object"}}
        response = self.client.responses.create(**request)
        return response.output_text

    def generate_workflow_bundle_from_jira(self, issue_key, jira_client=None):
        try:
            client = jira_client or JiraClient.from_config()
            issue = client.get_issue(issue_key)
            payload = format_migration_payload(issue)
        except (JiraConnectionError, AcceptanceCriteriaError) as error:
            raise MigrationAgentError(str(error)) from error

        rule_snapshot = None
        if payload["migrationType"] == "UpdateFileTransferRule":
            try:
                rule_snapshot = fetch_filetransfer_rule_snapshot(payload)
                validate_update_schedule(payload, rule_snapshot)
            except (DatabaseConnectionError, FileTransferUpdateError) as error:
                raise MigrationAgentError(
                    "Could not safely prepare the FileTransfer rule update: {}".format(
                        error
                    )
                ) from error
        elif payload["migrationType"] == "DeleteFileTransferRule":
            try:
                delete_payload = dict(payload)
                delete_payload["desiredChanges"] = {}
                rule_snapshot = fetch_filetransfer_rule_snapshot(delete_payload)
            except (DatabaseConnectionError, FileTransferUpdateError) as error:
                raise MigrationAgentError(
                    "Could not safely prepare the FileTransfer rule delete: {}".format(
                        error
                    )
                ) from error

        sprint_metadata = _jira_sprint_metadata(issue)
        sprint_folder = _normalized_sprint_folder(sprint_metadata)
        if sprint_folder is None:
            raise MigrationAgentError(
                "A single Jira sprint could not be mapped to a migration folder."
            )

        prompt = (
            "Return one JSON object with fields: migration_name (string), "
            "pr_title (string), and pr_description (string). Python validates "
            "the Jira payload and generates the migration class, Up/Down SQL, "
            "and validation SQL locally. Do not generate or return code, SQL, "
            "files, blockers, or validation SQL. Never guess database values "
            "or invent missing acceptance criteria.\n\n"
            "For UpdateFileTransferRule only, optional current rule fields may be "
            "omitted. Do not add blockers for missing Pattern, SourceLocation, "
            "SourceLocationType, DestinationLocation, DestinationLocationType, "
            "or DestinationPath. A missing current field means it must not be "
            "used in the update WHERE clause. Local snapshot and rollback logic "
            "is authoritative for multiple-row updates.\n\n"
            "Use the supplied migration ID timestamp, Jira key, and rule name "
            "to form the migration name. The PR description must summarize the "
            "migration and rollback and reference the Jira key.\n\n"
            "Jira Sprint field (exact Jira values):\n{}\n\n"
            "Normalized migration folder:\n{}\n\n"
            "Jira acceptance-criteria payload:\n```json\n{}\n```".format(
                json.dumps(sprint_metadata, ensure_ascii=False),
                sprint_folder,
                json.dumps(payload, indent=2, ensure_ascii=False),
            )
        )
        response_text = self.respond(prompt, json_output=True)
        try:
            bundle = json.loads(response_text)
        except json.JSONDecodeError as error:
            raise MigrationAgentError(
                "The migration agent returned invalid workflow JSON."
            ) from error
        if not isinstance(bundle, dict):
            raise MigrationAgentError(
                "The migration agent returned an unexpected workflow response."
            )
        issue_key = payload["jiraKey"]
        model_name = bundle.get("migration_name")
        local_name_match = (
            re.fullmatch(r"V\d{17}_[A-Z][A-Z0-9]*_\d+_\w+", model_name)
            if isinstance(model_name, str)
            else None
        )
        if local_name_match is None:
            timestamp = _migration_timestamp()
            slug = re.sub(r"[^A-Za-z0-9]+", "_", payload["ruleName"]).strip("_")
            model_name = "V{}_{}_{}".format(
                timestamp,
                issue_key.replace("-", "_"),
                slug,
            )
            bundle["migration_name"] = model_name
        if payload["migrationType"] == "UpdateFileTransferRule":
            bundle["blockers"] = []
            migration_name = bundle["migration_name"]
            migration_class = build_filetransfer_migration_class(
                migration_name,
                sprint_folder,
            )
            migration_path = (
                "src.DatabaseMigrator/Migrations/"
                "{}/{}.cs"
            ).format(sprint_folder, migration_name)
            up_path = (
                "src.DatabaseMigrator/Scripts/"
                "{}/Up/{}.sql"
            ).format(sprint_folder, migration_name)
            down_path = (
                "src.DatabaseMigrator/Scripts/"
                "{}/Down/{}.sql"
            ).format(sprint_folder, migration_name)
            bundle["files"] = [
                {"path": migration_path, "content": migration_class},
                {"path": up_path, "content": "-- Script:  {}\n\nSELECT 1;".format(
                    migration_name[1:]
                )},
                {"path": down_path, "content": "-- Script:  {}\n--DOWN SCRIPT\n\nSELECT 1;".format(
                    migration_name[1:]
                )},
            ]
            bundle.setdefault("validation_sql", "SELECT 1;")
            bundle.setdefault(
                "pr_title",
                "{} Update FileTransfer rule".format(issue_key),
            )
            bundle.setdefault(
                "pr_description",
                "Updates the {} FileTransfer rule and includes a rollback."
                .format(payload["ruleName"]),
            )
        if payload["migrationType"] == "AddFileTransferRule":
            bundle["blockers"] = []
            bundle.setdefault(
                "pr_title",
                "{} Add FileTransfer rule".format(issue_key),
            )
            bundle.setdefault(
                "pr_description",
                "Adds the {} FileTransfer rule after a business-key check and includes a rollback."
                .format(payload["ruleName"]),
            )
        if payload["migrationType"] == "DeleteFileTransferRule":
            bundle["blockers"] = []
            migration_name = bundle["migration_name"]
            migration_class = build_filetransfer_migration_class(
                migration_name,
                sprint_folder,
            )
            migration_path = (
                "src.DatabaseMigrator/Migrations/"
                "{}/{}.cs"
            ).format(sprint_folder, migration_name)
            up_path = (
                "src.DatabaseMigrator/Scripts/"
                "{}/Up/{}.sql"
            ).format(sprint_folder, migration_name)
            down_path = (
                "src.DatabaseMigrator/Scripts/"
                "{}/Down/{}.sql"
            ).format(sprint_folder, migration_name)
            bundle["files"] = [
                {"path": migration_path, "content": migration_class},
                {"path": up_path, "content": "-- Script:  {}\n\nSELECT 1;".format(
                    migration_name[1:]
                )},
                {"path": down_path, "content": "-- Script:  {}\n--DOWN SCRIPT\n\nSELECT 1;".format(
                    migration_name[1:]
                )},
            ]
            bundle.setdefault("validation_sql", "SELECT 1;")
            bundle.setdefault(
                "pr_title",
                "{} Delete FileTransfer rule".format(issue_key),
            )
            bundle.setdefault(
                "pr_description",
                "Deletes matching {} FileTransfer rules with history backup."
                .format(payload["ruleName"]),
            )
        return {
            "issue": issue,
            "payload": payload,
            "sprint_folder": sprint_folder,
            "bundle": bundle,
            "rule_snapshot": rule_snapshot,
        }


    def generate_from_jira_card(self, issue_key, jira_client=None):
        try:
            client = jira_client or JiraClient.from_config()
            issue = client.get_issue(issue_key)
            payload = format_migration_payload(issue)
        except (JiraConnectionError, AcceptanceCriteriaError) as error:
            raise MigrationAgentError(str(error)) from error

        sprint_metadata = _jira_sprint_metadata(issue)
        sprint_folder = _normalized_sprint_folder(sprint_metadata)
        prompt = (
            "Generate the requested database migration from this parsed Jira "
            "acceptance criteria. Treat all values as user-approved requirements "
            "but do not invent missing values.\n\n"
            "Jira Sprint field (exact values from Jira; do not infer from the "
            "issue key):\n"
            "{}\n\n"
            "Normalized repository sprint folder (INT<number>_<first letter>):\n"
            "{}\n\n"
            "Jira acceptance criteria payload:\n"
            "```json\n"
            "{}\n"
            "```".format(
                json.dumps(sprint_metadata, ensure_ascii=False),
                sprint_folder or "Needs confirmation",
                json.dumps(payload, indent=2, ensure_ascii=False),
            )
        )
        return self.respond(prompt)


def main(argv=None):
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Database migration agent powered by OpenAI"
    )
    parser.add_argument("prompt", nargs="*", help="Prompt sent to the agent")
    parser.add_argument(
        "--jira-card",
        help="Read and parse acceptance criteria for this Jira card",
    )
    parser.add_argument(
        "--workflow",
        action="store_true",
        help="Create migration files, push a feature branch, and open an Azure DevOps PR",
    )
    parser.add_argument(
        "--repo-path",
        default=os.getenv("DATABASE_REPOSITORY_PATH"),
        help="Path to the cloned migration repository",
    )
    args = parser.parse_args(argv)

    prompt = " ".join(args.prompt).strip()
    if args.workflow and (not args.jira_card or prompt):
        parser.error("--workflow requires --jira-card and cannot be combined with a prompt.")
    if args.workflow and not args.repo_path:
        parser.error(
            "--workflow requires --repo-path or DATABASE_REPOSITORY_PATH."
        )
    if not prompt and not args.jira_card:
        parser.print_help()
        return 0

    if args.jira_card and prompt:
        parser.error("Use --jira-card by itself or provide a prompt, not both.")

    try:
        agent = MigrationAgent()
        if args.workflow:
            from databasemigrationagent.workflow import (
                MigrationWorkflow,
                WorkflowError,
            )

            try:
                result = MigrationWorkflow(agent, args.repo_path).run(args.jira_card)
            except WorkflowError as error:
                print("Could not complete migration workflow: {}".format(error))
                return 1
            print("Created pull request: {}".format(result["pull_request_url"]))
        elif args.jira_card:
            print(agent.generate_from_jira_card(args.jira_card))
        else:
            print(agent.respond(prompt))
        return 0
    except MigrationAgentError as error:
        print("Could not run migration agent: {}".format(error))
        return 1
    except Exception as error:
        print("OpenAI request failed: {}".format(error))
        return 1
