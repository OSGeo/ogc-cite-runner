# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- New `execute-test-suite-managed` command, which starts a teamengine container with docker or podman for the
  duration of a test run and removes it afterwards
  ([#42](https://github.com/OSGeo/ogc-cite-runner/issues/42))

### Fixed
- Network errors while waiting for teamengine to execute a test suite, such as a timeout, are now reported with a
  short error message instead of an unhandled traceback. Timeout errors suggest increasing the `--network-timeout`
  option. The full traceback is still shown when running with `--debug`


## [v0.4.0] - 2026-12-06

### Changed
- Replaced typer with cyclopts as the CLI framework, keeping the same calling commands and parameters
- Minimum supported Python version is now 3.11, as 3.10 is EOL
- The `--with-summary`, `--with-failed`, `--with-skipped` and `--with-passed` options (and their `--without-*`
  counterparts) now have distinct short flags: `-s`/`-S`, `-f`/`-F`, `-k`/`-K` and `-p`/`-P`. Previously all four
  options shared `-f`/`-F`, which made those short flags unusable
- Added a `--version` flag
- Passing an on/off flag more than once, in any of its forms (_e.g._ `--with-failed --without-failed`), is now an
  error. Previously the last occurrence would take precedence
- GitHub action and CI workflows now use uv 0.13.13 (was 0.6.13)
- GitHub action installs only the runtime dependencies of ogc-cite-runner, not the development dependency groups, and
  always runs it with the locked dependencies
- New `artifact_name` input for the GitHub action, to allow running the same test suite more than once in a workflow
  run
- New `artifact_name`, `artifact_id` and `artifact_url` outputs for the GitHub action, identifying the workflow
  artifact where execution results are stored

### Fixed
- Crash at startup with typer 0.29.0 or later ([#121](https://github.com/OSGeo/ogc-cite-runner/issues/121))
- `execute-test-suite --suite-input` failing with `2 values are required` on typer 0.26.0 or later
- `click` was imported without being declared as a dependency. ogc-cite-runner no longer uses click
- `execute-test-suite` crashing when called without any `--suite-input`
- GitHub action failing to install on runners where the newest available Python has no wheels for some dependencies.
  The Python version is now pinned via a `.python-version` file ([#123](https://github.com/OSGeo/ogc-cite-runner/issues/123))
- GitHub action changing `PATH`, the Python interpreter and some `UV_*` environment variables for later steps in the
  calling job. The action no longer modifies the job environment. uv is now installed into a private virtual
  environment instead of using `astral-sh/setup-uv`, and the uv cache is no longer saved to the GitHub Actions cache
  ([#124](https://github.com/OSGeo/ogc-cite-runner/issues/124))
- GitHub action writing files (virtualenv, build files and results) into its own directory, which is the caller's
  workspace when used with `uses: ./`. The action now works in a private directory under `$RUNNER_TEMP`
- GitHub action failing, or interfering with the caller's containers, when a container named `teamengine` or host port
  9080 is already in use, which also prevented running the action more than once in the same job. The TeamEngine
  container now gets a unique name and an ephemeral port on `localhost`
- GitHub action reporting "Test suite has passed" when the suite had failed and the `exit_with_error` input was `false`
- GitHub action failing when referenced by a full-length commit SHA (or by a branch other than `main`). The version
  of ogc-cite-runner is now detected from a `.git_archival.txt` file, which GitHub fills in when creating the archive
  of the action's repository ([#119](https://github.com/OSGeo/ogc-cite-runner/issues/119))


## [v0.3.4] - 2026-09-27

### Fixed
- Update actions used in release workflow to newer versions


## [v0.3.3] - 2026-09-27

### Changed
- Updated dependencies


## [v0.3.2] - 2026-05-08

### Added

- GitHub action now has an extra option in order to allow specifying which ogccite-teamengine image to use,
  either beta or production

### Changed

- GitHub action now defaults to using ogccite-teamengine-beta docker image

### Fixed

- Improved robustness of GitHub action
- Improved documentation


## [v0.3.1] - 2025-11-20

### Fixed

- Updated versions of internal dependencies in order fix broken installation due to click and typer conflicts


## [v0.3.0] - 2025-05-16

### Changed

- Changed name from 'cite-runner' to 'ogc-cite-runner'


### Fixed

- Fixed incorrect mentions to `localhost` in the docs, replacing them with `host.docker.internal`.


## [v0.2.0] - 2025-05-08

### Added

- GitHub action now produces full execution report in JSON format as an output

### Fixed

- Fixed running as a GitHub action, which now works again


## [v0.1.4] - 2025-04-23

### Changed

- Switched automated publishing to pypi


## [v0.1.3] - 2025-04-22

### Fixed

- Fixed automated publishing to testpypi


## [v0.1.2] - 2025-04-21

### Added

- Added automated publishing to testpypi


## [v0.1.1] - 2025-04-21

### Fixed

- Fix automated GitHub releases


## [v0.1.0] - 2025-04-21

### Added

- First release


[unreleased]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.4.0...HEAD
[v0.4.0]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.3.4...v0.4.0
[v0.3.4]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.3.3...v0.3.4
[v0.3.3]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.3.2...v0.3.3
[v0.3.2]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.3.1...v0.3.2
[v0.3.1]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.3.0...v0.3.1
[v0.3.0]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.2.0...v0.3.0
[v0.2.0]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.1.4...v0.2.0
[v0.1.4]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.1.3...v0.1.4
[v0.1.3]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.1.2...v0.1.3
[v0.1.2]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.1.1...v0.1.2
[v0.1.1]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.1.0...v0.1.1
[v0.1.0]: https://github.com/OSGeo/ogc-cite-runner/releases/tag/v0.1.0
