# Local discovery
Windows, Python 3.13, uv, Node, Git and authenticated gh available. Docker 28 responds with postgres:16-alpine cached. PostgreSQL 17 accepts connections on 5432, credentials untested. Desktop 2.161.851 and Excel installed. Python dependencies installed in project venv. Three concurrent worker slots with sequential role handoffs.
GitHub, Firecrawl, Figma, browser and Windows computer use available. No exposed Context7 or Power BI Authoring MCP. Power BI skill covers online service only. Use official documentation and PBIR/TMDL files with local Desktop. Spreadsheet skill for Excel. Mermaid works offline. Remote writes, paid services and agreements require authorization.
[OpenF1](https://openf1.org/) permits personal historical access at 3/s and 30/min. [Schema](https://openf1.org/docs/) distinguishes lane and stationary durations. No independent redistribution license assumed.

## Observed use

- PostgreSQL 16 Alpine ran under Compose on loopback 15482. The pre-existing host database and other Docker services were left alone.
- Power BI Desktop 2.161.851 refreshed the embedded import. Native Windows computer use verified all pages. An initial ADOMD script was blocked by antivirus. Excel 16.0 build 20625 and its MSOLAP provider supplied read-only DAX checks. No security changes were made.
- The bundled Codex Node runtime supplied the workbook authoring library. Python 3.13.1 in a fresh environment ran 47 tests. Ruff and SQLFluff passed. No notebook runtime is required. EDA runs as a versioned script.
- Local Git commits only. No remote was configured for this repository. Issues are recorded in the local defect log. No paid API keys, cloud credentials, account changes, software agreements or external publication were used.
