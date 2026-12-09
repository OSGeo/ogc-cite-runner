---
hide:
  - navigation
---

# Running as a GitHub action

![github-action-runner](assets/github-action-demo.png)

## Overview

In order to run ogc-cite-runner as a [GitHub action:material-open-in-new:]{: target="blank_" }, include
it in your workflow and specify which test suite to run, alongside any relevant parameters.

Include it as any other GitHub action, by creating a workflow step that
specifies `uses: OSGeo/ogc-cite-runner@<version>` and provide execution parameters in the
`with` parameter.


!!! tip

    As a good practice, ensure you pin to a specific ogc-cite-runner version. You can reference either a version
    tag or, for stronger guarantees, the full-length commit SHA of a release (which, unlike a tag, cannot be moved),
    optionally with a comment noting the version:

    ```yaml
    uses: OSGeo/ogc-cite-runner@<full-length-commit-sha> # v0.4.0
    ```

    Tools like [Dependabot:material-open-in-new:]{: target="blank_" } can keep such SHA references up to date.


!!! tip

    Although ogc-cite-runner is not yet published in the
    [GitHub marketplace:material-open-in-new:]{: target="blank_" } it can still be used in GitHub CI workflows.

Here is a simple example usage:

```yaml
jobs:
  perform-cite-testing:
    runs-on: ubuntu-24.04
    steps:

      # other steps which start your OGC implementation and wait for it to become available

      - name: test ogcapi-features compliancy
        uses: OSGeo/ogc-cite-runner@v0.4.0
        with:
          test_suite_identifier: ogcapi-features-1.0
          test_session_arguments: iut=http://host.docker.internal:5001
```

## Inputs

When run as a GitHub action, ogc-cite-runner expects the following inputs to be provided:


### `test_suite_identfier`

- **Required**: Yes
- **Description**: Identifier of the test suite to be executed. Test suite identifiers can be gotten from
  the [OGC Test suites section](ogc-test-suites.md).

    Example:

    ```yaml
    test_suite_identifier: 'ogcapi-features-1.0'
    ```


### `test_session_arguments`

