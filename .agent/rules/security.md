# Paciolus Security Rules

## Data-Handling Policy (MANDATORY)

**Process uploaded source files in memory. Persist only the records and temporary artifacts described in
[`docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md`](../../docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md).
Anything outside that inventory needs the CEO's decision before it is stored.**

### Rules

1. **Uploaded source files stay in memory**
   - Read uploaded CSV/Excel/other files from the request bytes (`io.BytesIO`)
   - Never write an uploaded file, or DataFrames built from it, to disk or to file storage
   - Never use `tempfile` for uploaded data (`backend/shared/xlsx_in_memory.py` blocks openpyxl's temp files)

2. **Persistence is limited to the documented inventory**
   - The tables, stores and retention periods in `DATA_HANDLING_ARCHITECTURE.md` §2 are the complete list
   - A new table or column holding amounts or account identifiers must be added to that document;
     `backend/tests/test_zero_storage_disclosure.py` fails the build if it is missing
   - Shared report files (Cloudflare R2) and database backups are part of that inventory, with their retention

3. **Logs and error reports carry no values from uploads**
   - Application logs carry counts and exception type names, not values from the file
   - Sentry events have request bodies, local variables, exception messages and breadcrumbs removed

4. **Memory Management**
   - Clear BytesIO buffers after processing
   - Use context managers for all stream operations
   - Implement explicit garbage collection for large datasets

5. **Prohibited Patterns** (with uploaded data)
   ```python
   df.to_csv("file.csv")
   with open("data.csv", "w") as f:
   tempfile.NamedTemporaryFile()
   shutil.copy(uploaded_file, destination)
   ```

6. **Required Patterns**
   ```python
   df = pd.read_csv(io.BytesIO(uploaded_bytes))
   # Process in memory, return results, save only the documented summary records
   ```

## Rationale

Fractional CFOs handle sensitive client financial data. Not keeping uploads means uploaded files are not at
rest to leak. It does not mean there is nothing to protect: the summaries, engagement entries, shared reports
and backups the policy permits are client financial content and are protected as described in the Security Policy.
