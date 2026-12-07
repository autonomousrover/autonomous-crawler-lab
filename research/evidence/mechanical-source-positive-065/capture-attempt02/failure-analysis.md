# Stage 065 capture attempt 02 failure

The workflow stopped at the history gate. The first unauthenticated list GET returned HTTP 403. The receipt records one denied observation at 13:12:14.993100 UTC, zero parsed pages and zero observed run IDs. An HTTP failure never qualifies for waiting on an empty listing. Inputs, install, execution and resource admission were never reached. There is no stage artifact or screenshot. Native stage 065 was not executed again.

I verified the retained 2405-byte summary ZIP SHA-256 `8c9936b1e4608b33be984dd44dcc363c158b1ac0ac19150a613e761dd6eb51f1`. Run 47827973903 used marker `2ad8d4e4b58d229b2bf2836f42f4034b0dd72159`. The receipt contains neither diagnostic response headers nor a provider error body. The reason for the 403 remains unknown. GitHub documents more than one 403 path. The evidence does not establish rate limiting or any Chromium, native or resource failure. [GitHub REST troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api) · [REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)

The original attempt 01 and attempt 02 requests and results remain immutable. No retry, new registration or hosted run was started.
