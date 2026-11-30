from databasemigrationagent.filetransfer_migration import build_filetransfer_migration_class
from databasemigrationagent.migration_types.common import (
    qualified_datasources_table,
)


class FileTransferAddError(ValueError):
    pass


def _literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return "N'{}'".format(value.replace("'", "''"))
    raise FileTransferAddError("A FileTransfer add value has an unsupported SQL type.")


def _required_location(payload, field):
    location = payload.get(field)
    if not isinstance(location, dict):
        raise FileTransferAddError("The FileTransfer add {} is invalid.".format(field))
    name = location.get("location")
    location_type = location.get("locationType")
    if not isinstance(name, str) or not name.strip():
        raise FileTransferAddError(
            "The FileTransfer add {} name is required.".format(field)
        )
    if not isinstance(location_type, str) or not location_type.strip():
        raise FileTransferAddError(
            "The FileTransfer add {} type is required.".format(field)
        )
    return name, location_type


def _validated_payload(payload):
    if (
        not isinstance(payload, dict)
        or payload.get("migrationType") != "AddFileTransferRule"
    ):
        raise FileTransferAddError("The FileTransfer add payload is invalid.")
    for field in ("jiraKey", "ruleName", "datasourceName"):
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            raise FileTransferAddError(
                "The FileTransfer add {} is required.".format(field)
            )
    source_name, source_type = _required_location(payload, "source")
    destination_name, destination_type = _required_location(
        payload,
        "destination",
    )
    for location in ("source", "destination"):
        path = payload[location].get("path")
        if not isinstance(path, str) or not path.strip():
            raise FileTransferAddError(
                "The FileTransfer {} path is required.".format(location)
            )
        if len(path) > 255:
            raise FileTransferAddError(
                "The FileTransfer {} path exceeds 255 characters.".format(location)
            )
    if not isinstance(payload.get("pattern"), str) or not payload["pattern"].strip():
        raise FileTransferAddError("The FileTransfer pattern is required.")
    if len(payload["pattern"]) > 255:
        raise FileTransferAddError("The FileTransfer pattern exceeds 255 characters.")
    if type(payload.get("frequencyId")) is not int or payload["frequencyId"] not in (
        2,
        3,
        4,
        5,
    ):
        raise FileTransferAddError("The FileTransfer frequency is invalid.")
    if (
        not isinstance(payload.get("schedule"), str)
        or not payload["schedule"]
        or len(payload["schedule"]) > 10
    ):
        raise FileTransferAddError("The FileTransfer schedule is invalid.")
    if not isinstance(payload.get("activeFlag"), bool):
        raise FileTransferAddError("The FileTransfer active flag is invalid.")
    if not isinstance(payload.get("deleteSourceFiles"), bool):
        raise FileTransferAddError("The FileTransfer DeleteSourceFiles value is invalid.")
    if payload.get("notes") is not None and not isinstance(payload["notes"], str):
        raise FileTransferAddError("The FileTransfer Notes value must be text or NULL.")
    if (
        not isinstance(payload.get("migrationAuthor"), str)
        or not payload["migrationAuthor"].strip()
        or len(payload["migrationAuthor"]) > 255
    ):
        raise FileTransferAddError("The FileTransfer migration author is invalid.")
    if payload.get("notes") is not None and len(payload["notes"]) > 255:
        raise FileTransferAddError("The FileTransfer Notes value exceeds 255 characters.")
    rollback_strategy = payload.get("rollbackStrategy")
    if (
        not isinstance(rollback_strategy, str)
        or rollback_strategy.casefold() != "deleteinsertedrule"
    ):
        raise FileTransferAddError(
            "The FileTransfer add rollback strategy must be DeleteInsertedRule."
        )
    return source_name, source_type, destination_name, destination_type


