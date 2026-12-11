# Predeclared external-validation selection (written before implementation, freeze and download)

**Criteria.** Each selected page must satisfy all of the following.
- **C1.** Official upstream repository with a permissive licence. The commit SHA is pinned and every downloaded file is SHA-256 hashed.
- **C2.** A standalone, prebuilt HTML page with compiled CSS in the same pinned commit, loadable offline. Other requests are blocked and recorded.
- **C3.** The page shows at least two **colour-coded** semantic variants of one documented component: status variants such as success, warning and error, or selection states such as active vs inactive.
- **C4.** It is within the declared resource limits (15,000 elements, 30,000 px).
- **C5.** It is not from the Bootstrap or Bootswatch ecosystem used in development.

Pages failing C3 are not used as positive validation evidence. Pages failing C4 are reported as RESOURCE_LIMIT.

**Candidates checked by repository metadata only** (GitHub API, no page viewed).
- Spectre.css (MIT; `docs/` contains prebuilt HTML and `docs/dist/*.css`): qualifies under C2.
- Materialize (MIT; branch `v1-dev` has prebuilt root HTML pages and `dist/css`): qualifies under C2.
- Bulma and Tabler: their documentation consists of templates that need a build step, so they fail C2.
- Pico examples: little colour-coded status, so they would likely fail C3.

**Selected pages** (fixed now, by component name):
1. Spectre.css `docs/elements/labels.html`: colour-coded status labels.
2. Spectre.css `docs/components/pagination.html`: active page vs other pages.
3. Materialize `pagination.html` (branch `v1-dev`): active page vs other pages.

**Amendment (after the implementation freeze, before any selected page was rendered or evaluated).**
`pagination.html` does not exist at the pinned Materialize `v1-dev` commit (HTTP 404). Its documentation consists of Jade templates, so it **fails C2**.

Substitute, chosen from an ordered list by repository metadata only:
1. Semantic UI (MIT): prebuilt `dist/` CSS and standalone `examples/*.html`. It passes C2.
2. Picnic CSS: kept in reserve.

Page rule for Semantic UI: among `examples/*.html` and `examples/components/*.html`, take the page with the most class-token occurrences of
{positive, negative, warning, error, success, active}, counted with grep on the raw HTML (smallest file on a tie). The count is recorded in `external/SOURCES.json`.

Each page is loaded with only the files it references from the pinned commit. Annotations are written after the implementation freeze and read only by `run.py`.
Redistribution: the source files are MIT-licensed. Downloaded sources and renders stay in a local ignored directory, and only hashes, licence records and measurements are committed.
