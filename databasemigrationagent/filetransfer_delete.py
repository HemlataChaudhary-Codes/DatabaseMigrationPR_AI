from databasemigrationagent.migration_types.common import (
    qualified_config_table,
    qualified_datasources_table,
)


class FileTransferDeleteError(ValueError):
    pass


def _literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, str):
        return "N'{}'".format(value.replace("'", "''"))
    raise FileTransferDeleteError("A delete key value has an unsupported SQL type.")


def _key_predicates(payload):
    key = payload["currentRuleKey"]
    names = key.get("datasourceNames")
    if names:
        predicates = [
            "ds.[Name] IN ({})".format(
                ", ".join(_literal(name) for name in names)
            )
        ]
    elif key.get("datasourceName"):
        predicates = ["ds.[Name] = {}".format(_literal(key["datasourceName"]))]
    else:
        raise FileTransferDeleteError(
            "The delete rule key is missing DatasourceNames or DatasourceName."
        )

    if "sourceLocation" in key:
        location_type = key.get("sourceLocationType")
        predicates.append(
            "source.[LocationName] = {}".format(_literal(key["sourceLocation"]))
        )
        if location_type:
            predicates.append(
                "source.[LocationType] = {}".format(_literal(location_type))
            )
    if "sourcePath" in key:
        predicates.append("[r].[SourcePath] = {}".format(_literal(key["sourcePath"])))
    if "pattern" in key:
        predicates.append("[r].[Pattern] = {}".format(_literal(key["pattern"])))
    if "destinationLocation" in key:
        location_type = key.get("destinationLocationType")
        predicates.append(
            "destination.[LocationName] = {}".format(
                _literal(key["destinationLocation"])
            )
        )
        if location_type:
            predicates.append(
                "destination.[LocationType] = {}".format(
                    _literal(location_type)
                )
            )
    if "destinationPath" in key:
        predicates.append(
            "[r].[DestinationPath] = {}".format(
                _literal(key["destinationPath"])
            )
        )
    return predicates


def _render_up(migration_name, payload):
    predicates = _key_predicates(payload)
    where = "\n  AND ".join(predicates)
    return (
        "-- Script:  {}\n\n".format(migration_name[1:])
        + "INSERT INTO [ExampleConfigDatabase].[dbo].[FileTransferRulesHistory]\n"
        + "(\n"
        + "    [FileTransferRulesID], [DataSourceID], [IsActiveFlag],\n"
        + "    [ProcessOrder], [DeleteSourceFiles], [FrequencyID], [Schedule],\n"
        + "    [SourceType], [SourceURL], [SourcePath], [Pattern],\n"
        + "    [SourcePortNumber], [SourceAuthType], [SourceLoginUser],\n"
        + "    [SourceLoginKVSecretName], [SourceConcurrentsftpConn],\n"
        + "    [DestinationType], [DestinationURL], [DestinationPath],\n"
        + "    [DestinationPortNumber], [DestinationAuthType],\n"
        + "    [DestinationLoginUser], [DestinationLoginKVSecretName],\n"
        + "    [ArchiveFlag], [ArchiveURL], [ArchivePath], [ArchiveFilename],\n"
        + "    [ArchiveLoginUser], [ArchiveLoginKVSecretName], [FileCount],\n"
        + "    [StakeholderName], [StakeholderEmail], [NotificationEmail], [Notes],\n"
        + "    [NextMoveDatetime], [LastMoveDateTime], [LastRunDateTime],\n"
        + "    [CreatedDateTime], [CreatedBy], [UpdatedDateTime], [UpdatedBy]\n"
        + ")\n"
        + "SELECT\n"
        + "    r.[ID], r.[DataSourceID], 0,\n"
        + "    r.[ProcessOrder], r.[DeleteSourceFiles], r.[FrequencyID], r.[Schedule],\n"
        + "    source.[LocationType], source.[LocationURL], r.[SourcePath], r.[Pattern],\n"
        + "    source.[PortNumber], source.[AuthType], source.[LoginUser],\n"
        + "    source.[LoginKVSecretName], source.[ConcurrentsftpConn],\n"
        + "    destination.[LocationType], destination.[LocationURL], r.[DestinationPath],\n"
        + "    destination.[PortNumber], destination.[AuthType],\n"
        + "    destination.[LoginUser], destination.[LoginKVSecretName],\n"
        + "    r.[ArchiveFlag], archive.[LocationURL], r.[ArchivePath], r.[ArchiveFilename],\n"
        + "    archive.[LoginUser], archive.[LoginKVSecretName], r.[FileCount],\n"
        + "    r.[StakeholderName], r.[StakeholderEmail], r.[NotificationEmail], r.[Notes],\n"
        + "    r.[NextMoveDatetime], r.[LastMoveDateTime], r.[LastRunDateTime],\n"
        + "    r.[CreatedDateTime], r.[CreatedBy], r.[UpdatedDateTime], r.[UpdatedBy]\n"
        + "FROM [ExampleConfigDatabase].[dbo].[FileTransferRules] AS r\n"
        + "JOIN [ExampleConfigDatabase].[dbo].[DataSources] AS ds\n"
        + "  ON ds.[DataSourceID] = r.[DataSourceID]\n"
        + "JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS source\n"
        + "  ON source.[FileLocationID] = r.[SourceFileLocationID]\n"
        + "JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS destination\n"
        + "  ON destination.[FileLocationID] = r.[DestinationFileLocationID]\n"
        + "LEFT JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS archive\n"
        + "  ON archive.[FileLocationID] = r.[ArchiveFileLocationID]\n"
        + "WHERE {}\n".format(where)
        + "  AND NOT EXISTS\n"
        + "  (\n"
        + "      SELECT 1\n"
        + "      FROM [ExampleConfigDatabase].[dbo].[FileTransferRulesHistory] AS existing\n"
        + "      WHERE existing.[FileTransferRulesID] = r.[ID]\n"
        + "        AND existing.[IsActiveFlag] = 0\n"
        + "  )\n"
        + ";\n\n"
        + "DELETE r\n"
        + "FROM [ExampleConfigDatabase].[dbo].[FileTransferRules] AS r\n"
        + "JOIN [ExampleConfigDatabase].[dbo].[DataSources] AS ds\n"
        + "  ON ds.[DataSourceID] = r.[DataSourceID]\n"
        + "JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS source\n"
        + "  ON source.[FileLocationID] = r.[SourceFileLocationID]\n"
        + "JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS destination\n"
        + "  ON destination.[FileLocationID] = r.[DestinationFileLocationID]\n"
        + "LEFT JOIN [ExampleConfigDatabase].[dbo].[FileLocations] AS archive\n"
        + "  ON archive.[FileLocationID] = r.[ArchiveFileLocationID]\n"
        + "WHERE {};\n".format(where)
    )


