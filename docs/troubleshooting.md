# Troubleshooting

Start with the [setup guide](setup.md) and `http://127.0.0.1:8765/api/health`. Do not include keys or real student text in a public report. The [API reference](api.md#errors) lists sanitized machine-readable error codes.

## The app will not start or the page is missing

**Missing Python package or English parser:** install `requirements.lock` using the same Python environment used to launch `run.py`. The lock file includes `en_core_web_sm`; installing only `spacy` is insufficient. Restart the server after installation. Use Python 3.12 when a newer interpreter lacks a compatible dependency wheel.

**`frontend_missing`:** build the frontend from `web` with `npm ci` and `npm run build`. Built assets are intentionally absent from Git. Restart the server and reload the page.

**Port 8765 is occupied:** the launcher recognizes an existing Passage server and opens it. If it is an older instance, stop it in its original terminal before restarting. Do not indiscriminately terminate every Python process. For an intentional second development instance, use the loopback command in the [developer guide](development.md#run-locally).

**Old behavior after editing:** backend changes require a restart. Frontend changes require a new build and page reload. `Setup.command` does not rebuild an existing `web/dist/index.html`. Ensure you are looking at the intended local server, not a different port or an old tab.

## The key appears configured but analysis fails

`key_configured: true` means only that a nonempty server value exists. A placeholder or invalid key also passes that check. Set the real key privately, verify [configuration precedence](setup.md#configure-the-api-key-privately), and restart. An old process environment or legacy config file can take precedence over the repository `.env`.

The app uses TypeSafe's Jev API, not a browser session from the provider console. Authentication, account access, rate limits, and billing are controlled by the provider. Check that the dashboard corresponds to the account or organization owning the key. The app cannot establish that service is free from a blank or delayed dashboard.

The browser sends its request to localhost; outbound Jev requests are made by the Python server, so they do not appear as direct browser requests to TypeSafe. **More → Analysis details** exposes validated request usage when available. Do not enable header or raw-provider logging to investigate credentials.

## The service returns an invalid or incomplete decision

The adapter validates the model, answer type, allowed options, probabilities, confidence, and response envelope. Inside a trustworthy envelope, valid answers are retained and unresolved answers receive one bounded retry. Malformed envelopes, authentication failures, or persistent transport failures can still fail an analysis; missing individual decisions remain explicit rather than being fabricated.

Try one deliberate retry after checking provider status and configuration. If a short synthetic case repeatedly fails, report its prompt version, sanitized error code, and nonprivate reproduction. Do not keep submitting a long passage in a loop: each attempt may consume provider tokens. The app does not silently substitute a different model or hardcoded sample result.

## Scores are gray, provisional, or unavailable

These states mean different things:

| Display | Meaning | Next step |
|---|---|---|
| Provisional Jev estimates / Low confidence | Usable primary Jev groups exist, but supplementary relationship accounting is unresolved | Review the groups and unresolved relationships; the count may change either way |
| Gray reading step | The relevant primary grouping could not be assessed | Inspect missing decisions and coverage; do not interpret it as easy or zero-load text |
| Average unavailable, Highest assessed present | At least one primary step is unavailable; other steps have counts | Treat the maximum as partial coverage, not the true passage peak |
| Needs review | Evidence, coverage, or current grouping assumptions do not justify a clear result | Inspect the flagged assumptions before making a teaching decision |

An incomplete supplementary audit must not hide a valid primary estimate. If the osmosis example again produces all dashes despite valid primary Jev groups, check that the frontend includes `relational-provisional-counts-v2`. See [the regression record](provisional-estimates.md).

An API integration must not use `reading_trace.assessable` alone as its score gate: that flag describes strict complete accounting, while the UI supports provisional estimates from usable primary groups. Final average and peak are computed by the frontend; they are not numeric fields returned by the backend.

## Connections or counts seem wrong

A repeated phrase does not prove the same referent. A line should connect specific source occurrences only after semantic classification and a separate source confirmation. Missing lines can indicate absent proposals, unknown decisions, or rejected evidence; they do not prove no relationship exists.

A displayed connection does not always add a slot. If its binding is already represented by an active group, counting it again would duplicate demand. An independently needed relationship can add an accepted extra unit. Inspect **Words & connections** and the selected slot before merging or splitting groups. The [architecture guide](architecture.md) explains the distinction.

The selected grade supplies general reading expectations, not knowledge of the topic. Enter demonstrated subject knowledge and the actual teaching goal. Familiar words can express an unfamiliar relationship; a newly explained fact is not automatically a learned chunk. Conversely, a familiar action can be split too finely. Recheck actual learner understanding independently, and retain a synthetic reproduction when reporting a semantic error.

## A dense or long passage fails

The passage limit is 6,000 characters. There is no separate 100-candidate occurrence cap: questions are batched. Nonetheless, a single required context that cannot fit the provider request limit is rejected, and very dense passages can hit the analysis deadline. Split at meaningful instructional boundaries and provide prior knowledge explicitly. A shorter section changes the available context, so do not compare its result as if it were the same task.

At most two analyses run locally and share four upstream requests at a time. The analysis deadline is five minutes, with a short HTTP cleanup allowance. Cancel unneeded requests instead of opening many parallel checks. Cancellation stops local pending work but cannot guarantee that a provider has not already processed or billed a request.

## Cost or confidence looks misleading

The cost shown is a list-price estimate from provider-reported usage, not a charge read from your account. The rate is defined in `backend/jev.py` and is not fetched dynamically. Missing usage stays unavailable. Use the provider's account records for actual billing.

Low or Moderate confidence is an unvalidated review rule, not a percentage probability of a student's overload. Passing tests, a successful API call, and visually plausible highlights do not establish cognitive accuracy. See [research and use](research-and-use.md) for a practical evaluation procedure.
