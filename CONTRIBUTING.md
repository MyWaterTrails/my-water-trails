# Contributing

My Water Trails is currently in product definition, research, and prototype development.

## Working approach

- Keep changes focused and easy to review.
- Explain the purpose of a change in the commit message.
- Preserve the distinction between evidence-based decision support and safety guarantees.
- Document important product decisions and their rationale.
- Do not add application frameworks, production services, or new dependencies until the technical approach is selected.

For future collaborative code changes, use a short-lived feature branch and merge reviewed work into `main`. A permanent development branch is not required at this stage.

## Documentation

Place materials according to their purpose:

- `docs/product/` for product direction, scope, requirements, and decisions
- `docs/research/` for research findings, source notes, and validation
- `docs/design/` for UX flows, interaction guidance, and design specifications

## Sensitive information

Never commit secrets, credentials, personal data, or private location information. Follow [SECURITY.md](SECURITY.md).
