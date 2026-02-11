# Dependencies and licenses

## Policy

Use established Python ecosystem libraries under permissive licenses. Prefer standard implementations for web routing, SQL, migrations, feed parsing, HTTP, text extraction and scheduling. Avoid paid/cloud service requirements. Application-specific rules such as article identity, lease ownership and retry scheduling remain this project's own code.

Direct library/version/license metadata was checked against the primary project/PyPI sources on December 16, 2026. The table below is a **direct dependency inventory**, not a claim that a complete installed transitive environment has been audited. No dependencies were installed in this task. A resolved lockfile and transitive inventory are a milestone-0 requirement before declaring the environment fully reviewed.

## Direct runtime dependencies

| Package | Pinned version | License | Role / primary source |
| --- | --- | --- | --- |
| Flask | 3.1.3 | BSD-3-Clause | Web framework: https://pypi.org/project/Flask/ |
| SQLAlchemy | 2.1.10 | MIT | ORM/transactions: https://pypi.org/project/SQLAlchemy/ |
| Alembic | 1.20.1 | MIT | Schema migration tooling: https://pypi.org/project/alembic/ |
| feedparser | 6.0.14 | BSD-2-Clause | RSS/Atom parser: https://pypi.org/project/feedparser/ |
| urllib3 | 2.8.1 | MIT | HTTP client: https://pypi.org/project/urllib3/ |
| beautifulsoup4 | 4.15.0 | MIT | Plain-text extraction: https://pypi.org/project/beautifulsoup4/ |
| APScheduler | 3.11.3 | MIT | Optional dedicated scheduling process: https://pypi.org/project/APScheduler/ |
| Waitress | 3.0.2 | ZPL-2.1 | Windows/Linux WSGI server: https://pypi.org/project/waitress/ |
| pg8000 | 1.31.8 | BSD-3-Clause | SQLAlchemy-supported pure-Python PostgreSQL driver: https://pypi.org/project/pg8000/ |

Waitress's Zope Public License 2.1 is a permissive license; its terms include preserving notices, modification notices where applicable and non-endorsement requirements. Primary license text: https://github.com/Pylons/waitress/blob/main/LICENSE.txt.

pg8000 was selected as the permissively licensed PostgreSQL driver supported by SQLAlchemy. The project uses the same SQLAlchemy model/service code for SQLite and PostgreSQL. It does not reimplement a PostgreSQL protocol client.

## Test/build dependencies and runtime components

| Component | Choice | License/source |
| --- | --- | --- |
| pytest | 9.2.0 | MIT: https://pypi.org/project/pytest/ |
| setuptools | 84.2.1 | MIT: https://pypi.org/project/setuptools/ |
| Python | 3.15.3 container; source 3.12+ | PSF License Agreement, with bundled component notices: https://docs.python.org/3/license.html |
| PostgreSQL | 19.0 container | PostgreSQL License: https://www.postgresql.org/about/licence/ |
| Browser UI | Project HTML/CSS/vanilla JS | No third-party frontend/CDN library |
| SQLite | Python standard-library backend | SQLite core is public domain; Python bindings follow Python distribution terms |

Container distributions also include system packages under their own licenses. This inventory is about selected application dependencies; it does not assert that every OS package in the Python/PostgreSQL images has a permissive license. If an application-only policy is extended to all distribution/system components, audit the actual images separately.

## Resolution and notice handling

- Pin direct dependencies in pyproject.toml. Do not use unbounded versions or install prereleases casually.
- After the user chooses to install, resolve the full graph and generate a lockfile with hashes appropriate to the chosen package workflow/platform.
- Review transitive runtime, optional and build dependencies from the actual resolution. Check license expressions and bundled LICENSE/NOTICE files, not just a package classifier.
- Retain dependency license/notice files in installed distributions and packaged/container outputs. Do not strip notices during slimming.
- Record names/versions/license expressions and flag missing or ambiguous metadata for review before adding/releasing the dependency.
- Do not claim that direct version pins make transitive resolution fully reproducible.
- Do not add cloud SDKs, external AI services, paid feeds or account-based providers as mandatory runtime dependencies.

The repository does not assign an open-source license to the user's own application code. That distribution choice remains separate from the licenses of its dependencies.
