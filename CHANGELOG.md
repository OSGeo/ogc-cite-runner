# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- Replaced typer with cyclopts as the CLI framework, keeping the same calling commands and parameters
- Minimum supported Python version is now 3.11, as 3.10 is EOL
- The `--with-summary`, `--with-failed`, `--with-skipped` and `--with-passed` options (and their `--without-*`
  counterparts) now have distinct short flags: `-s`/`-S`, `-f`/`-F`, `-k`/`-K` and `-p`/`-P`. Previously all four
  options shared `-f`/`-F`, which made those short flags unusable
- Added a `--version` flag
- Passing an on/off flag more than once, in any of its forms (_e.g._ `--with-failed --without-failed`), is now an
  error. Previously the last occurrence would take precedence

### Fixed
- Crash at startup with typer 0.29.0 or later ([#121](https://github.com/OSGeo/ogc-cite-runner/issues/121))
- `execute-test-suite --suite-input` failing with `2 values are required` on typer 0.26.0 or later
- `click` was imported without being declared as a dependency. ogc-cite-runner no longer uses click
- `execute-test-suite` crashing when called without any `--suite-input`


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


[unreleased]: https://github.com/OSGeo/ogc-cite-runner/compare/v0.3.4...HEAD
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
