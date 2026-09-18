# Recovering inconsistent service decisions

The running application logged repeated `choice_not_maximal` rejections. One answer contradicted its own probability distribution, and retrying its entire batch still caused the whole passage to fail. This is a provider inconsistency: the official [Choice documentation](https://docs.typesafe.ai/primitives/choice) defines the selected choice as the highest-probability option. Strict wire validation remains in place.

The adapter now retains valid answers and retries only invalid or missing questions with the original state and question definitions. The existing two-attempt limit also covers transient service retries. If a question remains invalid, the adapter records its fixed reason code in an internal unavailable map. It does not trust the inconsistent label or silently replace it with the probability maximum. Provider-supplied unavailable metadata cannot bypass validation.

Analysis assembly verifies that every requested question is either valid or explicitly unavailable. Unavailable judgments have `type: unavailable`, `choice: unknown`, confidence zero, and an empty probability map: they are local absence records, not fabricated model distributions. A missing primary memory decision makes that clause's automatic count unavailable. Other clauses remain available; the interface withholds the full average and labels the remaining maximum Highest assessed. Optional missing checks preserve proposed group counts with reduced confidence and review status.

Valid response envelopes report countable token usage even when an individual answer fails. Both attempts' reported usage is summed. If an envelope or token field is untrustworthy or missing, total usage and the corresponding cost estimate remain unavailable. Malformed envelopes, failed authentication, timeouts, and connection failures still return errors.

Verification on 17 September 2026:

- 189 backend tests and 97 frontend tests passed; the production interface built successfully.
- Full HTTP-route tests injected the same contradiction in a primary memory answer and an optional coordination answer, including repeated failure. Valid clauses survived, unresolved records stayed explicit, and missing memory counts were not guessed. A successful retry restored the complete result.
- Three live analyses—osmosis, a familiar plant explanation, and a ten-clause instruction sequence—completed with no unavailable decisions. These live calls did not happen to trigger retries; the deterministic injected-failure tests exercised recovery.
- Prior semantic estimates and their limitations are unchanged. This repairs service reliability, not the experimental model's accuracy.
