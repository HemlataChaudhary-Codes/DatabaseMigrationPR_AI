import os
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests
from requests.auth import HTTPBasicAuth

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)

organization_url = os.getenv("ADO_ORG_URL", "").rstrip("/")
pat = os.getenv("ADO_PAT")
project_name = os.getenv("ADO_PROJECT_NAME")
repository_name = os.getenv("ADO_REPO_NAME")

missing = [
    name
    for name, value in (
        ("ADO_ORG_URL", organization_url),
        ("ADO_PAT", pat),
        ("ADO_PROJECT_NAME", project_name),
        ("ADO_REPO_NAME", repository_name),
    )
    if not value or not value.strip()
]
if missing:
    raise SystemExit(
        "Missing Azure DevOps configuration: {}".format(", ".join(missing))
    )

parsed_url = urlsplit(organization_url)
if (
    parsed_url.scheme != "https"
    or not parsed_url.hostname
    or parsed_url.username
    or parsed_url.password
    or parsed_url.query
    or parsed_url.fragment
):
    raise SystemExit("ADO_ORG_URL must be an HTTPS organization URL.")

url = "{}/{}/_apis/git/repositories/{}?api-version=7.1".format(
    organization_url,
    quote(project_name, safe=""),
    quote(repository_name, safe=""),
)

try:
    response = requests.get(url, auth=HTTPBasicAuth("", pat), timeout=20)
    response.raise_for_status()
    repository = response.json()
except requests.RequestException as error:
    raise SystemExit("Azure DevOps request failed: {}".format(error)) from error
except ValueError as error:
    raise SystemExit("Azure DevOps returned invalid JSON.") from error

if not isinstance(repository, dict):
    raise SystemExit("Azure DevOps returned an unexpected repository response.")

print(
    "Connected to Azure DevOps repository {} ({}).".format(
        repository.get("name", repository_name),
        repository.get("id", "ID unavailable"),
    )
)