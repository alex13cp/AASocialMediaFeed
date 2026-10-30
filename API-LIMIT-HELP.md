# API limit troubleshooting

The news workflow uses the OpenAI API on Monday, Wednesday, Friday and Sunday. Batch posts are built from verified SQL facts without an AI request.

The old message "API rate or credit limit reached" represents HTTP 429. It does not identify the cause. The updated news.py distinguishes known error codes without logging raw error bodies or API keys.

| New message | Next action |
| --- | --- |
| Credit balance exhausted | Check the API organization's billing balance. Activate eligible credits or add credits if you choose. |
| Project or organization spend limit reached | Review the relevant configured limit; change it only if that spend is intended, or wait for its reset. |
| Organization usage limit reached | Review the approved usage limit and request an increase if needed. |
| Quota or billing limit reached / insufficient_quota | Check billing and project/organization limits. Repeating the request will not fix this. |
| Temporary rate limit / slow_down | Follow the reported Retry-After delay, then retry manually. |
| HTTP 429, limit type unavailable | The specific cause was not supplied in a recognized field; inspect API billing and limits. |

Use the API organization/project associated with the key configured in this kit:

- [API billing](https://platform.openai.com/settings/organization/billing)
- [Organization limits](https://platform.openai.com/settings/organization/limits)
- [Official error guidance](https://developers.openai.com/api/docs/guides/error-codes)
- [Official retry guidance](https://developers.openai.com/api/docs/guides/rate-limits)

Some eligible ChatGPT Pro and Business subscriptions can claim API credits after linking an API organization. Check the [official eligibility and activation guide](https://developers.openai.com/api/docs/guides/chatgpt-api-credits); a subscription alone does not establish that this key's organization has available credits.

## Generate a news pack without the API

Put a verified item in news-inbox.json, then run from the installed kit folder:

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run-daily.ps1 -NoAi
~~~

This mode still creates platform captions, template graphics and the silent video when configured. It reads the supplied item; it does not research new stories. Add fresh items for later news days. Domain, date and previously-used URL checks still apply.

A verified ICF research item published 23 October 2026 was prepared for the 30 October news pack. It is a single-use manual fallback, not a repair to API account limits.

The SDK is now configured with max_retries=0 so one invocation does not silently replay a failed API request. Scheduled task retries, if configured, are separate. No account limits, billing settings, model choice or secret values are changed by this update.
