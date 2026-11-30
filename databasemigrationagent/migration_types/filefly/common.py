FREQUENCY_IDS = {
    "daily": 2,
    "weekly": 3,
    "monthly": 4,
    "hourly": 5,
}


def normalize_jira_path(value):
    path = value.strip()
    return path if path.startswith("/") else "/{}".format(path)
