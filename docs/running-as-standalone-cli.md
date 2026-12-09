---
hide:
  - navigation
---

# Running as a standalone application


## Installation

ogc-cite-runner is available on the [Python Package Index (PyPI):material-open-in-new:]{: target="blank_" }
and can therefore be installed with any of the common installation methods.

=== "uv"

    Use [uv:material-open-in-new:]{: target="blank_" }, which installs
    ogc-cite-runner in an isolated environment and makes it available globally.

    ```shell
    uv tool install ogc-cite-runner
    ```

    You can then run it by calling:

    ```shell
    ogc-cite-runner --help
    ```

=== "pipx"

    Alternatively, use [pipx:material-open-in-new:]{: target="blank_" }, which also installs
    ogc-cite-runner in an isolated environment and makes it available globally.

    ```shell
    pipx install ogc-cite-runner
    ```

    You can then run it by calling:

    ```shell
    ogc-cite-runner --help
    ```

=== "pip"

    ogc-cite-runner can also be installed with [pip:material-open-in-new:]{: target="blank_" }. In that case,
    installation into a dedicated virtual environment is recommended:

    ```shell
    python3 -m venv .venv
    source .venv/bin/activate
    pip install ogc-cite-runner
    ```

    You can then run it by calling:

    ```shell
    ogc-cite-runner --help
    ```


### Requirements

ogc-cite-runner is a local runner for [OGC TEAM Engine:material-open-in-new:]{: target="blank_" } (also known as
teamengine), the OGC application that executes test suites. ogc-cite-runner therefore requires access to a teamengine
instance.

