import os


def _sql_identifier(value):
    return "[{}]".format(str(value).replace("]", "]]"))


def qualified_config_table(table):
    database = os.getenv("SQLMI_DATABASE", "ExampleConfigDatabase").strip()
    schema = os.getenv("SQLMI_CONFIG_SCHEMA", "dbo").strip()
    return "{}.{}.{}".format(
        _sql_identifier(database),
        _sql_identifier(schema),
        _sql_identifier(table),
    )


def qualified_datasources_table():
    database = os.getenv("SQLMI_CONFIG_DATABASE", "ExampleConfigDatabase").strip()
    schema = os.getenv("SQLMI_CONFIG_SCHEMA", "dbo").strip()
    return "{}.{}.{}".format(
        _sql_identifier(database),
        _sql_identifier(schema),
        _sql_identifier("DataSources"),
    )


def parse_criteria_fields(criteria):
    fields = {}
    for line in criteria.splitlines():
        label, separator, value = line.strip().lstrip("-* ").partition(":")
        if separator and label.strip() and value.strip():
            normalized_label = "".join(
                character.lower()
                for character in label
                if character.isalnum()
            )
            fields[normalized_label] = value.strip()
    return fields
