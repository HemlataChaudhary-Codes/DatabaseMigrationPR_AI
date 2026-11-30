from databasemigrationagent.migration_types.errors import AcceptanceCriteriaError
from databasemigrationagent.migration_types.filefly.common import normalize_jira_path


def parse_delete_rule(criteria_fields, issue_key):
    required_fields = ("rulename", "action", "rollbackstrategy")
    missing = [field for field in required_fields if field not in criteria_fields]
    if "datasourcename" not in criteria_fields and "datasourcenames" not in criteria_fields:
        missing.append("datasourcename or datasourcenames")
    if missing:
        raise AcceptanceCriteriaError(
            "Delete acceptance criteria are missing required fields: {}".format(
                ", ".join(missing)
            )
        )
    if criteria_fields["action"].casefold() != "delete":
        raise AcceptanceCriteriaError(
            "Delete acceptance criteria Action must be Delete."
        )
    if criteria_fields["rollbackstrategy"].casefold() not in (
        "restoredeletedrule",
    ):
        raise AcceptanceCriteriaError(
            "Delete acceptance criteria RollbackStrategy must be RestoreDeletedRule."
        )

    if "datasourcenames" in criteria_fields:
        names = [
            name.strip()
            for name in criteria_fields["datasourcenames"].split(",")
            if name.strip()
        ]
        if not names:
            raise AcceptanceCriteriaError(
                "DatasourceNames must contain at least one datasource name."
            )
        datasource_names = list(dict.fromkeys(names))
        datasource_name = None
    else:
        datasource_names = [criteria_fields["datasourcename"].strip()]
        datasource_name = datasource_names[0]

    current_rule_key = {"datasourceNames": datasource_names}
    if datasource_name is not None:
        current_rule_key["datasourceName"] = datasource_name

    aliases = (
        ("sourceLocation", ("sourcelocation", "currentsourcelocation")),
        ("sourceLocationType", ("sourcelocationtype", "currentsourcelocationtype")),
        ("sourcePath", ("sourcepath", "currentsourcepath")),
        ("pattern", ("pattern", "currentpattern")),
        ("destinationLocation", ("destinationlocation", "currentdestinationlocation")),
        ("destinationLocationType", ("destinationlocationtype", "currentdestinationlocationtype")),
        ("destinationPath", ("destinationpath", "currentdestinationpath")),
    )
    for output_field, field_aliases in aliases:
        value = next(
            (criteria_fields[alias] for alias in field_aliases if alias in criteria_fields),
            None,
        )
        if value is not None:
            if output_field.endswith("Path"):
                value = normalize_jira_path(value)
            current_rule_key[output_field] = value

    return {
        "jiraKey": issue_key,
        "migrationType": "DeleteFileTransferRule",
        "action": "Delete",
        "ruleName": criteria_fields["rulename"],
        "currentRuleKey": current_rule_key,
        "migrationAuthor": "AI_dbmigration_agent",
        "rollbackStrategy": "RestoreDeletedRule",
    }
