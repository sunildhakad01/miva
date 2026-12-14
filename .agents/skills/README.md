# Project playbooks

Engineering playbooks for coding agents and humans working on MIVA. Each folder holds a
`SKILL.md` with frontmatter (`name`, `description`) so agent tools that support skills can load
it. All were written for this repository and reviewed; no third-party skills are included.
Review any third-party skill line by line before adding it here, and record it in
`THIRD_PARTY_NOTICES.md`.

| Playbook | Use when |
|---|---|
| [git-workflow](git-workflow/SKILL.md) | Starting any change, committing, opening a PR |
| [state-files](state-files/SKILL.md) | Finishing a milestone or hitting a blocker |
| [license-gate](license-gate/SKILL.md) | Adding any model, dataset, library or image |
| [measurement-reporting](measurement-reporting/SKILL.md) | Reporting any benchmark, latency, cost or quality number |
| [data-and-secrets-hygiene](data-and-secrets-hygiene/SKILL.md) | Handling credentials, audio, personal data or weights |
| [transaction-safety](transaction-safety/SKILL.md) | Writing code that books, cancels, pays or otherwise changes a backend record |
