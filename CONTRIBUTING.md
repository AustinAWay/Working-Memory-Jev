# Contributions and feedback

This project is published under the custom [Working Memory Jev License](LICENSE): free for individuals and non-commercial use, and permission-first for organizations with more than one employee and for any commercial use (email austin.way@alpha.school). Contributions are welcome under the process below.

Bug reports and suggested improvements are welcome. Include the app/prompt version, expected behavior, actual behavior, and a minimal synthetic passage that reproduces the problem. Describe the learner assumptions without identifying a real student. Never include API keys, authorization headers, private exports, account information, or confidential source text. See [SECURITY.md](SECURITY.md) for sensitive reports.

## Before submitting code

Contact the repository owner before preparing an outside code or documentation contribution. The owner must approve a separate written contributor agreement covering ownership or sufficient licensing rights, including future proprietary licensing, before accepting it. The agreement must expressly address any intended assignment; a pull request alone does not transfer copyright. Until such an agreement exists, do not submit code for incorporation into the project.

Do not contribute material you lack authority to provide, or add dependencies or copied code under terms incompatible with the intended distribution. Third-party notices and licenses must remain intact.

## For authorized contributors

Use the [developer guide](docs/development.md). Keep changes focused, preserve exact source spans and explicit unavailable results, and test the affected behavior. Normal tests use mocks and fixtures and do not need the owner's Jev key. Any live evaluation needs an operator's separately authorized key and may incur provider charges.

Before submitting, run the relevant tests and frontend build, inspect every staged file for private content, and document any behavioral or API changes. Do not commit `.env` files, local environments, dependencies, build outputs, private exports, or debug logs. Label research assumptions and evaluation limits accurately; passing software tests do not establish psychological validity.
