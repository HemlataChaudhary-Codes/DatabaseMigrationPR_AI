import base64
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import Request, urlopen

from databasemigrationagent.filetransfer_add import (
    FileTransferAddError,
    materialize_add_bundle,
)
from databasemigrationagent.filetransfer_update import (
    FileTransferUpdateError,
    materialize_update_bundle,
)
from databasemigrationagent.filetransfer_delete import (
    FileTransferDeleteError,
    materialize_delete_bundle,
)


class WorkflowError(RuntimeError):
    pass


def _branch_name(issue_key, rule_name):
    match = re.fullmatch(r"([A-Z][A-Z0-9]*)-(\d+)", issue_key)
    if not match:
        raise WorkflowError("The Jira issue key has an unsupported format.")

    project, number = match.groups()
    slug = re.sub(r"[^A-Za-z0-9]+", "_", rule_name).strip("_")
    slug = re.sub(
        r"^{}_{}_(?:FileTransfer_)?".format(re.escape(project), number),
        "",
        slug,
        flags=re.IGNORECASE,
    )
    if not slug:
        raise WorkflowError("The Jira RuleName cannot be used for a branch name.")
    return "{}_{}_FileTransfer_{}".format(project, number, slug)


def _version_info_validation_sql(migration_name):
    return (
        "SELECT [Version], [AppliedOn], [Description]\n"
        "FROM [dbo].[VersionInfo]\n"
        "WHERE [Description] = N'{}';".format(migration_name)
    )


def _build_pr_description(pr_summary, jira_link, validation_sql, migration_name):
    if "[ExampleConfigDatabase].[dbo].[FileTransferRules]" not in validation_sql:
        validation_sql = validation_sql.replace(
            "[config].[FileTransferRules]",
            "[ExampleConfigDatabase].[dbo].[FileTransferRules]",
        )
    return (
        "{}\n\nJira: {}\n\nManual validation SQL:\n```sql\n{}\n```\n\n"
        "Deployment validation (VersionInfo):\n```sql\n{}\n```".format(
            pr_summary,
            jira_link,
            validation_sql,
            _version_info_validation_sql(migration_name),
        )
    )


def _validate_insert_value_comments(sql, expected_notes=None):
    insert_pattern = re.compile(
        r"\bINSERT\s+INTO\s+(?P<table>(?:\[[^\]]+\]|[\w]+)"
        r"(?:\s*\.\s*(?:\[[^\]]+\]|[\w]+))*)\s*"
        r"\((?P<columns>[^()]*)\)\s*VALUES\s*\((?P<values>.*?)\)\s*;",
        re.IGNORECASE | re.DOTALL,
    )
    notes_value_found = False
    for match in insert_pattern.finditer(sql):
        table_name = match.group("table").split(".")[-1].strip("[]")
        columns = [
            column.strip().strip("[]")
            for column in match.group("columns").split(",")
        ]
        values = [
            line.strip()
            for line in match.group("values").splitlines()
            if line.strip()
        ]
        if len(columns) != len(values):
            raise WorkflowError(
                "Each INSERT value must have an inline comment naming its column."
            )
        for column, value_line in zip(columns, values):
            if "--" not in value_line:
                raise WorkflowError(
                    "Each INSERT value must have an inline comment naming its column."
                )
            _, comment = value_line.rsplit("--", 1)
            if comment.strip().casefold() != column.casefold():
                raise WorkflowError(
                    "Each INSERT value comment must match its column name."
                )
            if (
                expected_notes is not None
                and table_name.casefold() == "filetransferrules"
                and column.casefold() == "notes"
            ):
                notes_value_found = True
                expression = value_line.rsplit("--", 1)[0].strip().rstrip(",").strip()
                escaped_notes = expected_notes.replace("'", "''")
                expected_expressions = (
                    "'{}'".format(escaped_notes),
                    "N'{}'".format(escaped_notes),
                )
                variable_match = re.fullmatch(r"@([A-Za-z0-9_]+)", expression)
                declaration_matches = (
                    re.finditer(
                        r"(?i)\bDECLARE\s+@([A-Za-z0-9_]+)\b[^=]*=\s*(N?'(?:[^']|'')*')\s*;",
                        sql,
                    )
                    if variable_match
                    else ()
                )
                variable_values = (
                    {
                        match.group(1).casefold(): match.group(2)
                        for match in declaration_matches
                    }
                    if variable_match
                    else {}
                )
                declared_expression = variable_values.get(
                    variable_match.group(1).casefold()
                    if variable_match
                    else ""
                )
                valid_expression = expression in expected_expressions
                if declared_expression is not None:
                    valid_expression = declared_expression in expected_expressions
                if not valid_expression:
                    raise WorkflowError(
                        "FileTransferRules.Notes must exactly match the Jira Notes value."
                    )
    return notes_value_found


