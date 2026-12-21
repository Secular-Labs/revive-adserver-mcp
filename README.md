# Revive Adserver MCP

Help with [Revive Adserver](https://www.revive-adserver.com/) inside your AI assistant. Two parts, both free and read-only.

Run by [ReviveAdserverMod](https://reviveadservermod.com), independent of the Revive Adserver project.

## 1. Hosted help connector (no install, no account)

Address: `https://reviveadservermod.com/mcp/`

Security advisory checks by version, GitHub issue search, troubleshooting, ad metrics, campaign pacing, VAST and ads.txt checks, plugin development notes.

```json
{ "mcpServers": { "revive-help": { "type": "streamableHttp", "url": "https://reviveadservermod.com/mcp/" } } }
```

Gemini CLI: `gemini extensions install https://github.com/Secular-Labs/revive-adserver-mcp`

Try: "Is Revive Adserver 6.0.8 affected by any security advisory?" or "My banner is not showing in its zone."

## 2. Monitor your own ad server (beta)

`revive_monitor.py` runs on your computer (Python 3.8+, no packages), reads statistics through your Revive XML-RPC API and sends nothing to us. It has been tested against a stand-in API, not yet a live Revive.

```json
{
  "mcpServers": {
    "revive-monitor": {
      "command": "python3",
      "args": ["/full/path/to/revive_monitor.py"],
      "env": {
        "REVIVE_URL": "https://ads.example.com/revive",
        "REVIVE_USER": "monitoring-user",
        "REVIVE_PASSWORD": "your password",
        "REVIVE_AGENCY_ID": "1"
      }
    }
  }
}
```

Use a dedicated Revive user with the least access that can read your statistics. The password stays in your config file. What the tools return is read by your AI assistant, so it goes to your AI provider.

Tools: health check, campaigns ending soon, and statistics by campaign, zone, website, advertiser and banner.

## Privacy

The hosted connector runs no AI model and does not save what you send. Issue searches go to GitHub's public search. The web server keeps standard access logs. Do not send passwords or personal data.

More: <https://reviveadservermod.com/revive-adserver-mcp-connector>

MIT licence.
