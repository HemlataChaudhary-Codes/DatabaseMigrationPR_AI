import re

from databasemigrationagent.migration_types.errors import AcceptanceCriteriaError
from databasemigrationagent.migration_types.filefly.common import (
    FREQUENCY_IDS,
    normalize_jira_path,
)


def parse_add_rule(criteria_fields, issue_key):
    required_fields = (
        "migrationtype",
        "action",
        "rulename",
        "datasourcename",
        "pattern",
        "sourcelocation",
        "sourcelocationtype",
        "sourcepath",
        "destinationlocation",
        "destinationlocationtype",
        "destinationpath",
        "frequency",
        "rollbackstrategy",
    )
    missing_fields = [name for name in required_fields if name not in criteria_fields]
    if missing_fields:
        raise AcceptanceCriteriaError(
            "Acceptance criteria are missing required fields: {}".format(
                ", ".join(missing_fields)
            )
        )

    if criteria_fields["action"].casefold() != "create":
        raise AcceptanceCriteriaError(
            "AddFileTransferRule Action must be Create."
        )
    if criteria_fields["rollbackstrategy"].casefold() != "deleteinsertedrule":
        raise AcceptanceCriteriaError(
            "AddFileTransferRule RollbackStrategy must be DeleteInsertedRule."
        )

    active_flag = criteria_fields.get("activeflag", "true").casefold()
    if active_flag not in ("true", "false"):
        raise AcceptanceCriteriaError("ActiveFlag must be true or false.")

    frequency = criteria_fields["frequency"].strip()
    frequency_id = FREQUENCY_IDS.get(frequency.casefold())
    if frequency_id is None:
        raise AcceptanceCriteriaError(
            "Frequency must be Daily, Weekly, Monthly, or Hourly."
        )

    schedule = criteria_fields.get("schedule")
    if schedule is None:
        if frequency.casefold() == "hourly":
            schedule = "00"
        else:
            raise AcceptanceCriteriaError(
                "Schedule is required for {} rules.".format(frequency)
            )

    if frequency.casefold() == "daily":
        if (
            re.fullmatch(r"\d{4}", schedule) is None
            or int(schedule[:2]) > 23
            or int(schedule[2:]) > 59
        ):
            raise AcceptanceCriteriaError(
                "Daily Schedule must be a valid 24-hour HHmm value."
            )
    elif frequency.casefold() == "weekly":
        if schedule not in ("1", "2", "3", "4", "5", "6", "7"):
            raise AcceptanceCriteriaError(
                "Weekly Schedule must be a day number from 1 (Sunday) to 7 (Saturday)."
            )
    elif frequency.casefold() == "monthly":
        if re.fullmatch(r"\d{1,2}", schedule) is None or not 1 <= int(schedule) <= 31:
            raise AcceptanceCriteriaError(
                "Monthly Schedule must be a day of the month from 1 to 31."
            )
    elif (
        re.fullmatch(r"\d{2}", schedule) is None
        or int(schedule) > 59
    ):
        raise AcceptanceCriteriaError(
            "Hourly Schedule must be a minute value from 00 to 59."
        )

    delete_source_files = criteria_fields.get("deletesourcefiles", "0").casefold()
    delete_source_values = {
        "0": False,
        "false": False,
        "1": True,
        "true": True,
    }
    if delete_source_files not in delete_source_values:
        raise AcceptanceCriteriaError("DeleteSourceFiles must be 0, 1, true, or false.")

    return {
        "jiraKey": issue_key,
        "migrationType": criteria_fields["migrationtype"],
        "action": criteria_fields["action"],
        "ruleName": criteria_fields["rulename"],
        "datasourceName": criteria_fields["datasourcename"],
        "pattern": criteria_fields["pattern"],
        "source": {
            "location": criteria_fields["sourcelocation"],
            "locationType": criteria_fields["sourcelocationtype"],
            "path": normalize_jira_path(criteria_fields["sourcepath"]),
        },
        "destination": {
            "location": criteria_fields["destinationlocation"],
            "locationType": criteria_fields["destinationlocationtype"],
            "path": normalize_jira_path(criteria_fields["destinationpath"]),
        },
        "notes": criteria_fields.get("notes"),
        "frequency": frequency,
        "frequencyId": frequency_id,
        "schedule": schedule,
        "activeFlag": active_flag == "true",
        "processOrder": 10,
        "deleteSourceFiles": delete_source_values[delete_source_files],
        "archiveFlag": False,
        "fileCount": 0,
        "migrationAuthor": "AI_dbmigration_agent",
        "rollbackStrategy": criteria_fields["rollbackstrategy"],
    }
