"""Helpers for reading and displaying Jira issue fields."""


def _adf_to_text(node):
    if isinstance(node, list):
        return "".join(_adf_to_text(child) for child in node)
    if isinstance(node, str):
        return node
    if not isinstance(node, dict):
        return ""
    if node.get("type") == "text":
        return node.get("text", "")
    if node.get("type") == "hardBreak":
        return "\n"

    text = _adf_to_text(node.get("content", []))
    if node.get("type") in ("paragraph", "heading", "listItem", "codeBlock"):
        return text.rstrip("\n") + "\n"
    return text


def _acceptance_criteria_value(issue):
    fields = issue.get("fields") or {}
    if not isinstance(fields, dict):
        return None

    field_names = issue.get("names")
    if isinstance(field_names, dict):
        acceptance_criteria_id = next(
            (
                field_id
                for field_id, name in field_names.items()
                if isinstance(name, str)
                and name.strip().casefold() == "acceptance criteria"
            ),
            None,
        )
        if acceptance_criteria_id:
            return fields.get(acceptance_criteria_id)
    return fields.get("acceptanceCriteria")


def acceptance_criteria_text(issue):
    return _adf_to_text(_acceptance_criteria_value(issue)).strip()


def format_issue_details(issue):
    """Format the common Jira issue fields as readable terminal output."""
    fields = issue.get("fields") or {}
    if not isinstance(fields, dict):
        fields = {}

    def field_name(field):
        value = fields.get(field)
        return value.get("name", "Not set") if isinstance(value, dict) else "Not set"

    def person_name(field):
        value = fields.get(field)
        return (
            value.get("displayName", "Not set")
            if isinstance(value, dict)
            else "Not set"
        )

    labels = fields.get("labels")
    if not isinstance(labels, list):
        labels = []

    lines = [
        "Key: {}".format(issue.get("key", "Unknown")),
        "Summary: {}".format(fields.get("summary") or "Not set"),
        "Status: {}".format(field_name("status")),
        "Type: {}".format(field_name("issuetype")),
        "Priority: {}".format(field_name("priority")),
        "Assignee: {}".format(person_name("assignee")),
        "Reporter: {}".format(person_name("reporter")),
        "Created: {}".format(fields.get("created") or "Not set"),
        "Updated: {}".format(fields.get("updated") or "Not set"),
        "Labels: {}".format(", ".join(labels) if labels else "None"),
        "Acceptance criteria:",
        acceptance_criteria_text(issue) or "Not provided",
        "Description:",
        _adf_to_text(fields.get("description")).strip() or "No description",
    ]
    return "\n".join(lines)
