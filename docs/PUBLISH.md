# Publishing this checkout

Target: https://github.com/TheResearchProfessor/research-integrity-checker

The owner has created the public repository. The local source can be uploaded with
Git or a GitHub connection that has contents-write permission. If using Git, configure
your commit identity and authenticate through Git Credential Manager or GitHub CLI.
Never put a token in source files, command history or chat.

Before publishing, run the checks in README.md and inspect `git diff --cached`.
Push the prepared `main` branch to the target, then inspect its Actions tab. Six
configured jobs cover Windows/Ubuntu and Python 3.11–3.13; local success does not
establish that those remote jobs passed. Keep only synthetic data in the repository.
