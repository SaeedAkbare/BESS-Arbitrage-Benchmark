"""Explicit publication helper. Credentials stay in memory and are never logged."""
import json
import subprocess
import urllib.error
import urllib.request


def main():
    credential = subprocess.run(["git", "credential", "fill"],
                                input="protocol=https\nhost=github.com\n\n", text=True,
                                capture_output=True, check=True)
    fields = dict(line.split("=", 1) for line in credential.stdout.splitlines() if "=" in line)
    token = fields.get("password")
    if not token:
        raise SystemExit("No Git credential available")

    def api(path, payload=None):
        request = urllib.request.Request("https://api.github.com"+path,
                  data=None if payload is None else json.dumps(payload).encode(),
                  headers={"Authorization": "Bearer "+token, "Accept": "application/vnd.github+json",
                           "User-Agent": "BESS-Arbitrage-Benchmark-Publish"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise SystemExit(f"GitHub returned HTTP {error.code}; credentials suppressed") from None

    identity = api("/user")
    if identity["login"] != "SaeedAkbare":
        raise SystemExit("Authenticated account differs from the verified connected account")
    repository = api("/user/repos", {"name": "BESS-Arbitrage-Benchmark", "private": False,
                     "description": "Physically validated DP/MILP battery arbitrage with real historical prices and chronological backtesting",
                     "auto_init": False})
    print(repository["html_url"])
    subprocess.run(["git", "remote", "add", "origin", repository["clone_url"]], check=True)
    subprocess.run(["git", "push", "-u", "origin", "main"], check=True)


if __name__ == "__main__":
    main()
