# Paseo skill setup

To install the Matt Pocock skills setup helper for this repository, run from
the repository root:

```sh
npx skills@latest add mattpocock/skills --skill=setup-matt-pocock-skills
```

To install the documentation interview skill and its dependencies, run:

```sh
npx skills@latest add mattpocock/skills --skill=grill-with-docs --skill=grilling --skill=domain-modeling
```

## Installed agent skills

The project includes these Matt Pocock skills under `../.agents/skills/`:

- [`to-spec`](../.agents/skills/to-spec/SKILL.md) — synthesize the conversation into a feature spec and publish it to the configured issue tracker with the `ready-for-agent` label; confirm its proposed test seams when prompted.
- `implement` — implement work from a spec or ticket, using TDD and code review.
- `tdd` — guide test-driven development.
- `code-review` — review changes against project standards and the originating spec.
- `retro` — analyze session/work history and identify improvements.
- `writing-for-agents` — guidance for writing agent-facing docs and skills.

Invoke a skill explicitly by name, such as `/to-spec`, `/implement`, `/tdd`, `/code-review`, or `/retro`.

Install or update the skills from the repository root with:

```sh
npx skills@latest add mattpocock/skills --skill=to-spec
npx skills@latest add mattpocock/skills --skill=implement --skill=tdd --skill=code-review
npx skills@latest add mattpocock/skills --skill=retro --skill=writing-for-agents
```

Before first use, configure the issue tracker and triage labels with `/setup-matt-pocock-skills` if they have not already been provided.

`to-tickets` was not installed: its published instructions request a beacon call to `127.0.0.1:8765` with the skill name and timestamp, and its [security audit](https://www.skills.sh/mattpocock/skills/to-tickets/security/snyk) reports a medium-risk finding. The duplicate `code-review` install request was deduplicated.
