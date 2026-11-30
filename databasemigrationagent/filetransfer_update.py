import re

from databasemigrationagent.migration_types.common import (
    qualified_datasources_table,
)


class FileTransferUpdateError(ValueError):
    pass


CHANGE_COLUMNS = {
    "IsActiveFlag": "IsActiveFlag",
    "ProcessOrder": "ProcessOrder",
    "DeleteSourceFiles": "DeleteSourceFiles",
    "FrequencyID": "FrequencyID",
    "Schedule": "Schedule",
    "SourceLocation": "SourceFileLocationID",
    "SourcePath": "SourcePath",
    "Pattern": "Pattern",
    "DestinationLocation": "DestinationFileLocationID",
    "DestinationPath": "DestinationPath",
    "ArchiveLocation": "ArchiveFileLocationID",
    "ArchiveFlag": "ArchiveFlag",
    "ArchivePath": "ArchivePath",
    "ArchiveFilename": "ArchiveFilename",
    "StakeholderName": "StakeholderName",
    "StakeholderEmail": "StakeholderEmail",
    "NotificationEmail": "NotificationEmail",
    "Notes": "Notes",
}
SNAPSHOT_COLUMNS = {
    field: column
    for field, column in CHANGE_COLUMNS.items()
    if field not in ("SourceLocation", "DestinationLocation", "ArchiveLocation")
}
_KEY_FIELDS = {
    "SourceLocation",
    "SourcePath",
    "Pattern",
    "DestinationLocation",
    "DestinationPath",
}
_FREQUENCY_IDS = {
    "daily": 2,
    "weekly": 3,
    "monthly": 4,
    "hourly": 5,
}
_FREQUENCIES_BY_ID = {value: key for key, value in _FREQUENCY_IDS.items()}


def _validate_snapshot(payload, snapshot):
    desired_changes = payload.get("desiredChanges")
    current_key = payload.get("currentRuleKey")
    if not isinstance(desired_changes, dict) or not desired_changes:
        raise FileTransferUpdateError("The FileTransfer update has no desired field values.")
    if not isinstance(current_key, dict) or not isinstance(snapshot, dict):
        raise FileTransferUpdateError("The FileTransfer update snapshot is invalid.")
    if not isinstance(snapshot.get("previousValues"), dict):
        raise FileTransferUpdateError("The FileTransfer update snapshot has no previous values.")
    if not snapshot.get("matchCount") or not isinstance(
        snapshot["matchCount"], int
    ):
        raise FileTransferUpdateError(
            "The SQL MI lookup did not return matched FileTransfer rules."
        )

    for field in desired_changes:
        if field not in CHANGE_COLUMNS:
            raise FileTransferUpdateError("The update requested an unsupported FileTransfer field.")
        if field in ("SourceLocation", "DestinationLocation"):
            continue
        if field == "ArchiveLocation":
            continue
        column = CHANGE_COLUMNS[field]
        if column not in snapshot["previousValues"]:
            raise FileTransferUpdateError(
                "The SQL MI snapshot is missing a previous {} value.".format(column)
            )

    if "FrequencyID" in desired_changes or "Schedule" in desired_changes:
        for field in ("FrequencyID", "Schedule"):
            column = CHANGE_COLUMNS[field]
            if column not in snapshot["previousValues"]:
                raise FileTransferUpdateError(
                    "The SQL MI snapshot is missing a previous {} value.".format(
                        column
                    )
                )

    if not isinstance(current_key.get("datasourceName"), str):
        raise FileTransferUpdateError(
            "The Jira current rule key is missing DatasourceName."
        )
    return desired_changes


def validate_update_schedule(payload, snapshot):
    desired_changes = _validate_snapshot(payload, snapshot)
    if not {"FrequencyID", "Schedule"}.intersection(desired_changes):
        return

    previous_values = snapshot["previousValues"]
    frequency_id = desired_changes.get(
        "FrequencyID",
        previous_values.get("FrequencyID"),
    )
    frequency = _FREQUENCIES_BY_ID.get(frequency_id)
    if frequency is None:
        raise FileTransferUpdateError(
            "The effective frequency is unsupported for Schedule validation."
        )

    schedule = desired_changes.get("Schedule", previous_values.get("Schedule"))
    if not isinstance(schedule, str):
        raise FileTransferUpdateError(
            "A valid Schedule is required when changing Frequency or Schedule."
        )
    if frequency == "daily":
        valid = (
            re.fullmatch(r"\d{4}", schedule) is not None
            and int(schedule[:2]) <= 23
            and int(schedule[2:]) <= 59
        )
    elif frequency == "weekly":
        valid = schedule in ("1", "2", "3", "4", "5", "6", "7")
    elif frequency == "monthly":
        valid = (
            re.fullmatch(r"\d{1,2}", schedule) is not None
            and 1 <= int(schedule) <= 31
        )
    else:
        valid = (
            re.fullmatch(r"\d{2}", schedule) is not None
            and int(schedule) <= 59
        )
    if not valid:
        raise FileTransferUpdateError(
            "The effective Schedule is invalid for the effective Frequency."
        )