The recommended setup is to have ogc-cite-runner start teamengine as a container, which requires
[docker:material-open-in-new:]{: target="blank_" } or [podman:material-open-in-new:]{: target="blank_" } to be
installed. The [execute-test-suite-managed](#execute-test-suite-managed) command starts a teamengine container before
each test run and removes it afterwards.

Alternatively, ogc-cite-runner can use an existing teamengine instance. This setup provides more control over the
configuration and lifecycle of teamengine, and is described in
[Using an existing teamengine instance](#using-an-existing-teamengine-instance).


## Quickstart

The following command runs the test suite for OGC API Features against a service running locally on port 5000:

```shell
ogc-cite-runner execute-test-suite-managed \
    ogcapi-features-1.0 \
    --suite-input iut http://host.docker.internal:5000
```

!!! NOTE
    In the above snippet, the service being tested is referred to as `host.docker.internal` rather than `localhost`. 
    The reason for this incantation is discussed below in the 
    [specifying the service being tested](#specifying-the-service-being-tested) section.


## Usage

Once installed, ogc-cite-runner can be executed by calling the `ogc-cite-runner` application with a command
and suitable arguments.

```shell
ogc-cite-runner [OPTIONS] COMMAND [ARGS] ...
```

!!! tip

    The `--help` option displays usage information for ogc-cite-runner and for each of its commands:

    ```shell
    ogc-cite-runner --help
    ```


### Specifying the service being tested

Test suites are executed by teamengine, which runs inside a container. The URL of the service being tested, usually
provided as the `iut` suite input, must therefore be reachable from inside that container. The URL to use depends on
where the service runs:

1.  **Service on a public host** - A service running on a public host, such as a live demo instance, is referred to
    by its public host name. Example:

    ```shell
    ogc-cite-runner execute-test-suite-managed \
        # other arguments
        --suite-input iut https://demo.pygeoapi.io/master
    ```

1.  **Service on the same host** - A service running on the same host as ogc-cite-runner must be referred to as
    `host.docker.internal`, not as `localhost`. Example:

    ```shell
    # The service being tested runs locally on port 5001
    ogc-cite-runner execute-test-suite-managed \
        # other arguments
        --suite-input iut http://host.docker.internal:5001
    ```

    Inside the teamengine container, `localhost` refers to the container itself, and the host is only reachable as
    `host.docker.internal`. Further detail is available in the
    [docker engine docs:material-open-in-new:]{: target="blank_" }.

1.  **Service running as a container** - When the service being tested runs as a container, the teamengine
    container must be attached to the same container network with the `--container-network` option. The service is
    then referred to by its container name. Example:

    ```shell
    # The service being tested runs as the 'pygeoapi' container, listening
    # on port 80, on the 'myproject_default' network
    ogc-cite-runner execute-test-suite-managed \
        # other arguments
        --container-network myproject_default \
        --suite-input iut http://pygeoapi:80
    ```


## Commands

### execute-test-suite-managed

Executes a CITE test suite on a teamengine container started for the duration of the test run, and outputs its
result. This is the recommended command for running test suites.

The container is started with docker or podman before the test suite is executed. It is stopped and removed when the
command finishes, regardless of the outcome, including when the command is interrupted with `Ctrl+C` or with a
`SIGTERM` signal. Each container is given a unique name and is published on a random port of the loopback interface,
which allows several test runs to proceed concurrently.

The result is serialized in the requested output format and written to standard output, from where it can be
redirected to a file.

```shell
ogc-cite-runner execute-test-suite-managed [OPTIONS] TEST_SUITE_IDENTIFIER
```

!!! tip "Choice of teamengine image"

    By default, this command uses the `ogccite/teamengine-beta:1.0-SNAPSHOT` image, as it contains more recent
    versions of the test suites than `ogccite/teamengine-production:1.0-SNAPSHOT`. The
    `--teamengine-image production` option selects the image documented as matching the OGC production system.

!!! note "Using podman"

    The host is reachable from the container as `host.docker.internal` with both docker and podman. With podman,
    this **requires version 4.7 or later**.


##### Arguments

- `TEST_SUITE_IDENTIFIER` - Identifier of the test suite in teamengine. Known identifiers are listed in the
  [section on OGC test suites](ogc-test-suites.md). Example: `ogcapi-features-1.0`


##### Options { #execute-test-suite-managed-options }

Options for the test run and its result:

| name | description |
| ---- | ----------- |
| `--help` | Displays usage information for the command, including a description of its arguments and options. |
| `--suite-input` | Input for the test suite specified with TEST_SUITE_IDENTIFIER. The available inputs depend on the test suite.<br><br>This option can be specified multiple times.<br><br>Each input is specified as a name and a value, separated by a space (_i.e._ `--suite-input {name} {value}`).<br><br>**The URL of the service being tested must follow the guidance in the [section on specifying the service being tested](#specifying-the-service-being-tested).**<br><br>Example: `--suite-input iut http://host.docker.internal:5000 --suite-input noofcollections -1`|
| `--teamengine-username` | Username for authenticating with teamengine. Can also be set via the `TEAMENGINE_USERNAME` environment variable. The default value matches the one expected by the `beta` and `production` images. |
| `--teamengine-password` | Password for authenticating with teamengine. Can also be set via the `TEAMENGINE_PASSWORD` environment variable. The environment variable is preferable to the command-line option, as it keeps the password out of process listings. The default value matches the one expected by the `beta` and `production` images. |
| `--output-format` | Format for the ogc-cite-runner result. Available options are:<br><ul><li><code>console</code> - Formatted for reading in a terminal. This is the default.</li><li><code>json</code> - JSON document, suitable for further processing by other programs.</li><li><code>markdown</code> - Markdown document.</li><li><code>raw</code> - Unmodified XML result, as provided by teamengine.</li></ul>
| `--with-summary`/`--without-summary`<br>(short: `-s`/`-S`) | Whether the output includes a summary. This option is enabled by default and is disabled with `--without-summary`. |
| `--with-failed`/`--without-failed`<br>(short: `-f`/`-F`) | Whether the output includes a section with details about failed tests. This option is disabled by default and is enabled with `--with-failed`. |
| `--with-skipped`/`--without-skipped`<br>(short: `-k`/`-K`) | Whether the output includes a section with details about skipped tests. This option is disabled by default and is enabled with `--with-skipped`. |
| `--with-passed`/`--without-passed`<br>(short: `-p`/`-P`) | Whether the output includes a section with details about passed tests. This option is disabled by default and is enabled with `--with-passed`. |
| `--exit-with-error`/`--exit-without-error`<br>(short: `-e`/`-E`) | Whether the exit code is 1 when the test suite has failed. This option is enabled by default and is disabled with `--exit-without-error`. |

Options for the teamengine container:

| name | description |
| ---- | ----------- |
| `--teamengine-image` | Container image providing teamengine. The value is either `beta` (the default), `production`, or a full image reference, such as `registry.example.com/teamengine:1.0`. A full image reference also requires `--teamengine-path`. |
| `--teamengine-path` | URL path where teamengine is served inside the container, such as `/teamengine`. Required when `--teamengine-image` is a full image reference, and not accepted with the `beta` and `production` images, whose paths are already known. |
| `--container-engine` | Container engine used to run teamengine. Available options are `docker` (the default) and `podman`. |
| `--container-network` | Name of an existing container network to attach the teamengine container to. Other containers on that network are then reachable by their name. This is required when the service being tested runs as a container. |
| `--container-pull-policy` | Policy for pulling the teamengine image. Available options are `missing` (the default), which pulls the image only when it is not present locally, `always` and `never`. The `beta` and `production` images reuse the `1.0-SNAPSHOT` tag for new versions, so the `always` policy is required to obtain their most recent version. |


##### Examples

1. Run the test suite for OGC API Features against a service running locally on port 5000, and output only the
   result summary to the terminal:

    ```shell
    ogc-cite-runner execute-test-suite-managed \
        ogcapi-features-1.0 \
        --suite-input iut http://host.docker.internal:5000
    ```

2. Run the test suite for OGC API Features against the
   [pygeoapi demo service:material-open-in-new:]{: target="blank_" }, and write the full report in Markdown format
   to the `result.md` file:

    ```shell
    ogc-cite-runner \
        --network-timeout 200
        execute-test-suite-managed \
        ogcapi-features-1.0 \
        --suite-input iut https://demo.pygeoapi.io/stable \
        --suite-input noofcollections 2 \
        --with-failed \
        --with-skipped \
        --with-passed \
        --output-format markdown \
    > result.md
    ```

3. Run the test suite for OGC API Processes against a service running locally on port 5000, and pipe the full
   report in JSON format to `jq` for further processing:

    ```shell
    ogc-cite-runner execute-test-suite-managed \
        ogcapi-processes-1.0 \
        --suite-input iut http://host.docker.internal:5000 \
        --output-format json \
    | jq '.passed'
    ```

4. Run the test suite for OGC API Features against a service running as the `pygeoapi` container on the
   `myproject_default` network, using podman and the most recent production image:

    ```shell
    ogc-cite-runner execute-test-suite-managed \
        ogcapi-features-1.0 \
        --teamengine-image production \
        --container-pull-policy always \
        --container-engine podman \
        --container-network myproject_default \
        --suite-input iut http://pygeoapi:80
    ```


### execute-test-suite

!!! WARNING

    This is considered an advanced mode - if in doubt you probably should be using `execute-test-suite-managed` instead

Executes a CITE test suite on an existing teamengine instance, and outputs its result.

This command is an alternative to the [execute-test-suite-managed command](#execute-test-suite-managed) for setups
that require more control over teamengine, such as:

- Execution of several test suites on a single teamengine instance, without the startup time of a new container for
  each run
- teamengine instance running on another host, or not running as a container
- teamengine container with settings not provided by the `execute-test-suite-managed` command

```shell
ogc-cite-runner execute-test-suite [OPTIONS] TEAMENGINE_BASE_URL TEST_SUITE_IDENTIFIER
```


#### Using an existing teamengine instance

A teamengine instance can be started locally from its
[docker image:material-open-in-new:]{: target="blank_" }:

```shell
docker pull ogccite/teamengine-beta:1.0-SNAPSHOT
docker run \
    --rm \
    --name=teamengine \
    --add-host=host.docker.internal:host-gateway \
    --publish=9080:8080 \
    ogccite/teamengine-beta:1.0-SNAPSHOT
```

!!! note

    The `--add-host=host.docker.internal:host-gateway` flag is only required with docker engine, as discussed in
    the [docker engine docs:material-open-in-new:]{: target="blank_" }. It can be omitted with docker desktop.

The resulting teamengine instance is accessible at <http://localhost:9080/te2>, which is the value to provide as the
`TEAMENGINE_BASE_URL` argument.

The URL path depends on the image: the `ogccite/teamengine-beta` image serves teamengine at `/te2`, while the
`ogccite/teamengine-production` image serves it at `/teamengine`.

The guidance in the [section on specifying the service being tested](#specifying-the-service-being-tested) also
applies to a teamengine instance started this way. When the service being tested runs as a container, the teamengine
container must be attached to the same network with docker's `--network` option.


##### Arguments

- `TEAMENGINE_BASE_URL` - Base URL of the teamengine service. Example: `http://localhost:9080/te2`
- `TEST_SUITE_IDENTIFIER` - Identifier of the test suite in teamengine. Known identifiers are listed in the
  [section on OGC test suites](ogc-test-suites.md). Example: `ogcapi-features-1.0`


##### Options

This command accepts the same [options for the test run and its result as the execute-test-suite-managed
command](#execute-test-suite-managed-options). It does not accept the options for the teamengine container.


##### Examples

1. Run the test suite for OGC API Features on a teamengine instance running locally on port 9080, against a service
   running locally on port 5000, and output only the result summary to the terminal:

    ```shell
    ogc-cite-runner execute-test-suite \
        http://localhost:9080/te2 \
        ogcapi-features-1.0 \
        --suite-input iut http://host.docker.internal:5000
    ```


### parse-result

Parses the result of an earlier test run that used the `raw` output format.

This command allows several reports, with different output formats or levels of detail, to be produced from a single
test run.

##### Arguments

-   `TEST_SUITE_RESULT` - Path to an XML file containing the raw result of an earlier ogc-cite-runner run. A result
    file generated directly by teamengine is also accepted, provided that it uses the
    [teamengine EARL output format]. The special value `-` reads the result from standard input, as in:

    ```shell
    ogc-cite-runner execute-test-suite-managed \
        ogcapi-features-1.0 \
        --suite-input iut http://host.docker.internal:5000 \
        --output-format raw \
    | ogc-cite-runner parse-result -
    ```


##### Options

This command accepts the following subset of the
[options of the execute-test-suite-managed command](#execute-test-suite-managed-options):

- `--output-format`
- `--with-summary`/`--without-summary`
- `--with-failed`/`--without-failed`
- `--with-skipped`/`--without-skipped`
- `--with-passed`/`--without-passed`
- `--exit-with-error`/`--exit-without-error`


##### Examples

1. Parse the `raw-results.xml` file of an earlier test run, and output the result to the terminal:

    ```shell
    ogc-cite-runner parse-result raw-results.xml
    ```

2. Run the test suite for OGC API Processes, save the raw result to the `raw-results.xml` file, and then parse it
   into a Markdown report:

    ```shell
    RAW_RESULT_PATH=raw-results.xml

    ogc-cite-runner execute-test-suite-managed \
        ogcapi-processes-1.0 \
        --suite-input iut http://host.docker.internal:5000 \
        --output-format raw \
    > ${RAW_RESULT_PATH}

    ogc-cite-runner parse-result ${RAW_RESULT_PATH} \
        --with-failed \
        --with-skipped \
        --with-passed \
        --output-format markdown \
    > parsed-results.md
    ```


### execute-test-suite-from-github-actions

!!! WARNING

    This command provides a simplified interface for use by the ogc-cite-runner GitHub action. For standalone use, the
    [execute-test-suite-managed command](#execute-test-suite-managed) is preferable.

## Global options

ogc-cite-runner provides the following global options, which are mainly useful for debugging. Global options must be
provided before the command name.


| name | description |
| ---- | ----------- |
| `--debug`/`--no-debug` | Whether ogc-cite-runner runs in debug mode, which outputs additional runtime information for development purposes. This option is disabled by default and is enabled with `--debug`. |
| `--network-timeout` | Timeout, in seconds, for network requests to the teamengine service. The default value is `120`. |

##### Examples

1. Run ogc-cite-runner in debug mode:

    ```shell
    ogc-cite-runner --debug parse-result raw-results.xml --output-format console
    ```


[docker engine docs:material-open-in-new:]: https://docs.docker.com/reference/cli/docker/container/run/#add-host
[docker image:material-open-in-new:]: https://hub.docker.com/r/ogccite/teamengine-beta
[docker:material-open-in-new:]: https://docs.docker.com/engine/
[podman:material-open-in-new:]: https://podman.io/
[pygeoapi demo service:material-open-in-new:]: https://demo.pygeoapi.io/stable
[OGC TEAM Engine:material-open-in-new:]: https://opengeospatial.github.io/teamengine/
[Python Package Index (PyPI):material-open-in-new:]: https://pypi.org/project/ogc-cite-runner/
[uv:material-open-in-new:]: https://docs.astral.sh/uv/guides/tools/#installing-tools
[pipx:material-open-in-new:]: https://pypa.github.io/pipx/
[pip:material-open-in-new:]: https://pip.pypa.io/en/stable/
[teamengine EARL output format:material-open-in-new:]: https://opengeospatial.github.io/teamengine/users.html#EARL_.28RDF.2FXML.29