def _validated_bundle(
    bundle,
    issue_key,
    sprint_folder,
    expected_notes=None,
    migration_type=None,
):
    if not isinstance(bundle, dict):
        raise WorkflowError("The migration agent returned an invalid workflow bundle.")
    blockers = bundle.get("blockers")
    if not isinstance(blockers, list):
        raise WorkflowError("The workflow response must include a blockers list.")
    if blockers and migration_type not in (
        "UpdateFileTransferRule",
        "DeleteFileTransferRule",
    ):
        raise WorkflowError(
            "Jira requirements need clarification before files can be created: "
            + "; ".join(str(item) for item in blockers)
        )

    migration_name = bundle.get("migration_name")
    if not isinstance(migration_name, str):
        raise WorkflowError("The workflow response has no migration name.")
    migration_match = re.fullmatch(
        r"V(\d{17})_([A-Z][A-Z0-9]*_\d+)_(\w+)",
        migration_name,
    )
    expected_issue = issue_key.replace("-", "_")
    if not migration_match or migration_match.group(2) != expected_issue:
        raise WorkflowError(
            "The migration name must contain the Jira key and a 17-digit ID."
        )

    files = bundle.get("files")
    if not isinstance(files, list):
        raise WorkflowError("The workflow response must include a files list.")
    expected_files = {
        "src.DatabaseMigrator\\Migrations\\{}\\{}.cs".format(
            sprint_folder, migration_name
        ),
        "src.DatabaseMigrator\\Scripts\\{}\\Up\\{}.sql".format(
            sprint_folder, migration_name
        ),
        "src.DatabaseMigrator\\Scripts\\{}\\Down\\{}.sql".format(
            sprint_folder, migration_name
        ),
    }
    validated_files = {}
    for item in files:
        if not isinstance(item, dict):
            raise WorkflowError("A generated file entry is invalid.")
        path = item.get("path")
        content = item.get("content")
        if not isinstance(path, str) or not isinstance(content, str) or not content.strip():
            raise WorkflowError("Generated file paths and contents must be non-empty.")
        normalized_path = path.replace("/", "\\")
        if normalized_path not in expected_files or normalized_path in validated_files:
            raise WorkflowError(
                "Generated files must be exactly the migration class and Up/Down scripts."
            )
        validated_files[normalized_path] = content
    if set(validated_files) != expected_files:
        raise WorkflowError("The migration class and both SQL scripts are required.")

    script_label = migration_name[1:]
    script_header = "-- Script:  {}".format(script_label)
    up_script_path = (
        "src.DatabaseMigrator\\Scripts\\{}\\Up\\{}.sql".format(
            sprint_folder, migration_name
        )
    )
    down_script_path = (
        "src.DatabaseMigrator\\Scripts\\{}\\Down\\{}.sql".format(
            sprint_folder, migration_name
        )
    )
    up_lines = validated_files[up_script_path].splitlines()
    if len(up_lines) < 3 or up_lines[0] != script_header or up_lines[1] != "":
        raise WorkflowError(
            "The Up script must have a blank line after its Script comment."
        )
    down_lines = validated_files[down_script_path].splitlines()
    if (
        len(down_lines) < 4
        or down_lines[0] != script_header
        or down_lines[1] != "--DOWN SCRIPT"
        or down_lines[2] != ""
    ):
        raise WorkflowError(
            "The Down script must have a blank line after its Script and --DOWN SCRIPT comments."
        )
    for script_path in (up_script_path, down_script_path):
        notes_value_found = _validate_insert_value_comments(
            validated_files[script_path],
            expected_notes if script_path == up_script_path else None,
        )
        if (
            script_path == up_script_path
            and expected_notes is not None
            and not notes_value_found
        ):
            raise WorkflowError(
                "The FileTransferRules INSERT must include the Jira Notes value."
            )

    migration_class = validated_files[
        "src.DatabaseMigrator\\Migrations\\{}\\{}.cs".format(
            sprint_folder, migration_name
        )
    ]
    if migration_name not in migration_class:
        raise WorkflowError("The migration class name does not match its file name.")

    for field in ("validation_sql", "pr_title", "pr_description"):
        if not isinstance(bundle.get(field), str) or not bundle[field].strip():
            raise WorkflowError("The workflow response is missing {}.".format(field))
    return migration_name, validated_files


