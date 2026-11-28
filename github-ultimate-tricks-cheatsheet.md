# GitHub Ultimate Tricks and Tips Cheatsheet
40 practical tricks for developers

## I. URL & Web Tricks
- **GitHub.dev**: Open any repository directly in a VS Code-style browser editor. `github.dev/USER/REPO`
- **Gitingest**: Convert a repository into AI-friendly text context for ChatGPT, Claude, and other AI tools. `gitingest.com/USER/REPO`
- **GitHub MCP Server**: Connect compatible AI agents to GitHub repositories, issues, pull requests, and more. `github.com/github/github-mcp-server`
- **Raw File**: View the original file content without GitHub's webpage formatting. File → Raw
- **Permalink**: Create a permanent link to a specific version of a file. Press `Y`
- **Compare**: Compare branches, tags, or commits and review what changed. `github.com/USER/REPO/compare`

## II. Essential Keyboard Shortcuts
- `.` — Browser Editor: Open the current repository in github.dev.
- `T` — File Finder: Quickly locate files inside a repository.
- `L` — Jump to Line: Navigate directly to a specific line.
- `B` — Git Blame: See which commit and contributor changed each line.
- `W` — Branch/Tag Switcher: Quick switch between branches and tags.
- `/` — Search: Focus GitHub's search interface.
- `?` — Shortcut Reference: View shortcuts available in the current GitHub view.

## III. Powerful Search Tricks
- `repo:` — Repository Search. Limit a search to a specific repository. Example: `repo:facebook/react useState`
- `language:` — Language Filter. Search code written in a specific programming language. Example: `language:javascript fetch`
- `filename:` — File Search. Find files with a specific filename. Example: `filename:package.json`
- `path:` — Path Filter. Search within a specific directory or path. Example: `path:src/components`
- **Exact Phrase Search**: Find an exact phrase instead of separate matching words. Example: `"authentication failed"`
- **GitHub Code Search**: Search code, repositories, issues, and other GitHub content. `github.com/search`

## IV. AI & Developer Tools
- **Gitingest + AI**: Turn an entire repository into structured context for an AI coding assistant. `gitingest.com`
- **GitHub MCP Server**: Give compatible AI agents access to GitHub resources through MCP. `github.com/github/github-mcp-server`
- **GitHub Copilot**: Get AI-powered code suggestions, explanations, and development assistance. `github.com/features/copilot`
- **GitHub Models**: Explore and experiment with AI models in the GitHub ecosystem. `github.com/marketplace/models`
- **Repository Context → AI**: Provide project structure and code context for more relevant AI coding help. Use Gitingest or MCP.

## V. Repository Tricks
- **Fork**: Create your own copy of another repository for development or contribution. Repository → Fork
- **Star**: Save a repository to your starred list for easy access later. Repository → Star
- **Watch**: Control notifications for activity in a repository. Repository → Watch
- **Topics**: Categorize a repository and improve its discoverability. Repository → About → Topics
- **Releases & Tags**: Organize and publish specific versions of your project. `github.com/USER/REPO/releases`
- **README.md**: Document the project's purpose, setup, usage, features, and contribution guidelines. `README.md`

## VI. Git & Pull Request Tricks
- **Feature Branch**: Develop a feature independently without directly modifying the main branch. `git switch -c feature/name`
- **Draft Pull Request**: Start a PR before development is finished and request early feedback. Pull Request → Create draft PR
- **Files Changed**: Review the complete code difference introduced by a PR. Pull Request → Files changed
- **Suggested Changes**: Allow reviewers to propose specific code modifications directly in a PR. Pull Request → Review
- **Status Checks**: Verify automated tests and CI checks before merging. Pull Request → Checks
- **Squash Merge**: Combine multiple PR commits into a single clean commit. Pull Request → Squash and merge
- **Prune Gone Branches**: Remove local branches whose remote was deleted. `git fetch -p && git branch -vv | awk '/: gone]/{print $1}' | xargs -I {} git branch -d {}`

## VII. Automation & Deployment
- **GitHub Actions**: Automate testing, builds, deployments, and other development workflows. `github.com/USER/REPO/actions`
- **GitHub Secrets**: Securely store API keys, tokens, and sensitive workflow values. Settings → Secrets and variables → Actions
- **GitHub Pages**: Deploy and host supported static websites from a repository. `USER.github.io/REPO/`
- **`.gitignore`**: Prevent files such as .env, node_modules, and other unwanted files from being committed. `github.com/github/gitignore`
