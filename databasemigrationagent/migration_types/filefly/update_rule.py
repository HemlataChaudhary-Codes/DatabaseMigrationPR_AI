import re

from databasemigrationagent.migration_types.errors import AcceptanceCriteriaError
from databasemigrationagent.migration_types.filefly.common import (
    FREQUENCY_IDS,
    normalize_jira_path,
)


def parse_update_rule(criteria_fields, issue_key):
    optional_current_key_fields = (
        ("Pattern", ("pattern", "currentpattern")),
        ("SourcePath", ("sourcepath", "currentsourcepath")),
        ("SourceLocation", ("sourcelocation", "currentsourcelocation")),
        (
            "DestinationLocation",
            ("destinationlocation", "currentdestinationlocation"),
        ),
        ("DestinationPath", ("destinationpath", "currentdestinationpath")),
    )
    for label, aliases in (
        ("DatasourceName", ("datasourcename", "currentdatasourcename")),
        *optional_current_key_fields,
    ):
        supplied_values = {
            criteria_fields[alias]
            for alias in aliases
            if alias in criteria_fields
        }
        if len(supplied_values) > 1:
            raise AcceptanceCriteriaError(
                "Update acceptance criteria have conflicting values for {}.".format(
                    label
                )
            )

    required_fields = ("rulename", "action", "rollbackstrategy")
    missing_required = [name for name in required_fields if name not in criteria_fields]
    if not {"datasourcename", "currentdatasourcename"}.intersection(
        criteria_fields
    ):
        missing_required.insert(0, "datasourcename")
    if missing_required:
        raise AcceptanceCriteriaError(
            "Update acceptance criteria are missing required fields: {}".format(
                ", ".join(missing_required)
            )
        )
    if criteria_fields["action"].casefold() != "update":
        raise AcceptanceCriteriaError("Update acceptance criteria Action must be Update.")
    if criteria_fields["rollbackstrategy"].casefold() not in (
        "updateoldrule",
        "updaterule",
    ):
        raise AcceptanceCriteriaError(
            "Update acceptance criteria RollbackStrategy must be UpdateOldRule."
        )

    mutable_fields = {
        "isactiveflag": ("IsActiveFlag", "boolean", None),
        "activeflag": ("IsActiveFlag", "boolean", None),
        "processorder": ("ProcessOrder", "integer", None),
        "deletesourcefiles": ("DeleteSourceFiles", "boolean", None),
        "frequency": ("FrequencyID", "frequency", None),
        "frequencyid": ("FrequencyID", "frequency_id", None),
        "schedule": ("Schedule", "string", 10),
        "sourcelocation": ("SourceLocation", "location", None),
        "sourcepath": ("SourcePath", "path", 255),
        "pattern": ("Pattern", "string", 255),
        "destinationlocation": ("DestinationLocation", "location", None),
        "destinationpath": ("DestinationPath", "path", 255),
        "archivelocation": ("ArchiveLocation", "location", None),
        "archiveflag": ("ArchiveFlag", "boolean", None),
        "archivepath": ("ArchivePath", "string", 255),
        "archivefilename": ("ArchiveFilename", "string", 255),
        "stakeholdername": ("StakeholderName", "string", 255),
        "stakeholderemail": ("StakeholderEmail", "string", 255),
        "notificationemail": ("NotificationEmail", "string", 255),
        "notes": ("Notes", "string", 255),
    }
    new_location_type_fields = {
        "newsourcelocationtype": "SourceLocation",
        "newdestinationlocationtype": "DestinationLocation",
        "newarchivelocationtype": "ArchiveLocation",
    }
    location_type_field_by_column = {
        "SourceLocation": "newsourcelocationtype",
        "DestinationLocation": "newdestinationlocationtype",
        "ArchiveLocation": "newarchivelocationtype",
    }
    unsupported_update_fields = [
        name
        for name in criteria_fields
        if name.startswith(("new", "desired"))
        and name not in new_location_type_fields
        and (
            not name.startswith("new")
            or name[3:] not in mutable_fields
        )
    ]
    if unsupported_update_fields:
        raise AcceptanceCriteriaError(
            "Unsupported FileTransfer update fields: {}".format(
                ", ".join(unsupported_update_fields)
            )
        )

    desired_changes = {}
    for field_name, value in criteria_fields.items():
        if not field_name.startswith("new") or field_name in new_location_type_fields:
            continue
        column, field_type, max_length = mutable_fields[field_name[3:]]
        if column in desired_changes:
            raise AcceptanceCriteriaError(
                "Only one New field may set {}.".format(column)
            )

        if value.casefold() == "null":
            value = None
            if column == "FrequencyID":
                raise AcceptanceCriteriaError(
                    "FrequencyID cannot be NULL for an updated rule."
                )
        elif field_type == "boolean":
            normalized_value = value.casefold()
            boolean_values = {
                "0": False,
                "false": False,
                "1": True,
                "true": True,
            }
            if normalized_value not in boolean_values:
                raise AcceptanceCriteriaError(
                    "{} must be 0, 1, true, false, or NULL.".format(field_name)
                )
            value = boolean_values[normalized_value]
        elif field_type == "integer":
            if re.fullmatch(r"-?\d+", value) is None:
                raise AcceptanceCriteriaError(
                    "{} must be an integer or NULL.".format(field_name)
                )
            value = int(value)
            if not -(2**31) <= value < 2**31:
                raise AcceptanceCriteriaError(
                    "{} is outside the SQL Server int range.".format(field_name)
                )
        elif field_type == "frequency":
            frequency_id = FREQUENCY_IDS.get(value.casefold())
            if frequency_id is None:
                raise AcceptanceCriteriaError(
                    "NewFrequency must be Daily, Weekly, Monthly, or Hourly."
                )
            value = frequency_id
        elif field_type == "frequency_id":
            if (
                re.fullmatch(r"\d+", value) is None
                or int(value) not in FREQUENCY_IDS.values()
            ):
                raise AcceptanceCriteriaError(
                    "NewFrequencyID must be 2, 3, 4, or 5."
                )
            value = int(value)
        elif field_type == "path":
            if value is not None:
                value = normalize_jira_path(value)
        elif field_type == "location":
            type_field = location_type_field_by_column[column]
            if value is None:
                if column != "ArchiveLocation":
                    raise AcceptanceCriteriaError(
                        "{} cannot be cleared because its FileLocation is required."
                        .format(field_name)
                    )
            elif type_field not in criteria_fields:
                raise AcceptanceCriteriaError(
                    "{} requires New{}LocationType.".format(field_name, column)
                )
            else:
                value = {"name": value, "type": criteria_fields[type_field]}
        if isinstance(value, str) and max_length is not None and len(value) > max_length:
            raise AcceptanceCriteriaError(
                "{} must not exceed {} characters.".format(field_name, max_length)
            )
        desired_changes[column] = value

    for type_field, location_field in new_location_type_fields.items():
        if type_field in criteria_fields and location_field not in desired_changes:
            raise AcceptanceCriteriaError(
                "{} is only valid with New{}.".format(
                    type_field,
                    location_field,
                )
            )

    if not desired_changes:
        raise AcceptanceCriteriaError(
            "Update acceptance criteria must include at least one supported "
            "New<Field> value."
        )

    def supplied_current_value(label, aliases):
        for alias in aliases:
            if alias in criteria_fields:
                return criteria_fields[alias]
        return None

    current_rule_key = {
        "datasourceName": supplied_current_value(
            "DatasourceName", ("datasourcename", "currentdatasourcename")
        ),
    }
    source_location = supplied_current_value(
        "SourceLocation", ("sourcelocation", "currentsourcelocation")
    )
    if source_location is not None:
        current_rule_key["sourceLocation"] = source_location
        current_rule_key["sourceLocationType"] = criteria_fields.get(
            "currentsourcelocationtype"
        )
    source_path = supplied_current_value(
        "SourcePath", ("sourcepath", "currentsourcepath")
    )
    if source_path is not None:
        current_rule_key["sourcePath"] = normalize_jira_path(source_path)
    pattern = supplied_current_value("Pattern", ("pattern", "currentpattern"))
    if pattern is not None:
        current_rule_key["pattern"] = pattern
    destination_location = supplied_current_value(
        "DestinationLocation",
        ("destinationlocation", "currentdestinationlocation"),
    )
    if destination_location is not None:
        current_rule_key["destinationLocation"] = destination_location
        current_rule_key["destinationLocationType"] = criteria_fields.get(
            "currentdestinationlocationtype"
        )
    destination_path = supplied_current_value(
        "DestinationPath", ("destinationpath", "currentdestinationpath")
    )
    if destination_path is not None:
        current_rule_key["destinationPath"] = normalize_jira_path(
            destination_path
        )
    return {
        "jiraKey": issue_key,
        "migrationType": "UpdateFileTransferRule",
        "action": criteria_fields["action"],
        "ruleName": criteria_fields["rulename"],
        "currentRuleKey": current_rule_key,
        "desiredChanges": desired_changes,
        "migrationAuthor": "AI_dbmigration_agent",
        "rollbackStrategy": "UpdateOldRule",
    }
