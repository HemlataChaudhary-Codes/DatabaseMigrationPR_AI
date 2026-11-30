import os
import re
import struct
from pathlib import Path

import pyodbc
from azure.core.exceptions import ClientAuthenticationError
from azure.identity import AzureCliCredential, CredentialUnavailableError
from dotenv import load_dotenv

from databasemigrationagent.filetransfer_update import SNAPSHOT_COLUMNS
from databasemigrationagent.migration_types.common import (
    qualified_config_table,
    qualified_datasources_table,
)


class DatabaseConnectionError(RuntimeError):
    pass


_ODBC_DRIVER = "ODBC Driver 18 for SQL Server"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
def _odbc_value(value):
    if ";" in value or "\x00" in value:
        raise DatabaseConnectionError("SQL MI connection settings are invalid.")
    return "{{{}}}".format(value.replace("}", "}}"))


def _ensure_read_only_select(query):
    statement = query.strip()
    if not statement.endswith(";"):
        raise DatabaseConnectionError(
            "Only a single read-only SELECT statement is allowed for SQL MI access."
        )
    statement = statement[:-1].strip()
    if (
        ";" in statement
        or re.match(r"(?i)^SELECT\b", statement) is None
        or re.search(
            r"(?i)\b(?:INTO|INSERT|UPDATE|DELETE|MERGE|EXEC(?:UTE)?|"
            r"CREATE|ALTER|DROP|TRUNCATE|GRANT|REVOKE)\b",
            statement,
        )
    ):
        raise DatabaseConnectionError(
            "Only a single read-only SELECT statement is allowed for SQL MI access."
        )


def _connect_sql_mi():
    load_dotenv(
        Path(__file__).resolve().parents[2] / ".env",
        override=False,
    )
    if _ODBC_DRIVER not in pyodbc.drivers():
        raise DatabaseConnectionError(
            "{} is required to connect to SQL MI.".format(_ODBC_DRIVER)
        )

    server = os.getenv("SQLMI_SERVER", "").strip()
    database = os.getenv("SQLMI_DATABASE", "").strip()
    if not server or not database:
        raise DatabaseConnectionError(
            "Set SQLMI_SERVER and SQLMI_DATABASE before reading FileTransfer rules."
        )

    credential = AzureCliCredential()
    try:
        access_token = credential.get_token(
            "https://database.windows.net/.default"
        ).token
    except (CredentialUnavailableError, ClientAuthenticationError) as error:
        raise DatabaseConnectionError(
            "Azure CLI authentication to SQL MI failed; run az login first."
        ) from error
    finally:
        credential.close()

    token_bytes = access_token.encode("utf-16-le")
    token_struct = struct.pack(
        "<I{}s".format(len(token_bytes)),
        len(token_bytes),
        token_bytes,
    )
    connection_string = (
        "DRIVER={{{}}};".format(_ODBC_DRIVER)
        + "SERVER={};".format(_odbc_value(server))
        + "DATABASE={};".format(_odbc_value(database))
        + "Encrypt=yes;"
        + "TrustServerCertificate=no;"
        + "Connection Timeout=15;"
    )
    try:
        return pyodbc.connect(
            connection_string,
            attrs_before={_SQL_COPT_SS_ACCESS_TOKEN: token_struct},
            timeout=15,
        )
    except pyodbc.Error as error:
        raise DatabaseConnectionError(
            "Could not connect to SQL MI. Check network access, database "
            "permissions, and SQLMI_SERVER/SQLMI_DATABASE."
        ) from error