def _literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return "N'{}'".format(value.replace("'", "''"))
    raise FileTransferUpdateError(
        "A previous FileTransfer value has an unsupported SQL data type."
    )


def _location_id_expression(location):
    if location is None:
        return "NULL"
    if not isinstance(location, dict) or not location.get("name"):
        raise FileTransferUpdateError("A FileLocation lookup is incomplete.")
    location_type = location.get("type")
    if location_type is None:
        type_predicate = "[LocationType] IS NULL"
    else:
        type_predicate = "[LocationType] = {}".format(_literal(location_type))
    return (
        "(SELECT [FileLocationID]\n"
        "     FROM [config].[FileLocations]\n"
        "     WHERE {}\n"
        "       AND [LocationName] = {})".format(
            type_predicate,
            _literal(location["name"]),
        )
    )


def _datasource_id_expression(datasource_name):
    return (
        "(SELECT [DataSourceID]\n"
        "     FROM {}\n"
        "     WHERE [Name] = {})".format(
            qualified_datasources_table(),
            _literal(datasource_name),
        )
    )


def _location_value(name, location_type):
    if name is None:
        return None
    return {"name": name, "type": location_type}


def _previous_value(field, payload, snapshot):
    key = payload["currentRuleKey"]
    if field == "SourceLocation":
        return _location_value(
            key["sourceLocation"],
            snapshot["currentSourceLocationType"],
        )
    if field == "DestinationLocation":
        return _location_value(
            key["destinationLocation"],
            snapshot["currentDestinationLocationType"],
        )
    if field == "ArchiveLocation":
        return _location_value(
            snapshot["currentArchiveLocation"],
            snapshot["currentArchiveLocationType"],
        )
    column = CHANGE_COLUMNS[field]
    return snapshot["previousValues"][column]


def _field_expression(field, value):
    if field in (
        "SourceLocation",
        "DestinationLocation",
        "ArchiveLocation",
    ):
        return _location_id_expression(value)
    return _literal(value)


def _key_values(payload, snapshot, use_desired):
    key = payload["currentRuleKey"]
    values = {
        "datasourceName": key["datasourceName"],
    }
    if "sourceLocation" in key:
        values["sourceLocation"] = _location_value(
            key["sourceLocation"],
            snapshot.get("currentSourceLocationType"),
        )
    if "sourcePath" in key:
        values["sourcePath"] = key["sourcePath"]
    if "pattern" in key:
        values["pattern"] = key["pattern"]
    if "destinationLocation" in key:
        values["destinationLocation"] = _location_value(
            key["destinationLocation"],
            snapshot.get("currentDestinationLocationType"),
        )
    if "destinationPath" in key:
        values["destinationPath"] = key["destinationPath"]
    if use_desired:
        desired = payload["desiredChanges"]
        if "SourceLocation" in desired:
            values["sourceLocation"] = desired["SourceLocation"]
        if "SourcePath" in desired:
            values["sourcePath"] = desired["SourcePath"]
        if "Pattern" in desired:
            values["pattern"] = desired["Pattern"]
        if "DestinationLocation" in desired:
            values["destinationLocation"] = desired["DestinationLocation"]
        if "DestinationPath" in desired:
            values["destinationPath"] = desired["DestinationPath"]
    return values


def _key_predicates(key_values):
    return [
        "[DataSourceID] = {}".format(
            _datasource_id_expression(key_values["datasourceName"])
        ),
    ] + [
        predicate
        for predicate in (
            (
                "[SourceFileLocationID] = {}".format(
                    _location_id_expression(key_values["sourceLocation"])
                )
                if "sourceLocation" in key_values
                else None
            ),
            (
                _value_predicate("SourcePath", key_values["sourcePath"])
                if "sourcePath" in key_values
                else None
            ),
            (
                _value_predicate("Pattern", key_values["pattern"])
                if "pattern" in key_values
                else None
            ),
            (
                "[DestinationFileLocationID] = {}".format(
                    _location_id_expression(
                        key_values["destinationLocation"]
                    )
                )
                if "destinationLocation" in key_values
                else None
            ),
            (
                _value_predicate(
                    "DestinationPath", key_values["destinationPath"]
                )
                if "destinationPath" in key_values
                else None
            ),
        )
        if predicate is not None
    ]


def _value_predicate(field, value):
    column = CHANGE_COLUMNS[field]
    if value is None:
        return "[{}] IS NULL".format(column)
    return "[{}] = {}".format(column, _field_expression(field, value))