def _azure_devops_repository(remote_url):
    parsed = urlsplit(remote_url)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise WorkflowError(
            "origin must be an HTTPS Azure DevOps remote without embedded credentials."
        )

    segments = [unquote(segment) for segment in parsed.path.strip("/").split("/")]
    if parsed.hostname == "dev.azure.com" and len(segments) >= 4:
        organization, project, marker, repository = segments[:4]
        if marker.casefold() == "_git" and organization and project and repository:
            return organization, project, repository
    if (
        parsed.hostname
        and parsed.hostname.endswith(".visualstudio.com")
        and len(segments) >= 3
    ):
        project, marker, repository = segments[:3]
        if marker.casefold() == "_git" and project and repository:
            organization = parsed.hostname[: -len(".visualstudio.com")]
            return organization, project, repository
    raise WorkflowError("origin is not a supported Azure DevOps HTTPS repository URL.")


class MigrationWorkflow:
    def __init__(self, agent, repo_path, pat=None):
        self.agent = agent
        self.repo_path = Path(repo_path).resolve()
        self.pat = pat or os.getenv("AZURE_DEVOPS_PAT") or os.getenv("ADO_PAT")

    def _git_environment(self):
        if not self.pat:
            raise WorkflowError(
                "Set AZURE_DEVOPS_PAT or ADO_PAT with Azure DevOps Code Read & Write permissions."
            )
        encoded = base64.b64encode(":{}".format(self.pat).encode("utf-8")).decode(
            "ascii"
        )
        environment = os.environ.copy()
        environment["GIT_CONFIG_COUNT"] = "1"
        environment["GIT_CONFIG_KEY_0"] = "http.extraheader"
        environment["GIT_CONFIG_VALUE_0"] = "AUTHORIZATION: Basic {}".format(encoded)
        return environment

    def _git(self, *arguments, check=True, environment=None):
        result = subprocess.run(
            ["git", *arguments],
            cwd=str(self.repo_path),
            env=environment or os.environ.copy(),
            capture_output=True,
            text=True,
            check=False,
        )
        if check and result.returncode:
            detail = result.stderr.strip()
            raise WorkflowError(
                "git {} failed ({}): {}".format(
                    arguments[0],
                    result.returncode,
                    detail or "no error details",
                )
            )
        return result

    def _verify_repository(self, environment):
        if not self.repo_path.is_dir():
            raise WorkflowError("The migration repository path does not exist.")
        root = self._git("rev-parse", "--show-toplevel").stdout.strip()
        if Path(root).resolve() != self.repo_path:
            raise WorkflowError("repo-path must point to the Git repository root.")
        status = self._git("status", "--porcelain").stdout.strip()
        if status:
            raise WorkflowError(
                "The migration repository has uncommitted changes; clean it before running."
            )
        remote = self._git(
            "config", "--get", "remote.origin.url", environment=environment
        ).stdout.strip()
        organization, project, repository = _azure_devops_repository(remote)
        return organization, project, repository

    def _prepare_branch(self, branch_name, environment):
        self._git("fetch", "origin", "main", environment=environment)
        main_revision = self._git(
            "rev-parse", "refs/remotes/origin/main", environment=environment
        ).stdout.strip()
        if not main_revision:
            raise WorkflowError("origin/main was not found after fetching.")

        remote_branch = self._git(
            "ls-remote",
            "--heads",
            "origin",
            "refs/heads/{}".format(branch_name),
            check=False,
            environment=environment,
        )
        if remote_branch.returncode == 0 and remote_branch.stdout.strip():
            raise WorkflowError(
                "The feature branch already exists on origin; refusing to overwrite it."
            )

        local_branch = self._git(
            "show-ref",
            "--verify",
            "--quiet",
            "refs/heads/{}".format(branch_name),
            check=False,
        )
        if local_branch.returncode == 0:
            branch_revision = self._git(
                "rev-parse", "refs/heads/{}".format(branch_name)
            ).stdout.strip()
            if branch_revision != main_revision:
                raise WorkflowError(
                    "The local feature branch is not a clean branch from origin/main."
                )
            self._git("switch", branch_name)
        elif local_branch.returncode == 1:
            self._git("switch", "-c", branch_name, "origin/main")
        else:
            raise WorkflowError("Could not determine whether the feature branch exists.")

    def _write_files(self, files):
        written = []
        for relative_path, content in files.items():
            path = (self.repo_path / relative_path).resolve()
            try:
                path.relative_to(self.repo_path)
            except ValueError as error:
                raise WorkflowError("A generated file path escapes the repository.") from error
            if path.exists():
                raise WorkflowError(
                    "A migration output file already exists: {}".format(relative_path)
                )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
            written.append(relative_path)
        return written

    def _build(self):
        source_root = self.repo_path / "src"
        solutions = sorted(path for path in source_root.glob("*.sln") if path.is_file())
        if len(solutions) != 1:
            raise WorkflowError(
                "Expected one solution file under src; found {}.".format(len(solutions))
            )
        result = subprocess.run(
            ["dotnet", "build", str(solutions[0])],
            cwd=str(self.repo_path),
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode:
            raise WorkflowError(
                "dotnet build failed; generated files remain on the feature branch. "
                + (result.stderr.strip() or result.stdout.strip())
            )

    def _request(self, method, url, body=None):
        credentials = base64.b64encode(
            ":{}".format(self.pat).encode("utf-8")
        ).decode("ascii")
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(
            url,
            data=data,
            method=method,
            headers={
                "Accept": "application/json",
                "Authorization": "Basic {}".format(credentials),
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=20) as response:
                payload = response.read()
        except HTTPError as error:
            raise WorkflowError(
                "Azure DevOps returned HTTP {} while {} the pull request.".format(
                    error.code, method.lower()
                )
            ) from error
        except URLError as error:
            raise WorkflowError(
                "Could not reach Azure DevOps while {} the pull request.".format(
                    method.lower()
                )
            ) from error
        try:
            result = json.loads(payload)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise WorkflowError("Azure DevOps returned invalid JSON.") from error
        if not isinstance(result, dict):
            raise WorkflowError("Azure DevOps returned an unexpected response.")
        return result

    def _create_pull_request(
        self,
        organization,
        project,
        repository,
        branch_name,
        title,
        description,
    ):
        base_url = "https://dev.azure.com/{}/{}/_apis/git/repositories/{}/pullrequests".format(
            quote(organization, safe=""),
            quote(project, safe=""),
            quote(repository, safe=""),
        )
        query = urlencode(
            {
                "searchCriteria.sourceRefName": "refs/heads/{}".format(branch_name),
                "searchCriteria.targetRefName": "refs/heads/main",
                "searchCriteria.status": "active",
                "api-version": "7.1",
            }
        )
        existing = self._request("GET", "{}?{}".format(base_url, query))
        if existing.get("count", 0):
            raise WorkflowError(
                "An active pull request already exists for this feature branch."
            )

        created = self._request(
            "POST",
            "{}?api-version=7.1".format(base_url),
            {
                "sourceRefName": "refs/heads/{}".format(branch_name),
                "targetRefName": "refs/heads/main",
                "title": title,
                "description": description,
            },
        )
        pull_request_id = created.get("pullRequestId")
        if isinstance(pull_request_id, int) and not isinstance(
            pull_request_id, bool
        ):
            label_url = (
                "{}/{}/labels".format(
                    base_url,
                    pull_request_id,
                )
            )
            self._request(
                "POST",
                "{}?api-version=7.1".format(label_url),
                {"name": "AI_Agent"},
            )
        web_url = (created.get("_links") or {}).get("web", {}).get("href")
        if not isinstance(web_url, str) or not web_url:
            pull_request_id = created.get("pullRequestId")
            if isinstance(pull_request_id, int) and not isinstance(
                pull_request_id, bool
            ):
                web_url = (
                    "https://dev.azure.com/{}/{}/_git/{}/pullrequest/{}".format(
                        quote(organization, safe=""),
                        quote(project, safe=""),
                        quote(repository, safe=""),
                        pull_request_id,
                    )
                )
        if not isinstance(web_url, str) or not web_url:
            raise WorkflowError(
                "The branch was pushed, but Azure DevOps did not return a PR URL."
            )
        return web_url

    def run(self, issue_key):
        if not self.pat:
            raise WorkflowError(
                "Set AZURE_DEVOPS_PAT or ADO_PAT with Azure DevOps Code Read & Write permissions."
            )
        prepared = self.agent.generate_workflow_bundle_from_jira(issue_key)
        payload = prepared["payload"]
        bundle = prepared["bundle"]
        if payload.get("migrationType") == "AddFileTransferRule":
            try:
                bundle = materialize_add_bundle(
                    bundle,
                    payload,
                    prepared["sprint_folder"],
                )
            except FileTransferAddError as error:
                raise WorkflowError(
                    "Could not safely materialize the FileTransfer add scripts: "
                    + str(error)
                ) from error
        elif payload.get("migrationType") == "UpdateFileTransferRule":
            try:
                bundle = materialize_update_bundle(
                    bundle,
                    payload,
                    prepared.get("rule_snapshot"),
                    prepared["sprint_folder"],
                )
            except FileTransferUpdateError as error:
                raise WorkflowError(
                    "Could not safely materialize the FileTransfer update scripts: "
                    + str(error)
                ) from error
        elif payload.get("migrationType") == "DeleteFileTransferRule":
            try:
                bundle = materialize_delete_bundle(
                    bundle,
                    payload,
                    prepared.get("rule_snapshot"),
                    prepared["sprint_folder"],
                )
            except FileTransferDeleteError as error:
                raise WorkflowError(
                    "Could not safely materialize the FileTransfer delete scripts: "
                    + str(error)
                ) from error
        migration_name, files = _validated_bundle(
            bundle,
            issue_key,
            prepared["sprint_folder"],
            payload.get("notes"),
            payload.get("migrationType"),
        )
        branch_name = _branch_name(issue_key, payload["ruleName"])
        organization, project, repository = self._verify_repository(
            self._git_environment()
        )
        environment = self._git_environment()
        self._prepare_branch(branch_name, environment)

        written = self._write_files(files)
        try:
            self._build()
        except WorkflowError:
            raise

        self._git("add", "--", *written)
        self._git("diff", "--cached", "--check")
        commit_message = "{}: {}".format(issue_key, migration_name)
        self._git("commit", "-m", commit_message)
        try:
            self._git(
                "push",
                "--set-upstream",
                "origin",
                branch_name,
                environment=environment,
            )
        except WorkflowError as error:
            raise WorkflowError(
                "Migration files were committed locally, but the branch could not "
                "be pushed: {}".format(error)
            ) from error

        jira_url = os.getenv("JIRA_BASE_URL", "").rstrip("/")
        jira_link = (
            "{}/browse/{}".format(jira_url, issue_key) if jira_url else issue_key
        )
        pr_description = _build_pr_description(
            bundle["pr_description"],
            jira_link,
            bundle["validation_sql"],
            migration_name,
        )
        try:
            pull_request_url = self._create_pull_request(
                organization,
                project,
                repository,
                branch_name,
                "AI_Agent - {}".format(bundle["pr_title"]),
                pr_description,
            )
        except WorkflowError as error:
            raise WorkflowError(
                "The branch was pushed, but the pull request could not be created: "
                + str(error)
            ) from error

        return {
            "branch": branch_name,
            "migration_name": migration_name,
            "files": written,
            "pull_request_url": pull_request_url,
        }