def fetch_filetransfer_rule_snapshot(payload):
    current_key = payload.get("currentRuleKey")
    desired_changes = payload.get("desiredChanges")
    if not isinstance(current_key, dict) or not isinstance(desired_changes, dict):
        raise DatabaseConnectionError("The FileTransfer update key is invalid.")

    columns = []
    for field in desired_changes:
        column = SNAPSHOT_COLUMNS.get(field)
        if column and column not in columns:
            columns.append(column)
        elif field not in (
            "SourceLocation",
            "DestinationLocation",
            "ArchiveLocation",
        ) and column is None:
            raise DatabaseConnectionError(
                "The update requested an unsupported FileTransfer column."
            )
    if "Schedule" in desired_changes or "FrequencyID" in desired_changes:
        for field in ("FrequencyID", "Schedule"):
            column = SNAPSHOT_COLUMNS[field]
            if column not in columns:
                columns.append(column)

    selected_columns = [
        "r.[ID] AS [rule_id]",
        "source.[LocationType] AS [current_source_location_type]",
        "destination.[LocationType] AS [current_destination_location_type]",
        "archive.[LocationName] AS [current_archive_location]",
        "archive.[LocationType] AS [current_archive_location_type]",
    ]
    selected_columns.extend(
        "r.[{}] AS [previous_{}]".format(column, column)
        for column in columns
    )
    datasource_names = current_key.get("datasourceNames")
    if datasource_names:
        placeholders = ", ".join("?" for _ in datasource_names)
        predicates = ["ds.[Name] IN ({})".format(placeholders)]
        parameters = list(datasource_names)
    else:
        predicates = ["ds.[Name] = ?"]
        parameters = [current_key["datasourceName"]]
    if "sourceLocation" in current_key:
        predicates.extend(
            [
                "source.[LocationName] = ?",
                "(? IS NULL OR source.[LocationType] = ?)",
            ]
        )
        parameters.extend(
            [
                current_key["sourceLocation"],
                current_key.get("sourceLocationType"),
                current_key.get("sourceLocationType"),
            ]
        )
    if "sourcePath" in current_key:
        predicates.append("r.[SourcePath] = ?")
        parameters.append(current_key["sourcePath"])
    if "pattern" in current_key:
        predicates.append("r.[Pattern] = ?")
        parameters.append(current_key["pattern"])
    if "destinationLocation" in current_key:
        predicates.extend(
            [
                "destination.[LocationName] = ?",
                "(? IS NULL OR destination.[LocationType] = ?)",
            ]
        )
        parameters.extend(
            [
                current_key["destinationLocation"],
                current_key.get("destinationLocationType"),
                current_key.get("destinationLocationType"),
            ]
        )
    if "destinationPath" in current_key:
        predicates.append("r.[DestinationPath] = ?")
        parameters.append(current_key["destinationPath"])

    query = (
        "SELECT {}\n"
        "FROM [config].[FileTransferRules] AS r\n"
        "JOIN [ExampleConfigDatabase].[dbo].[DataSources] AS ds\n"
        "  ON ds.[DataSourceID] = r.[DataSourceID]\n"
        "JOIN [config].[FileLocations] AS source\n"
        "  ON source.[FileLocationID] = r.[SourceFileLocationID]\n"
        "JOIN [config].[FileLocations] AS destination\n"
        "  ON destination.[FileLocationID] = r.[DestinationFileLocationID]\n"
        "LEFT JOIN [config].[FileLocations] AS archive\n"
        "  ON archive.[FileLocationID] = r.[ArchiveFileLocationID]\n"
        "WHERE {}\n;"
    ).format(
        ",\n       ".join(selected_columns),
        "\n  AND ".join(predicates),
    )
    parameters = tuple(parameters)
    _ensure_read_only_select(query)

    connection = None
    cursor = None
    result_columns = ()
    try:
        connection = _connect_sql_mi()
        cursor = connection.cursor()
        cursor.execute(query, parameters)
        result_columns = tuple(column[0] for column in cursor.description)
        rows = cursor.fetchall()
    except pyodbc.Error as error:
        raise DatabaseConnectionError(
            "The SQL MI FileTransfer rule lookup failed."
        ) from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()

    if not rows:
        raise DatabaseConnectionError(
            "The Jira current key matched 0 FileTransfer rules."
        )

    matches = [dict(zip(result_columns, row)) for row in rows]

    def common_value(column, description):
        value = matches[0][column]
        if any(match[column] != value for match in matches[1:]):
            raise DatabaseConnectionError(
                "The Jira current key matched multiple FileTransfer rules with "
                "different {}; add key fields to disambiguate or make the "
                "previous values identical before generating an update."
                .format(description)
            )
        return value

    source_location_type = None
    if "sourceLocation" in current_key or "SourceLocation" in desired_changes:
        source_location_type = common_value(
            "current_source_location_type",
            "source location types",
        )
    destination_location_type = None
    if "destinationLocation" in current_key or "DestinationLocation" in desired_changes:
        destination_location_type = common_value(
            "current_destination_location_type",
            "destination location types",
        )
    previous_values = {
        column: common_value(
            "previous_{}".format(column),
            "previous {} values".format(column),
        )
        for column in columns
    }
    archive_location = None
    archive_location_type = None
    if "ArchiveLocation" in desired_changes:
        archive_location = common_value(
            "current_archive_location",
            "previous archive locations",
        )
        archive_location_type = common_value(
            "current_archive_location_type",
            "previous archive location types",
        )

    return {
        "ruleId": matches[0]["rule_id"],
        "matchCount": len(matches),
        "currentSourceLocationType": source_location_type,
        "currentDestinationLocationType": destination_location_type,
        "currentArchiveLocation": archive_location,
        "currentArchiveLocationType": archive_location_type,
        "previousValues": previous_values,
    }
