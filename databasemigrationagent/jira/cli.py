import argparse
import json

from databasemigrationagent.jira.client import JiraClient, JiraConnectionError
from databasemigrationagent.jira.issues import format_issue_details
from databasemigrationagent.migration_types.errors import AcceptanceCriteriaError
from databasemigrationagent.migration_types.registry import format_migration_payload


def main():
    parser = argparse.ArgumentParser(
        description="Fetch and display details for a Jira issue."
    )
    parser.add_argument("issue_key", help="Jira issue key, for example EX-7353")
    parser.add_argument(
        "--migration-json",
        action="store_true",
        help="print FileTransfer migration fields parsed from acceptance criteria as JSON",
    )
    args = parser.parse_args()

    try:
        issue = JiraClient.from_config().get_issue(args.issue_key)
    except JiraConnectionError as error:
        print("Could not retrieve Jira issue: {}".format(error))
        return 1

    if args.migration_json:
        try:
            payload = format_migration_payload(issue)
        except AcceptanceCriteriaError as error:
            print("Could not format migration JSON: {}".format(error))
            return 1
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(format_issue_details(issue))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
