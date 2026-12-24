# Maintaining this documentation site

The site is published on GitHub Pages. Its pages are generated from the repository's existing documentation and skill usage examples. No browser framework or runtime service is required.

## Build locally

From the repository root, use Python 3.10 or later:

```sh
python3 -m venv .venv-docs
.venv-docs/bin/python -m pip install -r requirements-docs.txt
.venv-docs/bin/python scripts/build-docs.py
.venv-docs/bin/python scripts/check-docs.py
python3 -m http.server 8000 --directory dist
```

Open `http://localhost:8000`. The build creates `dist/`, which is ignored by Git.

## Update content

- Edit `docs/skills/<skill>.md` to update a skill's in-depth page (when to use it, inputs, workflow, boundaries, and example prompts). When this file exists, the builder publishes it as the skill page and adds the invocation note and a link to the skill's `SKILL.md`.
- Edit `docs/usage.md` to update the complete usage guide. For a skill without a `docs/skills/` guide, the builder extracts its section from this file instead.
- Edit `README.md` to update installation instructions. The builder extracts its installation section.
- Edit `site/index.md` for home content, `site/home-template.html` for its layout, and `site/assets/home.css` for home styles. The guide pages use `site/template.html`.
- Edit `site/reader.json` to group skills in the directory. Each row contains the skill slug, a Lucide icon name from `site/reader-icons.svg`, and a short summary. List each skill once. The builder uses the catalog for descriptions and invocation modes. It takes a standalone Codex prompt from each guide when available and otherwise shows the skill command.
- Update the page list in `scripts/build-docs.py` when adding a guide. Add new skills to the usage guide and the builder's skill list together.
- Keep commands grounded in actual host and installer behavior. Discovery checks do not prove interactive invocation.

The builder checks that every packaged skill has a usage page. The link checker checks all generated internal page, asset, and fragment links. Source links lead back to GitHub; repository-relative links that are not published pages also lead to GitHub.

## Reader appearance

The header's **Dark mode** toggle switches between light and dark appearance.
The first visit opens in light mode. The site remembers your choice across
guides and reloads. If browser storage is unavailable, the toggle still works
for the current page.

Theme colors live in `site/assets/style.css`. `site/assets/theme.js` applies the
initial preference before the stylesheet loads and connects the accessible toggle.
Print styles use a light background in either mode.

## Publish

Both workflows run on pushes to `main` and pull requests targeting `main`.
Python and Node checks are required before merging. Release PRs must come
from this repository's `dev` branch. A push to `dev` alone starts neither workflow.

The Documentation workflow runs only when site inputs change. Only a push
to `main` can upload the Pages artifact and deploy it. Restrict the
`github-pages` environment to the `main` branch.

Repository Settings → Pages must use **GitHub Actions** as the source. Deployment follows the [GitHub Pages custom workflow](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) model.

## Content evidence

| Published content | Repository evidence |
| --- | --- |
| Installation commands and limitations | `README.md`, `scripts/install-skills.py`, plugin manifests |
| Skill prompts, inputs, expected results, boundaries | `docs/skills/*.md`, `docs/usage.md`, each `skills/*/SKILL.md` |
| Version and skill inventory | `plugin.json`, packaged `skills/` directories |
| Routing and handoff | `docs/routing.md`, `docs/skill-contract.md` |
| Historical check results and limitations | `docs/verification.md`, linked repository reports |
| Attribution and licensing | `SOURCE_NOTICES.md`, `upstream-lock.json` |

The site build and link check verify the generated documentation. They do not execute the example agent prompts or repeat the historical skill evaluations.
