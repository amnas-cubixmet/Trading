# Local security policy

Run on a private, trusted workstation. Bind both servers to loopback, keep the firewall enabled and use a single OS account with encrypted storage. Do not proxy the UI or API onto a LAN or the internet. Any local process can imitate the browser. The local database is not encrypted by the application. Protect the warehouse, backups, notes, session history, study outputs and logs as personal data.

Use individual authorised market-data entitlements. Enter tokens only into the local connection controls. Never put them in issue reports, environment examples, browser storage, URLs, version control, screen recordings or documentation. Upstox needs an in-memory token for reconnect. Kite credentials are request-scoped. Revoke a compromised token with its issuer and restart local services. Review proxy settings before enabling authenticated requests.

Use a trusted local Ollama installation with cloud features disabled. Models marked as remote or cloud are excluded, but a local proxy could misrepresent itself. Do not point loopback ports at remote services. Treat all commentary and external links as untrusted. No AI output is interpreted as code, a tool invocation, trading permission or an operational configuration. Avoid exporting study data beyond its licence.

Risk and accounting changes require regression tests including stale data, concurrent controls, reconciliation and emergency stop. Preserve the absence of broker order routes. Any future real-money system requires separate design, explicit authorisation, independent testing and regulatory review. A successful backtest or elapsed trial period never grants authority.

On a fault press Emergency stop when reachable, stop the local services if necessary, preserve the data directory and reconcile before resuming. An interrupted session may still have open simulated positions. Report issues privately with sanitised reproduction steps and version information.
