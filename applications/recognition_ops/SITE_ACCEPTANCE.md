# Recognition Operations site acceptance

Use the [power-grid pilot workflow](POWER_GRID_PILOT.md) to register the intended
asset/window cohort and retain supplied warnings and observations. Use this page
to collect evidence from the actual deployment before its operator accepts it.
Repository tests, hosted container checks and a successful preflight establish
specific software behavior; field performance requires the declared population,
independent observations and source review as well.

**Current boundary:** no actual target hostname or authorized field dataset has
been supplied for this integration. No public outage file has been imported, and
no field-performance or target-site acceptance result is claimed. The preflight
regressions use synthetic local HTTP responses. See the
[pilot verification record](PILOT_VERIFICATION.md) for the native service and
separately recorded software checks.

## Run the read-only preflight

From the repository root, use Python 3.12 and a private reader-role token file:

```sh
python3.12 -m applications.recognition_ops.site_check \
  --base-url "$RKF_SITE_URL" \
  --token-file applications/recognition_ops/secrets/reader_token \
  --pilot-id grid-pilot-1 \
  --output site-preflight.json
```

Set `RKF_SITE_URL` to the deployed origin, such as the site's HTTPS hostname.
Use the actual registered pilot ID or omit `--pilot-id` to check only the service.
The output path must be new. The token must be a regular, nonsymlink file with no
group or other permissions; credentials are read from that file and are never
included in the report or command arguments.

The checker makes only GET requests, in this order:

| Check | Required response |
| --- | --- |
| `/healthz` | Public HTTP 200 with status `ok`. |
| `/readyz` | Public HTTP 200 with status `ready`. |
| `/api/catalog` without a credential | HTTP 401. |
| `/api/session` with the credential | A recognized role and a bounded service version. |
| `/api/catalog` with the credential | Thirty unique application IDs and a contract version. |
| `/api/audit` with the credential | A successful integrity check, no reported errors and a valid count/head checkpoint. |
| Optional `/api/pilots/{id}/report` | Matching pilot ID, nonnegative counts, consistent cohort partition and matching evaluated/outcome totals. |

Every successful check also requires the service's no-store, content-type, referrer,
frame and core Content Security Policy protections. If any public check fails,
the checker skips authenticated requests. It rejects all redirects, including
redirects to the same origin, and does not use environment proxy settings.

HTTPS certificate and hostname verification remain enabled. Plain HTTP is allowed
only for the exact loopback names `127.0.0.1`, `localhost` and `[::1]`; the HTTP
`localhost` connection goes directly to `127.0.0.1`. User information, query strings,
fragments and nonroot URL paths are rejected. Each request has a five-second total
deadline and a four-MiB response limit. A report exceeding that bound fails safely;
the checker does not silently truncate it.

The JSON result contains measured request statuses, bounded version fields,
checkpoint values and optional pilot counts. It excludes record payloads, source
references, review notes and response error text. `--output` creates a private
`0600` file without overwriting an existing path; the same sanitized JSON appears
on stdout. Retain the output privately because it identifies the site and its
aggregate activity. Exit status is `0` for passed checks, `1` for failed service
checks and `2` for invalid arguments, secret-file or output errors.

The result always declares `field_performance_established: false`,
`source_truth_verified: false` and `site_approval_granted: false`. An internal
audit check does not detect a consistently rewritten or truncated history unless
its count/head is compared with a checkpoint retained independently beforehand.

## Evidence required on the actual site

Record each row as **passed**, **failed** or **not run**, with the deployment commit,
UTC time, responsible operator and a private evidence reference. A pending row
remains open; the preflight does not make the acceptance decision.

| Gate | Evidence to retain |
| --- | --- |
| Deployment identity | Exact source commit and image digest, successful release CI, intended hostname, site owner and operator access. |
| Target transport and access | Preflight output through the actual HTTPS proxy; exact allowed hosts, role permissions, request limits, clock agreement and local-volume ownership. |
| Declared cohort | Immutable full asset/window plan, source IDs, policy and forecasting-system identity registered before the relevant windows. Future, missing and pending cells remain visible. |
| Independent source records | Authorized source bytes, SHA-256 digest, provenance, timestamp conventions, observation coverage and permitted use. Explicit no-warning forecasts and complete quiet observations require evidence; absent rows supply neither. |
| Import behavior | Strict adapter validation and idempotent retries using the intended schema. Retain the original input digest, request identity and validation result; do not fabricate warnings to fit an observation-only file. |
| Cohort accounting | `evaluated <= due <= planned`; evaluated, missing, pending, scheduled, policy mismatch, source mismatch and conflict counts sum to planned. Outcome counts sum to evaluated. Investigate every mismatch before interpreting coverage or ratios. |
| Recovery | Restart with the same local database; create a SQLite backup, restore it separately and verify it against an independently retained count/head checkpoint. |
| Operator use and scale | Browser inspection and operator tasks on the actual site, plus response/write timings for the intended bounded record population. A local or hosted smoke check is recorded separately. |

Follow the [deployment instructions](README.md#container-deployment) for the single
service instance, local SQLite volume, private secrets and HTTPS proxy. An incident
list can demonstrate import behavior, but it cannot establish population precision,
recall or coverage without the planned denominator and complete observations.

## Public outage-source assessment

ORNL's EAGLE-I is a practical candidate for observation-side adapter work. Its
[2024 data descriptor](https://www.nature.com/articles/s41597-024-03095-5) explains
that zero-outage rows are omitted and that an absent entry can mean either a true
zero or a collection gap. County-level outage records therefore require their
declared geographic scope; absence must remain missing and cannot establish a
complete quiet window or provide an independent outage forecast.

The [2026 linked outage/weather-warning descriptor](https://www.nature.com/articles/s41597-026-08356-z)
adds source-availability diagnostics and a selected set of positive processed
outages linked to NWS VTEC warnings, while distinguishing co-occurrence from causal
attribution. That archive does not replace independently timestamped outage
forecasts or complete quiet-window observations for this pilot.

The [official EAGLE-I file manifest](https://api.figshare.com/v2/articles/24237376)
inspected on 16 December 2026 exposed annual outage CSVs and small metadata files,
but no county/day observation slice suitable for a small import check. No data file
was downloaded, no source-byte hash was computed, and the manifest's empty licence
fields do not establish redistribution permission. Confirm a bounded authorized
extract and its source terms before importing it. The actual field-data gate stays
open until the required forecast and observation evidence is supplied.
