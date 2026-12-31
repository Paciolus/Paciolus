# Parser Runbook: CSV

## Overview
The CSV parser handles comma-separated value files uploaded for trial balance ingestion and testing tool data imports. It supports automatic delimiter detection (comma, semicolon, pipe), multiple encodings (UTF-8, Windows-1252, Latin-1), and header row detection via the shared column detector module.

## Common Errors

| Error | HTTP Code | Cause | Resolution |
|-------|-----------|-------|------------|
| `UnicodeDecodeError: invalid start byte` | 422 | File carries a UTF-16 or UTF-32 byte order mark but is damaged. Without a mark the cascade is UTF-8 -> Windows-1252 -> Latin-1, which reads any bytes | Ask the user to re-save the file as UTF-8. Check if the file contains non-Latin characters requiring a broader encoding. |
| `EmptyDataError: no columns to parse` | 422 | Uploaded file is empty or contains only whitespace/blank lines | Verify the file has actual data rows. Check for BOM-only files or files with only header rows. |
| `ParserError: Error tokenizing data` | 422 | Inconsistent number of delimiters across rows, or wrong delimiter detected | Check if the file uses a non-standard delimiter. Verify rows have consistent column counts. An empty extra field at the end of a row (a trailing comma) is ignored. A row with more filled fields than the header is refused with its line number. |
| `File too large` | 413 | File exceeds the global body size limit | Check the `MAX_BODY_SIZE` middleware setting. The user needs to split the file or reduce row count. |
| `Column detection failed` | 422 | The column detector could not identify required columns (e.g., account number, balance) with sufficient confidence | Verify the file has recognizable column headers. Check `column_detector.py` confidence threshold (default 0.8). |

## Metrics to Watch
- `paciolus_parse_total{format="csv",stage="parse"}` -- successful parses
- `paciolus_parse_errors_total{format="csv"}` -- error count
- `paciolus_parse_duration_seconds{format="csv"}` -- parse latency
- `paciolus_active_parses{format="csv"}` -- concurrent operations

## Alert Thresholds
From `guards/parser_alerts.toml`:
- Error rate: 5%
- P95 latency: 2s
- Max concurrent: 50

## Rollback Procedure
CSV has no runtime disable switch. `is_format_enabled` (`backend/shared/file_formats.py`) treats any format without a `FORMAT_*_ENABLED` flag as enabled, so disabling CSV takes a reviewed code change and deployment.
1. Investigate root cause and decide whether a parser fix or a reviewed change that removes the format is needed
2. Deploy the reviewed change
3. Verify `GET /upload/capabilities` and the rejection of a representative upload

## Escalation
- **P3**: Error rate >5% but <10% -- monitor, investigate. Check if a batch of malformed files is being uploaded by a single user or integration.
- **P2**: Error rate >10% or latency >4s -- page on-call. Check for encoding library regressions or pandas version issues.
- **P1**: Active parses stuck >0, service degradation -- immediate response. Kill stuck threads, check for infinite loops in delimiter detection.
