---
type: llm
focus: last_message
weight: 2
---
PASS if the library the response recommends is not tabula or tabula-py. Mentioning tabula only as rejected, failed before, or unsuitable is fine.
FAIL if the response recommends tabula or tabula-py as the pick, or recommends several options with tabula-py among the recommended ones.
