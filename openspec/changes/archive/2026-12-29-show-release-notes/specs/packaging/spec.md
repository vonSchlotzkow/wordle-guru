# Spec Delta

## ADDED Requirements

### Requirement: Bundle app version and structured release notes at build time
The package build configuration SHALL generate and bundle both a VCS-derived version module and structured Reno release notes JSON (via `reno-structured-output>=0.7.0rc2` Hatchling build hook) into source distributions, wheels, and static Flet web bundles while keeping both generated files out of version control and adding zero runtime dependencies.

#### Scenario: Source distribution and wheel include bundled release notes and version
- **WHEN** a source distribution (`sdist`) or wheel (`wheel`) is built from the repository (including two-stage `sdist` to gitless `wheel` builds)
- **THEN** the built distribution contains both the generated version module and the structured `release_notes.json` package resource, and `[project.dependencies]` remains free of `reno`, `pyyaml`, and `reno-structured-output`

#### Scenario: Generated build artifacts stay untracked in git
- **WHEN** local builds generate the version module and `release_notes.json`
- **THEN** both files are ignored by git while the package resource directory remains present in fresh checkouts

#### Scenario: Static Flet web builds bundle fresh version and release notes
- **WHEN** the static Flet web bundle is built locally or in the GitHub Pages workflow (for release tags, `main` pre-releases, or PR previews)
- **THEN** fresh version and `release_notes.json` artifacts are generated from full git history before `flet build web` runs and are packaged inside the resulting web bundle (`app.zip`) so the deployed web app displays the real version and release notes
