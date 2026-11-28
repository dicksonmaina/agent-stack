# Integration Map

How the jaredrhod stack plugs into the existing JARVIS setup.

## Memory

- Source of truth: `C:\Users\user\Documents\ObsidianVault`
- AI priming entrypoint: `Marketing/Marketing.md`
- Existing MOC: `00-MOC-Index.md`

## Voice

- Repo: `C:\Users\user\agent-stack\backtalk`
- Adopted config: `C:\Users\user\agent-stack\adopted-backtalk.json`
- Windows path: wizard via `backtalk.md`

## Face

- Repo: `C:\Users\user\agent-stack\ai-visualizer`
- Adopted config: `C:\Users\user\agent-stack\adopted-ai-visualizer.json`
- Bus dir points to backtalk folder for live state

## Hands

- Repo: `C:\Users\user\agent-stack\barehands`
- Adopted config: `C:\Users\user\agent-stack\adopted-barehands.json`
- Notes orb points to Obsidian vault

## Installer / updater

- Repo: `C:\Users\user\agent-stack\fullstack-agent`
- Use `update.bat` for future refreshes

## Marketing skills

- Vault folder: `C:\Users\user\Documents\ObsidianVault\Marketing`
- Priming rule: read `jareds-takes.md` first, then task-specific playbook