def _lookup_declarations(
    payload,
    source_name,
    source_type,
    destination_name,
    destination_type,
):
    return (
        "DECLARE @DataSourceID INT =\n"
        "(\n"
        "    SELECT [DataSourceID]\n"
        "    FROM {}\n"
        "    WHERE [Name] = {}\n"
        ");\n\n"
        "DECLARE @SourceFileLocationID INT =\n"
        "(\n"
        "    SELECT [FileLocationID]\n"
        "    FROM [config].[FileLocations]\n"
        "    WHERE [LocationType] = {}\n"
        "      AND [LocationName] = {}\n"
        ");\n\n"
        "DECLARE @DestinationFileLocationID INT =\n"
        "(\n"
        "    SELECT [FileLocationID]\n"
        "    FROM [config].[FileLocations]\n"
        "    WHERE [LocationType] = {}\n"
        "      AND [LocationName] = {}\n"
        ");\n\n"
        "DECLARE @SourcePath VARCHAR(255) = {};\n"
        "DECLARE @Pattern VARCHAR(255) = {};\n"
        "DECLARE @DestinationPath VARCHAR(255) = {};\n"
        "DECLARE @FrequencyID INT = {};\n"
        "DECLARE @Schedule VARCHAR(10) = {};\n"
        "DECLARE @IsActiveFlag BIT = {};\n"
        "DECLARE @ProcessOrder INT = 10;\n"
        "DECLARE @DeleteSourceFiles BIT = {};\n"
        "DECLARE @ArchiveFlag BIT = 0;\n"
        "DECLARE @FileCount INT = 0;\n"
        "DECLARE @MigrationAuthor VARCHAR(255) = {};\n\n"
    ).format(
        qualified_datasources_table(),
        _literal(payload["datasourceName"]),
        _literal(source_type),
        _literal(source_name),
        _literal(destination_type),
        _literal(destination_name),
        _literal(payload["source"]["path"]),
        _literal(payload["pattern"]),
        _literal(payload["destination"]["path"]),
        payload["frequencyId"],
        _literal(payload["schedule"]),
        _literal(payload["activeFlag"]),
        _literal(payload["deleteSourceFiles"]),
        _literal(payload["migrationAuthor"]),
    )


def _key_predicates():
    return (
        "DataSourceID = @DataSourceID\n"
        "      AND SourceFileLocationID = @SourceFileLocationID\n"
        "      AND SourcePath = @SourcePath\n"
        "      AND Pattern = @Pattern\n"
        "      AND DestinationFileLocationID = @DestinationFileLocationID\n"
        "      AND DestinationPath = @DestinationPath"
    )


def _render_up(payload, migration_name, locations):
    declarations = _lookup_declarations(payload, *locations)
    columns = (
        "DataSourceID",
        "IsActiveFlag",
        "ProcessOrder",
        "DeleteSourceFiles",
        "FrequencyID",
        "Schedule",
        "SourceFileLocationID",
        "SourcePath",
        "Pattern",
        "DestinationFileLocationID",
        "DestinationPath",
        "ArchiveFileLocationID",
        "ArchiveFlag",
        "ArchivePath",
        "ArchiveFilename",
        "FileCount",
        "StakeholderName",
        "StakeholderEmail",
        "NotificationEmail",
        "Notes",
        "NextMoveDatetime",
        "LastMoveDateTime",
        "LastRunDateTime",
        "CreatedDateTime",
        "CreatedBy",
        "UpdatedDateTime",
        "UpdatedBy",
    )
    expressions = (
        "@DataSourceID",
        "@IsActiveFlag",
        "@ProcessOrder",
        "@DeleteSourceFiles",
        "@FrequencyID",
        "@Schedule",
        "@SourceFileLocationID",
        "@SourcePath",
        "@Pattern",
        "@DestinationFileLocationID",
        "@DestinationPath",
        "NULL",
        "@ArchiveFlag",
        "NULL",
        "NULL",
        "@FileCount",
        "NULL",
        "NULL",
        "NULL",
        _literal(payload.get("notes")),
        "NULL",
        "GETDATE()",
        "NULL",
        "GETDATE()",
        "@MigrationAuthor",
        "GETDATE()",
        "@MigrationAuthor",
    )
    values = "\n".join(
        "        {}{} -- {}".format(
            expression,
            "," if index < len(expressions) - 1 else "",
            columns[index],
        )
        for index, expression in enumerate(expressions)
    )
    return (
        "-- Script:  {}\n\n".format(migration_name[1:])
        + declarations
        + "IF @DataSourceID IS NULL\n"
        + "    THROW 50000, 'DataSource not found.', 1;\n\n"
        + "IF @SourceFileLocationID IS NULL\n"
        + "    THROW 50001, 'Source FileLocation not found.', 1;\n\n"
        + "IF @DestinationFileLocationID IS NULL\n"
        + "    THROW 50002, 'Destination FileLocation not found.', 1;\n\n"
        + "IF EXISTS\n"
        + "(\n"
        + "    SELECT 1\n"
        + "    FROM [config].[FileTransferRules]\n"
        + "    WHERE {}\n".format(_key_predicates())
        + ")\n"
        + "    THROW 50003, "
        + "'Equivalent FileTransferRule already exists; refusing to insert a duplicate.', 1;\n\n"
        + "INSERT INTO [config].[FileTransferRules]\n"
        + "    (\n"
        + "".join(
            "        [{}]{}\n".format(
                column,
                "," if index < len(columns) - 1 else "",
            )
            for index, column in enumerate(columns)
        )
        + "    )\n"
        + "    VALUES\n"
        + "    (\n"
        + values
        + "\n"
        + "    );\n"
    )


