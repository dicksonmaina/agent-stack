# jaredrhod Stack Adoption Plan

Adopted into the existing JARVIS / OpenClaw / Obsidian stack on Windows.

## What was installed

- **Obsidian vault integration**: `C:\Users\user\Documents\ObsidianVault\Marketing`
- **Marketing playbooks**: copied from `ai-marketing-skills/jaredrhod-marketing/`
- **Vault index**: `Marketing/Marketing.md` added as the priming entrypoint
- **MOC update**: `00-MOC-Index.md` now links to `Marketing/Marketing`
- **Component configs**: adopted configs for backtalk, ai-visualizer, barehands

## Component mapping

| jaredrhod repo | JARVIS stack role | Local path / config |
|---|---|---|
| `ai-memory-vault` | Obsidian-backed long-term memory | `C:\Users\user\Documents\ObsidianVault` |
| `backtalk` | Local voice I/O for Claude Code | `C:\Users\user\agent-stack\backtalk` |
| `ai-visualizer` | Browser face for voice sessions | `C:\Users\user\agent-stack\ai-visualizer` |
| `barehands` | Hand-tracked board / notes UI | `C:\Users\user\agent-stack\barehands` |
| `fullstack-agent` | Installer / updater toolbox | `C:\Users\user\agent-stack\fullstack-agent` |
| `ai-marketing-skills` | Marketing priming notes | `C:\Users\user\Documents\ObsidianVault\Marketing` |

## Adopted configs

- `C:\Users\user\agent-stack\adopted-backtalk.json`
- `C:\Users\user\agent-stack\adopted-ai-visualizer.json`
- `C:\Users\user\agent-stack\adopted-barehands.json`

## Next steps

1. Run `backtalk` Windows setup wizard
2. Verify `ai-visualizer` demo mode
3. Optionally install `barehands` webcam stack
4. Push this adoption state to GitHub after auth is restored