def _render_down(migration_name, payload):
    key = payload["currentRuleKey"]
    names = key.get("datasourceNames")
    if names:
        datasource_predicate = "h.[DataSourceID] IN (\n        SELECT ds.[DataSourceID]\n                FROM [ExampleConfigDatabase].[dbo].[DataSources] ds\n        WHERE ds.[Name] IN ({})\n    )".format(
            ", ".join(_literal(name) for name in names)
        )
    elif key.get("datasourceName"):
        datasource_predicate = "h.[DataSourceID] = (\n        SELECT ds.[DataSourceID]\n                FROM [ExampleConfigDatabase].[dbo].[DataSources] ds\n        WHERE ds.[Name] = {}\n    )".format(
            _literal(key["datasourceName"])
        )
    else:
        raise FileTransferDeleteError(
            "The delete rollback key is missing datasource names."
        )
    where = ["h.[IsActiveFlag] = 0", datasource_predicate]
    if "sourcePath" in key:
        where.append("h.[SourcePath] = {}".format(_literal(key["sourcePath"])))
    if "pattern" in key:
        where.append("h.[Pattern] = {}".format(_literal(key["pattern"])))
    if "destinationPath" in key:
        where.append(
            "h.[DestinationPath] = {}".format(
                _literal(key["destinationPath"])
            )
        )
    where_sql = "\n  AND ".join(where)
    return (
        "-- Script:  {}\n"
        "--DOWN SCRIPT\n\n".format(migration_name[1:])
        + "INSERT INTO [ExampleConfigDatabase].[dbo].[FileTransferRules]\n"
        + "(\n"
        + "    [DataSourceID], [IsActiveFlag], [ProcessOrder], [DeleteSourceFiles],\n"
        + "    [FrequencyID], [Schedule], [SourceFileLocationID], [SourcePath], [Pattern],\n"
        + "    [DestinationFileLocationID], [DestinationPath], [ArchiveFileLocationID],\n"
        + "    [ArchiveFlag], [ArchivePath], [ArchiveFilename], [FileCount],\n"
        + "    [StakeholderName], [StakeholderEmail], [NotificationEmail], [Notes],\n"
        + "    [NextMoveDatetime], [LastMoveDateTime], [LastRunDateTime],\n"
        + "    [CreatedDateTime], [CreatedBy], [UpdatedDateTime], [UpdatedBy]\n"
        + ")\n"
        + "SELECT\n"
        + "    h.[DataSourceID], h.[IsActiveFlag], h.[ProcessOrder], h.[DeleteSourceFiles],\n"
        + "    h.[FrequencyID], h.[Schedule],\n"
        + "    (SELECT TOP (1) fl.[FileLocationID] FROM [ExampleConfigDatabase].[dbo].[FileLocations] fl\n"
        + "     WHERE fl.[LocationType] = h.[SourceType] AND fl.[LocationURL] = h.[SourceURL]),\n"
        + "    h.[SourcePath], h.[Pattern],\n"
        + "    (SELECT TOP (1) fl.[FileLocationID] FROM [ExampleConfigDatabase].[dbo].[FileLocations] fl\n"
        + "     WHERE fl.[LocationType] = h.[DestinationType] AND fl.[LocationURL] = h.[DestinationURL]),\n"
        + "    h.[DestinationPath],\n"
        + "    (SELECT TOP (1) fl.[FileLocationID] FROM [ExampleConfigDatabase].[dbo].[FileLocations] fl\n"
        + "     WHERE fl.[LocationURL] = h.[ArchiveURL]),\n"
        + "    h.[ArchiveFlag], h.[ArchivePath], h.[ArchiveFilename], h.[FileCount],\n"
        + "    h.[StakeholderName], h.[StakeholderEmail], h.[NotificationEmail], h.[Notes],\n"
        + "    h.[NextMoveDatetime], h.[LastMoveDateTime], h.[LastRunDateTime],\n"
        + "    h.[CreatedDateTime], h.[CreatedBy], h.[UpdatedDateTime], h.[UpdatedBy]\n"
        + "FROM [ExampleConfigDatabase].[dbo].[FileTransferRulesHistory] AS h\n"
        + "WHERE {}\n".format(where_sql)
        + "  AND NOT EXISTS\n"
        + "  (\n"
        + "      SELECT 1\n"
        + "      FROM [ExampleConfigDatabase].[dbo].[FileTransferRules] AS existing\n"
        + "      WHERE existing.[DataSourceID] = h.[DataSourceID]\n"
        + "        AND existing.[SourcePath] = h.[SourcePath]\n"
        + "        AND existing.[Pattern] = h.[Pattern]\n"
        + "        AND existing.[DestinationPath] = h.[DestinationPath]\n"
        + "  )\n"
        + ";\n\n"
        + "DELETE h\n"
        + "FROM [ExampleConfigDatabase].[dbo].[FileTransferRulesHistory] AS h\n"
        + "WHERE {};\n".format(where_sql)
    )