def _render_down(payload, migration_name, locations):
    declarations = _lookup_declarations(payload, *locations)
    return (
        "-- Script:  {}\n--DOWN SCRIPT\n\n".format(migration_name[1:])
        + declarations
        + "DELETE FROM [config].[FileTransferRules]\n"
        + "WHERE {};\n".format(_key_predicates())
    )


def _validation_sql(payload, locations):
    source_name, source_type, destination_name, destination_type = locations
    return (
        "SELECT *\n"
        "FROM [ExampleConfigDatabase].[dbo].[FileTransferRules]\n"
        "WHERE [DataSourceID] =\n"
        "(\n"
        "    SELECT [DataSourceID]\n"
        "FROM [ExampleConfigDatabase].[dbo].[DataSources]\n"
        "    WHERE [Name] = {}\n"
        ")\n"
        "AND [SourceFileLocationID] =\n"
        "(\n"
        "    SELECT [FileLocationID]\n"
        "FROM [ExampleConfigDatabase].[dbo].[FileLocations]\n"
        "    WHERE [LocationType] = {}\n"
        "      AND [LocationName] = {}\n"
        ")\n"
        "AND [DestinationFileLocationID] =\n"
        "(\n"
        "    SELECT [FileLocationID]\n"
        "    FROM [ExampleConfigDatabase].[dbo].[FileLocations]\n"
        "    WHERE [LocationType] = {}\n"
        "      AND [LocationName] = {}\n"
        ")\n"
        "AND [SourcePath] = {}\n"
        "AND [Pattern] = {}\n"
        "AND [DestinationPath] = {}\n"
        "AND [FrequencyID] = {}\n"
        "AND [Schedule] = {}\n"
        "AND [IsActiveFlag] = {}\n"
        "AND [ProcessOrder] = 10\n"
        "AND [DeleteSourceFiles] = {}\n"
        "AND [ArchiveFlag] = 0\n"
        "AND [FileCount] = 0;"
    ).format(
        _literal(payload["datasourceName"]),
        _literal(source_type),
        _literal(source_name),
        _literal(destination_type),
        _literal(destination_name),
        _literal(payload["source"]["path"]),
        _literal(payload["pattern"]),
        _literal(payload["destination"]["path"]),
        payload["frequencyId"],
        _literal(payload["schedule"]),
        _literal(payload["activeFlag"]),
        _literal(payload["deleteSourceFiles"]),
    )


def materialize_add_bundle(bundle, payload, sprint_folder):
    if not isinstance(bundle, dict):
        raise FileTransferAddError("The add workflow response is invalid.")
    migration_name = bundle.get("migration_name")
    if not isinstance(migration_name, str) or not migration_name:
        raise FileTransferAddError("The add workflow has no migration name.")
    locations = _validated_payload(payload)
    try:
        migration_class = build_filetransfer_migration_class(
            migration_name,
            sprint_folder,
        )
    except ValueError as error:
        raise FileTransferAddError(str(error)) from error

    prefix = "src.DatabaseMigrator\\"
    up_path = (
        prefix + "Scripts\\{}\\Up\\{}.sql".format(sprint_folder, migration_name)
    )
    down_path = (
        prefix + "Scripts\\{}\\Down\\{}.sql".format(sprint_folder, migration_name)
    )
    migration_path = (
        prefix
        + "Migrations\\{}\\{}.cs".format(sprint_folder, migration_name)
    )
    result = dict(bundle)
    result["blockers"] = []
    result["files"] = [
        {
            "path": migration_path,
            "content": migration_class,
        },
        {
            "path": up_path,
            "content": _render_up(payload, migration_name, locations),
        },
        {
            "path": down_path,
            "content": _render_down(payload, migration_name, locations),
        },
    ]
    result["validation_sql"] = _validation_sql(payload, locations)
    result.setdefault("pr_title", "{} Add FileTransfer rule".format(payload["jiraKey"]))
    result.setdefault(
        "pr_description",
        (
            "Adds the {} FileTransfer rule after a business-key check and includes "
            "a rollback."
        ).format(payload["ruleName"]),
    )
    return result
