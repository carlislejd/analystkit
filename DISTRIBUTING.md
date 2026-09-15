# Distributing AnalystKit

AnalystKit has two coordinated artifacts:

1. The Python package, which provides chart and report functionality.
2. The self-contained `skills/analystkit/` directory, which teaches an agent
   how to apply the package consistently.

## Prepare a release

1. Update the version in `pyproject.toml`, `analystkit/__init__.py`,
   `.codex-plugin/plugin.json`, and `.claude-plugin/plugin.json`.
2. Add the release notes to `CHANGELOG.md`.
3. Synchronize the skill references:

   ```bash
   python scripts/sync_skill_references.py
   python scripts/sync_skill_references.py --check
   ```

4. Validate the skill and plugins, then run the package tests.
5. Build the wheel and source distribution and inspect their contents.
6. Commit, tag the release as `vX.Y.Z`, and push the tag.
7. Test installation from the tag in a clean virtual environment.

## Test the user journey

From a fresh checkout or clean machine:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install ".[export]"
python scripts/install_agent_skill.py --target codex --dry-run
python skills/analystkit/scripts/verify_install.py
```

Also test the Claude marketplace flow documented in `README.md` and confirm
that the installed plugin exposes the `analystkit` skill.

## PyPI preparation

The package already uses a PEP 517 build backend and includes basic PyPI
metadata. Before the first upload:

1. Confirm that the `analystkit` project name is available or choose the final
   distribution name.
2. Create a PyPI account, enable two-factor authentication, and use a trusted
   publisher from CI rather than storing an API token in the repository.
3. Upload to TestPyPI first and install the resulting artifact in a clean
   environment.
4. Confirm that the wheel contains the intended Python modules and fonts.
   Confirm that it also contains `analystkit/_agent_skill` and the
   `analystkit-install-skill` console entry point.
5. Publish the identical tested artifacts to PyPI.

Once published, replace the GitHub-first package command in `README.md` with:

```bash
python -m pip install "analystkit[export]"
```

Keep the tagged GitHub command as the source-install alternative.

## Required rights review

The MIT license covers the repository's software and documentation, but a
public release must separately confirm permission to redistribute and permit
the intended use of:

- the PP Neue Montreal font files;
- the Items font file;
- Bitwise names, visual identity, and branded output conventions.

Do not represent the bundled fonts or Bitwise trademarks as MIT-licensed
unless their owners have explicitly granted those rights. If public
redistribution is not permitted, move restricted fonts and brand assets to a
private companion package and provide open fallback fonts in the public
package.
