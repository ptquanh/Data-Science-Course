# System validation

## Interruption and recovery

We exercised the production acquisition code on a local Windows filesystem with Python 3.13 and ecCodes 2.50.1. Fixture transport replayed captured ADS and NOAA responses. The CAMS fixture contained 16 GRIB messages from four gas variables. The NOAA fixture included one index and three byte ranges for PM2.5, PM10 and aerosol optical depth. Each outcome was compared with an uninterrupted run using the same input snapshot, a canonical hash of the decoded scientific rows, and a hash of the per-payload SHA-256 manifest.

All 22 scenario variants reproduced the uninterrupted logical and byte digests. The suite comprised 13 CAMS scenarios and nine NOAA scenarios, including 18 recovery cases and four concurrency or completed-run controls. Tests covered process termination, a transport exception, interruption before and after promotion, cached payload loss or corruption, two processes contending for the same task, and idempotent re-execution. Additional tests rejected incomplete, duplicate and wrong-variable CAMS GRIB content and a mismatched NOAA ETag. The local CAMS POST ambiguity was resolved only after attaching a fixture job with matching provider metadata. The lock permitted one effective writer per scope. Recovery after promotion used the verified local payload. NOAA recovery retransmitted only an unresolved or invalid field and retained verified fields.

Body retransmission in the fixture suite was quantified separately from additional bytes consumed by invalid responses. The CAMS scenarios produced seven repeated transfer attempts and 66,367 repeated payload bytes. NOAA produced five repeated transfer attempts and 2,175,397 repeated payload bytes. These counts apply to the specific injected faults and static fixtures. They do not estimate service availability or link overhead.

## Bounded provider validation

A retrospective provider run acquired all forecast leads from 12 through 72 hours for one December 2026 initialization, with 61 native hourly CAMS fields and 21 native three-hour NOAA fields. The 21 common forecast times all paired with CMT8 observations. Cached replay with networking disabled reproduced both digests and required zero retransmission. Daily OpenAQ receipts were retained at object resolution, and no observation-level first-seen time was inferred. Process failures were injected only in the fixture tests. No experiment here establishes resilience to power loss, long-term availability, or prospective forecasting performance.