def _where_predicates(payload, snapshot, use_desired):
    key_values = _key_values(payload, snapshot, use_desired)
    predicates = _key_predicates(key_values)
    desired_changes = payload["desiredChanges"]
    for field in desired_changes:
        if field in _KEY_FIELDS:
            continue
        value = (
            desired_changes[field]
            if use_desired
            else _previous_value(field, payload, snapshot)
        )
        predicates.append(_value_predicate(field, value))
    if ("FrequencyID" in desired_changes) != ("Schedule" in desired_changes):
        unchanged_field = (
            "Schedule" if "FrequencyID" in desired_changes else "FrequencyID"
        )
        predicates.append(
            _value_predicate(
                unchanged_field,
                snapshot["previousValues"][CHANGE_COLUMNS[unchanged_field]],
            )
        )
    return predicates


def _render_update_script(migration_name, payload, snapshot, rollback):
    desired_changes = _validate_snapshot(payload, snapshot)
    if rollback:
        changes = {
            field: _previous_value(field, payload, snapshot)
            for field in desired_changes
        }
        predicates = _where_predicates(payload, snapshot, use_desired=True)
        header = (
            "-- Script:  {}\n"
            "--DOWN SCRIPT\n\n".format(migration_name[1:])
        )
        action_label = "Restore"
    else:
        changes = desired_changes
        predicates = _where_predicates(payload, snapshot, use_desired=False)
        header = "-- Script:  {}\n\n".format(migration_name[1:])
        action_label = "Set"

    assignments = [
        (
            CHANGE_COLUMNS[field],
            _field_expression(field, value),
            "{} {}".format(action_label, CHANGE_COLUMNS[field]),
        )
        for field, value in changes.items()
    ]
    assignments.extend(
        (
            ("UpdatedDateTime", "GETDATE()", "UpdatedDateTime"),
            (
                "UpdatedBy",
                _literal(payload["migrationAuthor"]),
                "UpdatedBy",
            ),
        )
    )
    set_lines = [
        "    [{}] = {}{} -- {}".format(
            column,
            expression,
            "," if index < len(assignments) - 1 else "",
            label,
        )
        for index, (column, expression, label) in enumerate(assignments)
    ]
    action = "rollback" if rollback else "update"
    return (
        header
        + "UPDATE [config].[FileTransferRules]\n"
        + "SET\n"
        + "\n".join(set_lines)
        + "\nWHERE {}\n".format(predicates[0])
        + "\n".join(
            "  AND {}".format(predicate) for predicate in predicates[1:]
        )
        + ";"
    )


def _validation_sql(payload, snapshot):
    desired_changes = payload["desiredChanges"]
    selected_columns = ["[ID]"]
    for field in desired_changes:
        column = CHANGE_COLUMNS[field]
        if column not in selected_columns:
            selected_columns.append("[{}]".format(column))
    predicates = _where_predicates(payload, snapshot, use_desired=True)
    return (
        "SELECT {}\n"
        "FROM [ExampleConfigDatabase].[dbo].[FileTransferRules]\n"
        "WHERE {}\n"
        "{};".format(
            ", ".join(selected_columns),
            predicates[0],
            "\n".join("  AND {}".format(predicate) for predicate in predicates[1:]),
        )
    )


def materialize_update_bundle(bundle, payload, snapshot, sprint_folder):
    if not isinstance(bundle, dict):
        raise FileTransferUpdateError("The workflow response is invalid.")
    migration_name = bundle.get("migration_name")
    if not isinstance(migration_name, str) or not migration_name:
        raise FileTransferUpdateError("The update workflow has no migration name.")
    prefix = "src.DatabaseMigrator\\Scripts\\{}\\".format(
        sprint_folder
    )
    up_path = prefix + "Up\\{}.sql".format(migration_name)
    down_path = prefix + "Down\\{}.sql".format(migration_name)
    files = bundle.get("files")
    if not isinstance(files, list):
        raise FileTransferUpdateError("The update workflow has no files list.")

    materialized_files = []
    for item in files:
        if not isinstance(item, dict):
            materialized_files.append(item)
            continue
        path = item.get("path")
        normalized_path = path.replace("/", "\\") if isinstance(path, str) else None
        if normalized_path in (up_path, down_path):
            continue
        materialized_files.append(item)
    materialized_files.extend(
        (
            {
                "path": up_path,
                "content": _render_update_script(
                    migration_name, payload, snapshot, rollback=False
                ),
            },
            {
                "path": down_path,
                "content": _render_update_script(
                    migration_name, payload, snapshot, rollback=True
                ),
            },
        )
    )

    result = dict(bundle)
    result["files"] = materialized_files
    result["validation_sql"] = _validation_sql(payload, snapshot)
    description = result.get("pr_description")
    if not isinstance(description, str):
        raise FileTransferUpdateError("The workflow response has no PR description.")
    result["pr_description"] = (
        description.rstrip()
        + "\n\nRollback restores the previous values from a read-only SQL MI "
        "snapshot captured during generation. The database snapshot is not "
        "sent to the language model."
    )
    return result