def materialize_delete_bundle(bundle, payload, snapshot, sprint_folder):
    if not isinstance(bundle, dict):
        raise FileTransferDeleteError("The delete workflow response is invalid.")
    migration_name = bundle.get("migration_name")
    if not isinstance(migration_name, str) or not migration_name:
        raise FileTransferDeleteError("The delete workflow has no migration name.")

    prefix = "src.DatabaseMigrator\\Scripts\\{}\\".format(
        sprint_folder
    )
    up_path = prefix + "Up\\{}.sql".format(migration_name)
    down_path = prefix + "Down\\{}.sql".format(migration_name)
    files = bundle.get("files")
    if not isinstance(files, list):
        raise FileTransferDeleteError("The delete workflow has no files list.")

    result_files = [
        item
        for item in files
        if not (
            isinstance(item, dict)
            and item.get("path", "").replace("/", "\\") in (up_path, down_path)
        )
    ]
    result_files.extend(
        (
            {"path": up_path, "content": _render_up(migration_name, payload)},
            {"path": down_path, "content": _render_down(migration_name, payload)},
        )
    )
    result = dict(bundle)
    result["files"] = result_files
    result["validation_sql"] = (
        "SELECT h.[FileTransferRulesID], h.[IsActiveFlag]\n"
        "FROM [ExampleConfigDatabase].[dbo].[FileTransferRulesHistory] AS h\n"
        "WHERE h.[IsActiveFlag] = 0;"
    )
    return result
