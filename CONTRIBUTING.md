# Contributing to LychD

Start with [developer onboarding](docs/onboarding/index.md). The package lives in
`src/lychd/`, its tests in `tests/`, and the Hexanomicon in `docs/`.

## Make a change

Start a topic branch from `dev` and open a pull request back to `dev`. For substantial work,
check existing issues and pull requests first and agree on an outcome in the owning issue.
Describe the change, link related work and record the checks you ran. Keep private material
outside the checkout.

From the repository root, run the same checks as CI with [uv](https://docs.astral.sh/uv/).

```sh
uv run --locked python -m unittest discover -s tests -v
uv run --locked lychd --help
uv run --locked --only-group docs zensical build --clean
```

The final command builds the documentation in `site/`. Changes to documented behavior
belong in the same pull request as the code and tests that establish it.

## Review and promotion

| Target | Purpose | Required approvals |
| --- | --- | --- |
| `dev` | Integrate reviewed topic branches | One |
| `main` | Promote the reviewed `dev` snapshot | Two |

Both branches require a pull request, passing **Foundation checks** and **Hexanomicon build**,
and resolved review conversations. Obtain fresh approval after changing a reviewed diff.
These requirements apply to administrators. Branch protection must allow no bypass,
force pushes or deletions. Configure enforcement in GitHub’s repository settings.

Promote `dev` by opening a pull request against `main`. The documentation workflow
publishes the Hexanomicon to GitHub Pages after a push to `main`.
