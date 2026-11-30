from databasemigrationagent.jira.issues import acceptance_criteria_text
from databasemigrationagent.migration_types.common import parse_criteria_fields
from databasemigrationagent.migration_types.errors import AcceptanceCriteriaError
from databasemigrationagent.migration_types.filefly import PARSERS as FILEFLY_PARSERS


MIGRATION_PARSERS = dict(FILEFLY_PARSERS)


def format_migration_payload(issue):
    """Parse Jira acceptance criteria using the parser for its MigrationType."""
    criteria = acceptance_criteria_text(issue)
    if not criteria:
        raise AcceptanceCriteriaError(
            "The issue does not have acceptance criteria to format."
        )

    criteria_fields = parse_criteria_fields(criteria)
    issue_key = issue.get("key")
    if not isinstance(issue_key, str) or not issue_key.strip():
        raise AcceptanceCriteriaError("The Jira issue response has no issue key.")

    migration_type = criteria_fields.get("migrationtype", "").casefold()
    parser = MIGRATION_PARSERS.get(migration_type)
    if parser is None:
        raise AcceptanceCriteriaError(
            "No migration parser is registered for MigrationType {!r}.".format(
                criteria_fields.get("migrationtype")
            )
        )
    return parser(criteria_fields, issue_key)
