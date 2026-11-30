import re


def build_filetransfer_migration_class(migration_name, sprint_folder):
    match = re.fullmatch(
        r"V(\d{17})_[A-Z][A-Z0-9]*_\d+_\w+",
        migration_name,
    )
    if match is None:
        raise ValueError("The FileTransfer migration name is invalid.")

    timestamp = match.group(1)
    return (
        "using FluentMigrator;\n"
        "using Example.DatabaseMigrator.Abstractions.Migrations;\n\n"
        "namespace Example.DatabaseMigrator.Migrations.{}\n"
        "{{\n"
        "    [Migration({})]\n"
        "    public class {} : Migration, IConfigDatabaseMigration\n"
        "    {{\n"
        "        public override void Up()\n"
        "        {{\n"
        "            Execute.Script(\"./Scripts/{}/Up/{}.sql\");\n"
        "        }}\n\n"
        "        public override void Down()\n"
        "        {{\n"
        "            Execute.Script(\"./Scripts/{}/Down/{}.sql\");\n"
        "        }}\n"
        "    }}\n"
        "}}\n"
    ).format(
        sprint_folder,
        timestamp,
        migration_name,
        sprint_folder,
        migration_name,
        sprint_folder,
        migration_name,
    )
