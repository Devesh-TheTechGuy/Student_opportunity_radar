# Start here — Student Opportunity Radar Cline pack

This is an instruction and planning pack, not the application source code.

## 1. Put it in its own folder

Extract this pack into a dedicated folder, for example:

`D:\Projects\student-opportunity-radar`

Open that exact folder in VS Code using **File → Open Folder**. Do not open the parent `Projects` folder.

## 2. Confirm the project root

In the VS Code integrated terminal, run:

PowerShell:

```powershell
Get-Location
Get-ChildItem -Force
Test-Path .\AGENTS.md
Test-Path .\.cline\skills\student-opportunity-radar\SKILL.md
```

The two `Test-Path` commands should return `True`.

## 3. Confirm Cline sees the project instructions

Open Cline's Skills panel and look for `student-opportunity-radar`. The skill should be in the project path:

`.cline/skills/student-opportunity-radar/SKILL.md`

Cline supports project skills in `.cline/skills/`; the skill folder name must match the `name` in the YAML frontmatter.

## 4. Configure MCP servers

Open Cline → MCP Servers → Configure MCP Servers. Merge the contents of `cline_mcp_settings.example.json` into the existing `mcpServers` object in Cline's MCP settings. Do not overwrite unrelated servers.

- Context7: keep enabled.
- Playwright: keep enabled; requires Node.js 20+.
- Firecrawl: optional for research/discovery; keyless hosted mode is rate-limited and exposes a reduced toolset. Add a key only through secure MCP settings if needed.
- GitHub: optional and disabled by default; read-only repository/issue access for inspecting starter code or source trackers. Authorise it through Cline if supported.
- Filesystem: optional and disabled by default. If enabled, replace the example Windows path with the exact absolute project path. The allowed directory is the final argument.

MCP configuration is in Cline's user-level settings, not stored in this repository. The skill and `AGENTS.md` are project-scoped.

## 5. First Cline request

Use this exact first request:

> Read `AGENTS.md`, `.cline/skills/student-opportunity-radar/SKILL.md`, `docs/IMPLEMENTATION_PLAN.md`, and `docs/DATA_MODEL.md`. Confirm the current working directory and repository root. Do not write code yet. Perform Milestone 0 only: inspect the repository, verify the proposed architecture, identify missing decisions, and report the acceptance criteria. Do not start Milestone 1 until I explicitly approve.

## 6. Scope warning

Opening the correct VS Code folder and using project-specific instructions helps keep the agent focused, but it is not an operating-system security sandbox. Review terminal commands and file changes. For stronger isolation, use a dedicated Windows user, Windows Sandbox, WSL/container or a restricted filesystem MCP server, and do not give the agent access to unrelated directories.
