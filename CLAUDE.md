# MutuiOnline BPER

@AGENTS.md

The [repository instructions](AGENTS.md) apply to all changes, including architecture, testing, commit authorship and local build restrictions. Start with the [documentation index](docs/INDEX.md).

## Only drive D

Work only on drive D. Never build on drive C or put files there, including temporary files, caches and tool
state: point such a tool at D, or do not use it. The rule is in [AGENTS.md](AGENTS.md#only-drive-d-the-owners-absolute-rule).

## Markdown documentation

Do not add, run, or require automated checks of the repository's Markdown documentation, including its formatting, links, contents, and consistency with code. Review documentation changes by reading them. Test executable behavior, including Markdown input or output where the product supports it.
