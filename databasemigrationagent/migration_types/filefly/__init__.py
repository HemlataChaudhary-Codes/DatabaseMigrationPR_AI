from databasemigrationagent.migration_types.filefly.add_rule import parse_add_rule
from databasemigrationagent.migration_types.filefly.delete_rule import parse_delete_rule
from databasemigrationagent.migration_types.filefly.update_rule import parse_update_rule

PARSERS = {
    "addfiletransferrule": parse_add_rule,
    "updatefiletransferrule": parse_update_rule,
    "deletefiletransferrule": parse_delete_rule,
}

__all__ = ["PARSERS"]