- **Required**: Yes
- **Description**: Test session arguments to be passed to TeamEngine. These depend on the test
    suite that is going to be executed.

    Must be provided as a space-separated list of `key=value` pairs. Examples:

    - A simple yaml string
      ```yaml
      test_session_arguments: 'iut=http://host.docker.internal:5001 noofcollections=-1'
      ```

    - If you prefer to use a multiline string, then  we recommend use of YAML *folded blocks* with the _strip_
      chomping indicator (AKA put a dash after the folded block indicator, AKA this: `>-`)
      ```yaml
      test_session_arguments: >-
        iut=http://host.docker.internal:5001
        noofcollections=-1
      ```


    !!! warning "Specifying the URL of the OGC service being tested"

        Special care must be given with respect to specifying the URL of the OGC service which is being tested:

        1.  **The service is running on a public host** - If the OGC service is running on a public host, for example
            if you have a live demo instance, you can just refer to its public name. Example:

            ```yaml
            test_session_arguments: 'iut=https://demo.pygeoapi.io/master'
            ```

        1.  **The service is running on the same host** - When you are testing an OGC service which is running on
            the same host, as will often be the case if you start it on the same GitHub workflow, you must not refer
            to the host as `localhost`, but rather as `host.docker.internal`. Example:

            ```yaml
            # Somewhere in the workflow there is a previous step which has started
            # the service to be tested and it is running locally on port 5001
            test_session_arguments: 'iut=http://host.docker.internal:5001'
            ```

            The reason for this is that the TeamEngine service that is started by ogc-cite-runner is running
            as a docker container and is only able to recognize the host as `host.docker.internal`. Check the
            [docker engine docs:material-open-in-new:]{: target="blank_" } for more detail.

        1.  **The service is running as a docker container** - When the OGC service runs as a docker container,
            for example as a [service container:material-open-in-new:]{: target="blank_" } of the job, you can
            attach the TeamEngine container to the same docker network with the
            [container_network](#container_network) input and refer to the service by its name. Example:

            ```yaml
            test_session_arguments: 'iut=http://pygeoapi:80'
            container_network: ${{ job.services.pygeoapi.network }}
            ```


### `teamengine_image`

- **Required**: No (defaults to `beta`)
- **Description**: Docker image to use when spinning up a local TeamEngine container. Accepted values are:

    - `beta` - uses the [ogccite/teamengine-beta:1.0-SNAPSHOT:material-open-in-new:]{: target="blank_" } image.
      This is the default, as it contains more recent versions of test suites
    - `production` - uses the
      [ogccite/teamengine-production:1.0-SNAPSHOT:material-open-in-new:]{: target="blank_" } image
    - A full image reference, such as `registry.example.com/teamengine:1.2.3` or an image pinned by its digest. This
      also requires the [teamengine_path](#teamengine_path) input

    This input is only relevant when `teamengine_url` is not provided.

    Example:

    ```yaml
    teamengine_image: production
    ```


### `teamengine_path`

- **Required**: No (defaults to not set)
- **Description**: URL path where TeamEngine is served inside the container, such as `/teamengine`. Required when
  [teamengine_image](#teamengine_image) is a full image reference, and not accepted otherwise, as the paths of the
  `beta` and `production` images are already known.

    This input is only relevant when `teamengine_url` is not provided.

    Example:

    ```yaml
    teamengine_image: registry.example.com/teamengine:1.2.3
    teamengine_path: /teamengine
    ```


### `container_network`

- **Required**: No (defaults to not set)
- **Description**: Docker network to attach the TeamEngine container to. This makes other containers on that network
  reachable by their name, which is useful when the OGC service being tested runs as a docker container, for example
  as a [service container:material-open-in-new:]{: target="blank_" } of the job. The network of a job's service
  containers is available in the `job.services.<service_id>.network` context.

    This input is only relevant when `teamengine_url` is not provided.

    Example:

    ```yaml
    container_network: ${{ job.services.pygeoapi.network }}
    ```


### `container_pull_policy`

- **Required**: No (defaults to `missing`)
- **Description**: When to pull the TeamEngine docker image. One of:

    - `missing` - pull the image only if it is not available locally. This is the default
    - `always` - always pull the image. This is useful on self-hosted runners, where an outdated version of an image
      whose tag is reused, such as the `1.0-SNAPSHOT` tag of the `beta` and `production` images, may be available
      locally
    - `never` - never pull the image

    This input is only relevant when `teamengine_url` is not provided.

    Example:

    ```yaml
    container_pull_policy: always
    ```


### `teamengine_url`

- **Required**: No (defaults to not set)
- **Description**: URL of the TeamEngine instance to be used for running tests.

    If this parameter is not specified then the action will spin up a local
    TeamEngine docker container and use it for testing. The container is configured with the
    [teamengine_image](#teamengine_image), [teamengine_path](#teamengine_path),
    [container_network](#container_network) and [container_pull_policy](#container_pull_policy) inputs, which
    cannot be used together with this input.

    When providing a value for this option, it can be used in conjunction with
    the `teamengine_username` and `teamengine_password` in order to provide
    authentication credentials.

    !!! note
        The value of `teamengine_url` must be the URL of the landing page of the TeamEngine service.
        The path depends on the image being used:

        - `ogccite/teamengine-production` — landing page is at `/teamengine`
        - `ogccite/teamengine-beta` — landing page is at `/te2`

    Examples:

    - When you intend for the action to spin up a local docker instance there is
      no need to supply this argument. The action will run totally self-contained

    - When using the remote TeamEngine instance located at `https://my-server`
      with a pre-existing user `myself` and a password of `something`:

      ```yaml
      teamengine_url: 'https://my-server/teamengine'
      teamengine_username: 'myself'
      teamengine_password: 'something'
      ```


### `teamengine_username`

- **Required**: No (defaults to `ogctest`)
- **Description**: Username to be used when logging in to a remote TeamEngine instance.
  Defaults to `ogctest`, which is a user that is pre-created on the official TeamEngine docker image.


### `teamengine_password`

- **Required**: No (defaults to `ogctest`)
- **Description**: Password to be used when logging in to a remote TeamEngine instance.
  Defaults to `ogctest`, which is the password used for the pre-created user on the official TeamEngine docker image


### `network_timeout_seconds`

- **Required**: No (defaults to `120`)
- **Description**: Timeout value for network requests, in seconds


### `with_failed`

- **Required**: No (defaults to `'false'`)
- **Description**: Whether the output report should include information about failed tests.

    Note that regardless of this input's value, the workflow execution logs always include the full test suite
    execution details, which include any information related to failed tests.

!!! note

    [GitHub actions inputs:material-open-in-new:]{: target="blank_" } are always interpreted as strings by default.
    However, this input is parsed into a boolean with the GitHub actions
    [fromJSON() function:material-open-in-new:]{: target="blank_" } and is then evaluated with
    GitHub's [ternary operator:material-open-in-new:]{: target="blank_" }. This means that if you pass it a value of
    either `'true'` or `'false'` everything will work as intended.



### `with_skipped`

- **Required**: No (defaults to `false`)
- **Description**: Whether the output report should include information about skipped tests

    Note that regardless of this input's value, the workflow execution logs always include the full test suite
    execution details, which include any information related to skipped tests.

!!! note

    [GitHub actions inputs:material-open-in-new:]{: target="blank_" } are always interpreted as strings by default.
    However, this input is parsed into a boolean with the GitHub actions
    [fromJSON() function:material-open-in-new:]{: target="blank_" } and is then evaluated with
    GitHub's [ternary operator:material-open-in-new:]{: target="blank_" }. This means that if you pass it a value of
    either `'true'` or `'false'` everything will work as intended.



### `with_passed`

- **Required**: No (defaults to `false`)
- **Description**: Whether the output report should include information about passed tests

    Note that regardless of this input's value, the workflow execution logs always include the full test suite
    execution details, which include any information related to passed tests.

!!! note

    [GitHub actions inputs:material-open-in-new:]{: target="blank_" } are always interpreted as strings by default.
    However, this input is parsed into a boolean with the GitHub actions
    [fromJSON() function:material-open-in-new:]{: target="blank_" } and is then evaluated with
    GitHub's [ternary operator:material-open-in-new:]{: target="blank_" }. This means that if you pass it a value of
    either `'true'` or `'false'` everything will work as intended.



### `exit_with_error`

- **Required**: No (defaults to `true`)
- **Description**: Whether the action should exit with an error when a suite is declared as failed.

!!! note

    [GitHub actions inputs:material-open-in-new:]{: target="blank_" } are always interpreted as strings by default.
    However, this input is parsed into a boolean with the GitHub actions
    [fromJSON() function:material-open-in-new:]{: target="blank_" } and is then evaluated with
    GitHub's [ternary operator:material-open-in-new:]{: target="blank_" }. This means that if you pass it a value of
    either `'true'` or `'false'` everything will work as intended.


### `artifact_name`

- **Required**: No (defaults to `execution-results-{test_suite_identifier}`)
- **Description**: Name of the [workflow artifacts:material-open-in-new:]{: target="blank_" } where the execution
  results are stored (see the [results](#results) section below).

!!! note

    Artifact names must be unique within a workflow run. If you run the same test suite more than once in the same
    workflow run (for example, against several servers, or in a matrix job that does not vary the test suite), give
    each invocation a different `artifact_name`, otherwise the artifact upload will fail.


## Outputs

The ogc-cite-runner GitHub Action provides a full report of the test suite results as an output. Additionally, as
mentioned below in the [results](#results) section, it also stores the generated execution reports as a GitHub
artifact, and provides outputs that identify that artifact.


### json_report

This is a JSON document containing the full parsed test suite execution results. You can use it in further GitHub
workflow steps to verify suite execution. As an example of further processing, you can pipe the result to
[jq:material-open-in-new:]{: target="blank_" }, as seen below:

```yaml
- name: "Verify ogc-cite-runner results"
  run: |
  jq '.passed' <<EOF
  ${{ steps.test_cite_runner_github_action.outputs.json_report }}
  EOF
```

!!! tip

    Handling outputs of a GitHub Action that represent JSON data can be a bit tricky. The previous example showcases
    using a [HERE doc:material-open-in-new:]{: target="blank_" }, which has the benefit of preserving whatever
    double/single quotes may be present in the underlying JSON data. We recommend always using this technique to
    process ogc-cite-runner GitHub Action's output


[ogc-cite-runner's own testing workflow:material-open-in-new:]{: target="blank_" } has an additional example of using
the action's output and passing it to another command for further processing.


### artifact_name

Name of the workflow artifact where the execution results are stored. This is either the value of the
[artifact_name](#artifact_name) input or, if that input is not set, `execution-results-{test_suite_identifier}`.


### artifact_id

ID of the workflow artifact where the execution results are stored. It can be used with the
[GitHub REST API for artifacts:material-open-in-new:]{: target="blank_" }, or with the `artifact-ids` input of
[actions/download-artifact:material-open-in-new:]{: target="blank_" }.


### artifact_url

URL for downloading the workflow artifact where the execution results are stored. Downloading from this URL requires
being authenticated with GitHub.


## Usage examples


### Simple

Simple usage, running the `ogcapi-features-1.0` test suite whenever there is a `push`:

```yaml
on:
  push:

jobs:

  perform-cite-testing:
    runs-on: ubuntu-22.04
    steps:

      # other steps which start your OGC implementation and wait for it to become available

      - name: test ogcapi-features compliancy
        uses: OSGeo/ogc-cite-runner@v0.4.0
        with:
          test_suite_identifier: 'ogcapi-features-1.0'
          test_session_arguments: iut=http://host.docker.internal:5001
```


### Provide multiple test suite inputs

In this example we test for compliance with the `ogcapi-tiles-1.0` test suite and provide multiple input parameters.
In order to keep the GitHub workflow file easily readable, inputs are specified by using the YAML `>-` feature mentioned
above, which allows putting them on individual lines.

```yaml
on:
  push:

jobs:

  perform-cite-testing:
    runs-on: ubuntu-22.04
    steps:

      # other steps which start your OGC implementation and wait for it to become available

      - name: test ogcapi-features compliancy
        uses: OSGeo/ogc-cite-runner@v0.4.0
        with:
          test_suite_identifier: 'ogcapi-tiles-1.0'
          test_session_arguments: >-
            iut=http://host.docker.internal:5001
            tilematrixsetdefinitionuri=http://www.opengis.net/def/tilematrixset/OGC/1.0/WebMercatorQuad
            urltemplatefortiles=http://host.docker.internal:5001/collections/lakes/tiles/WebMercatorQuad/{tileMatrix}/{tileRow}/{tileCol}?f=mvt
            tilematrix=0
            mintilerow=0
            maxtilerow=1
            mintilecol=0
            maxtilecol=1
```


### Customize report and exit status

In this example we ask for inclusion of details on both failed and skipped tests in the generated Markdown report. We
also tell ogc-cite-runner to not exit with an error in case the tests fail. This can be used for cases where you don't
want CITE failures to be breaking your CI workflow.


```yaml
on:
  push:

jobs:

  perform-cite-testing:
    runs-on: ubuntu-22.04
    steps:

      # other steps which start your OGC implementation and wait for it to become available

      - name: test ogcapi-features compliancy
        uses: OSGeo/ogc-cite-runner@v0.4.0
        with:
          test_suite_identifier: 'ogcapi-features-1.0'
          test_session_arguments: iut=http://host.docker.internal:5001
          with_failed: "true"
          with_skipped: "true"
          exit_with_error: "false"
```


### Test several suites in parallel

A slightly more complex example, using a matrix to test both `ogcapi-features-1.0`
and `ogcapi-processes-1.0` test suites in parallel:

```yaml
on:
  push:

jobs:

  perform-cite-testing:
    continue-on-error: true
    strategy:
      matrix:
        test-suite:
          - suite-id: ogcapi-features-1.0
            arguments: >-
              iut=http://host.docker.internal:5001
              noofcollections=-1
          - suite-id: ogcapi-processes-1.0
            arguments: >-
              iut=http://host.docker.internal:5001
              noofcollections=-1

    runs-on: ubuntu-22.04
    steps:

      # other steps which start your OGC implementation and wait for it to become available

      - name: test ogcapi-features compliancy
        uses: OSGeo/ogc-cite-runner@v0.4.0
        with:
          test_suite_identifier: ${{ matrix.test-suite.suite-id }}
          test_session_arguments: ${{ matrix.test-suite.arguments }}

```


### Test a service container

When the OGC service being tested runs as a [service container:material-open-in-new:]{: target="blank_" } of the
job, attach the TeamEngine container to the network of the service containers and refer to the service by its name:

```yaml
on:
  push:

jobs:

  perform-cite-testing:
    runs-on: ubuntu-24.04
    services:
      pygeoapi:
        image: geopython/pygeoapi:latest

    steps:
      - name: test ogcapi-features compliancy
        uses: OSGeo/ogc-cite-runner@v0.4.0
        with:
          test_suite_identifier: ogcapi-features-1.0
          test_session_arguments: iut=http://pygeoapi:80
          container_network: ${{ job.services.pygeoapi.network }}
```


## Results

The ogc-cite-runner GitHub action stores both:

- Raw suite results, as output directly by OGC TeamEngine. This is an XML file that uses a schema based on the
  W3C EARL format
- Parsed suite results, in Markdown format.

These results are saved as [workflow artifacts:material-open-in-new:]{: target="blank_" } and are available for
download for further processing. The artifact is named `execution-results-{test_suite_identifier}` by default, which
can be changed with the [artifact_name](#artifact_name) input.

Additionally, ogc-cite-runner also adds the contents of the parsed Markdown file as the job summary, making
them directly visible in the GitHub workflow run overview page:

![github-workflow-job-sumary](assets/github-action-summary.png)

Furthermore, the full suite execution results are also shown in the job logs:

![github-workflow-log](assets/github-action-log-output.png)

!!! note

    The parsed results which are persisted as a Markdown artifact and shown in the job summary respect
    the action parameters:

    - `include_failed_test_details`
    - `include_skipped_test_details`
    - `include_passed_test_details`

    However, the results shown on the job logs always include the full results.

[GitHub REST API for artifacts:material-open-in-new:]: https://docs.github.com/en/rest/actions/artifacts
[actions/download-artifact:material-open-in-new:]: https://github.com/actions/download-artifact
[Dependabot:material-open-in-new:]: https://docs.github.com/en/code-security/dependabot/working-with-dependabot/keeping-your-actions-up-to-date-with-dependabot
[workflow artifacts:material-open-in-new:]: https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/storing-and-sharing-data-from-a-workflow#about-workflow-artifacts
[service container:material-open-in-new:]: https://docs.github.com/en/actions/use-cases-and-examples/using-containerized-services/about-service-containers
[ogccite/teamengine-beta:1.0-SNAPSHOT:material-open-in-new:]: https://hub.docker.com/r/ogccite/teamengine-beta
[ogccite/teamengine-production:1.0-SNAPSHOT:material-open-in-new:]: https://hub.docker.com/r/ogccite/teamengine-production


## Implementation details

!!! note

    The information below is ony relevant if you wish to learn about the internals of the ogc-cite-runner GitHub action.

The GitHub action is implemented as a [composite action:material-open-in-new:]{: target="blank_" } in which the most
relevant steps consist of calling ogc-cite-runner as a standalone CLI application. Brief overview of the execution flow:

1. Create a private working directory under `$RUNNER_TEMP`, unique to this invocation of the action, and copy the
   action's source code into it. Everything the action installs or writes goes into this directory
2. Set up Python and install uv into a private virtual environment
3. Install ogc-cite-runner. Its version is detected from the `.git_archival.txt` file, which GitHub fills in when it
   creates the archive of the action's repository that the runner downloads. This means the version is correct
   regardless of whether the action is referenced by a tag, a branch or a commit SHA
4. Run ogc-cite-runner multiple times

    1. The first execution is where the test suite is actually run. Each `key=value` entry of the
       `test_session_arguments` input is converted into a `--suite-input key value` CLI option. Then, when the
       `teamengine_url` input is provided, the ogc-cite-runner `execute-test-suite` CLI command is invoked.
       Otherwise, the `execute-test-suite-managed` CLI command is invoked instead, which starts a TeamEngine docker
       container for the duration of the test run and removes it afterwards. The container gets a unique name and is
       published on an ephemeral port on `localhost`. In both cases, the command is invoked with the
       `--output-format raw` flag and the raw XML result returned by TeamEngine is stored as `raw-result.xml`.
       TeamEngine credentials are passed via environment variables rather than CLI flags.

    2. The second execution parses the raw result and outputs a full report to the logs.
       ogc-cite-runner's `parse-result` CLI command is invoked with the `--output-format console` flag. Depending on
       the value of the `exit_with_error` action input, the ogc-cite-runner `--exit-with-error/--exit-without-error`
       flag is set accordingly and the exit code of ogc-cite-runner is stored in a variable

        !!! tip

            This step is performed by using a [custom shell:material-open-in-new:]{: target="blank_" } invocation
            which consists of:

            ```yaml
            shell: "bash --noprofile --norc -o pipefail {0}"
            ```

            The only noteworthy change from GitHub's default bash incantation is the omission of the `-e` flag, which
            means [set -e:material-open-in-new:]{: target="blank_" } and has the effect of immediately failing the
            step if one of it's underlying commands exits with a non-zero code.

            The reason why this step does not use `bash -e` is that ogc-cite-runner's GitHub action needs to check the
            exit code of the `ogc-cite-runner parse-result` CLI command (which can be non-zero) and also take into
            account the value of its `exit_with_error` input in order to set the final exit code.

    3. The third execution parses the raw result again and outputs a Markdown report, which is used for the GitHub
       step summary. ogc-cite-runner's `parse-result` CLI command is thus invoked with the `--output-format markdown`
       flag. The contents of the Markdown report are generated in accordance with the values of the
       action's `with_failed`, `with_skipped` and `with_passed` input values.

5. Store both the raw execution result and the generated Markdown report as GitHub job artifacts, making them available
   for download
6. Finally, set the action exit code. This is done by retrieving the exit code that had been stored in 4.2 and using it
   to set the overall action exit code. A notice or warning annotation with the test suite result (as given by the
   `passed` field of the JSON report) is also added, regardless of the value of the `exit_with_error` input.

The action is designed not to have side effects on the job that calls it: it does not modify `PATH` or any
environment variables seen by later steps, it does not write any files outside its private working directory (other
than the job summary and the artifact) and its TeamEngine container does not clash with other containers. This
means it can safely be used more than once in the same job.


[ogc-cite-runner's own testing workflow:material-open-in-new:]: https://github.com/OSGeo/ogc-cite-runner/tree/main/.github/workflows/test-action.yaml
[composite action:material-open-in-new:]: https://docs.github.com/en/actions/sharing-automations/creating-actions/creating-a-composite-action
[custom shell:material-open-in-new:]: https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions#jobsjob_idstepsshell
[docker engine docs:material-open-in-new:]: https://docs.docker.com/reference/cli/docker/container/run/#add-host
[jq:material-open-in-new:]: https://jqlang.org/
[fromJSON() function:material-open-in-new:]: https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/evaluate-expressions-in-workflows-and-actions#fromjson
[GitHub action:material-open-in-new:]: https://docs.github.com/en/actions/sharing-automations/creating-actions/about-custom-actions
[GitHub actions inputs:material-open-in-new:]: https://docs.github.com/en/actions/sharing-automations/creating-actions/metadata-syntax-for-github-actions#inputs
[GitHub marketplace:material-open-in-new:]: https://github.com/marketplace
[HERE doc:material-open-in-new:]: https://linuxize.com/post/bash-heredoc/
[set -e:material-open-in-new:]: https://www.gnu.org/savannah-checkouts/gnu/bash/manual/bash.html#The-Set-Builtin
[ternary operator:material-open-in-new:]: https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/evaluate-expressions-in-workflows-and-actions#operators
