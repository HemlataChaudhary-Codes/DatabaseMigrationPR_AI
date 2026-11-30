"""Jira Cloud API client and local credential loading."""

import base64
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from dotenv import load_dotenv


class JiraConnectionError(RuntimeError):
    """Raised when Jira cannot be reached or returns an invalid response."""


class JiraClient:
    def __init__(self, base_url, email, api_token, timeout=10):
        parsed_url = urlsplit(base_url)
        if (
            parsed_url.scheme != "https"
            or not parsed_url.netloc
            or parsed_url.username
            or parsed_url.password
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise JiraConnectionError(
                "JIRA_BASE_URL must be an HTTPS Jira URL without credentials, "
                "query parameters, or a fragment."
            )
        if not email or not api_token:
            raise JiraConnectionError("JIRA_EMAIL and JIRA_API_TOKEN are required.")
        if timeout <= 0:
            raise JiraConnectionError("timeout must be greater than zero.")

        credentials = base64.b64encode(
            "{}:{}".format(email, api_token).encode("utf-8")
        ).decode("ascii")
        self.base_url = base_url.rstrip("/")
        self.authorization = "Basic {}".format(credentials)
        self.timeout = timeout

    @classmethod
    def from_config(cls, env_path=None):
        """Create a client from Jira environment variables and a local .env file."""
        if env_path is None:
            env_path = Path(__file__).resolve().parents[3] / ".env"
        else:
            env_path = Path(env_path)

        load_dotenv(dotenv_path=env_path, override=False)
        environment_values = {
            "base_url": os.getenv("JIRA_BASE_URL"),
            "email": os.getenv("JIRA_EMAIL"),
            "api_token": os.getenv("JIRA_API_TOKEN"),
        }
        if any(value for value in environment_values.values()):
            missing = [
                name
                for name, value in environment_values.items()
                if not isinstance(value, str) or not value.strip()
            ]
            if missing:
                raise JiraConnectionError(
                    "Jira environment configuration is missing: {}".format(
                        ", ".join(
                            "JIRA_BASE_URL"
                            if name == "base_url"
                            else "JIRA_EMAIL"
                            if name == "email"
                            else "JIRA_API_TOKEN"
                            for name in missing
                        )
                    )
                )
            return cls(
                environment_values["base_url"],
                environment_values["email"],
                environment_values["api_token"],
            )

        raise JiraConnectionError(
            "Jira environment configuration is missing: {}".format(
                ", ".join(
                    "JIRA_BASE_URL"
                    if name == "base_url"
                    else "JIRA_EMAIL"
                    if name == "email"
                    else "JIRA_API_TOKEN"
                    for name, value in environment_values.items()
                    if not isinstance(value, str) or not value.strip()
                )
            )
        )

    def connect(self):
        """Verify the credentials and return the authenticated Jira user."""
        return self._get_json("/rest/api/3/myself", "verifying the connection")

    def get_issue(self, issue_key):
        """Return the Jira issue payload for an issue key such as ``EX-7353``."""
        if not isinstance(issue_key, str) or not issue_key.strip():
            raise JiraConnectionError("A Jira issue key is required.")
        return self._get_json(
            "/rest/api/3/issue/{}?expand=names".format(
                quote(issue_key.strip(), safe="")
            ),
            "retrieving issue {}".format(issue_key.strip()),
        )

    def _get_json(self, path, operation):
        request = Request(
            "{}{}".format(self.base_url, path),
            headers={
                "Accept": "application/json",
                "Authorization": self.authorization,
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = response.read()
        except HTTPError as error:
            raise JiraConnectionError(
                "Jira returned HTTP {} while {}.".format(error.code, operation)
            ) from error
        except URLError as error:
            raise JiraConnectionError(
                "Could not reach Jira while {}: {}".format(operation, error.reason)
            ) from error
        except TimeoutError as error:
            raise JiraConnectionError(
                "The Jira request timed out while {}.".format(operation)
            ) from error

        try:
            result = json.loads(payload)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise JiraConnectionError("Jira returned an invalid JSON response.") from error
        if not isinstance(result, dict):
            raise JiraConnectionError("Jira returned an unexpected JSON response.")
        return result
