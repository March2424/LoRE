# Celeste EN→ZH Offline Demo Package

This package is built from Steam build `17282758`. Once extracted, you can explore the full LoRE workbench demo locally without installing *Celeste* or configuring model API keys.

## Launch

Run inside `agentdesign/` of the LoRE repository after installing dependencies and building the frontend as described in the main README (replace the script path below with your actual path):

```powershell
.\.venv\Scripts\python.exe "D:\path\to\celeste-offline-demo\start_demo.py"
```

On macOS and Linux, run `.venv/bin/python /path/to/celeste-offline-demo/start_demo.py`, then open the [Local Workbench](http://127.0.0.1:8766/). Pass `--port 8767` if port `8766` is busy. Each launch uses an isolated database copy so the pending review item can be demonstrated repeatedly.

## Walkthrough

1. View the project's 533 source occurrences, 3 deliverable translations, and 1 pending review item in the workbench.
2. Search `Badeline`, `Strawberries`, or `Celestial Resort Hotel` under **Graph & Memory** to inspect quote-anchored graph relations.
3. Open the pending review queue, edit `Clear` from `清除` to `通关` and approve it, then return to Export to download the CSV containing 4 approved translations.

## Package Contents

- `workbench.sqlite`: Demo project, source graph, pre-populated jobs, and approved memory.
- `celeste-en-zh.csv`: Four-column English source CSV (`id,source_text,text_type,context`); `references.jsonl` contains the official Simplified Chinese references keyed by ID.
- `manifest.json`: Game build version, source file hashes, and statistics; `acceptance.json` records deterministic offline fixture checks.

Pre-populated graph links, drafts, and review receipts reproduce the interactive demo flow. Real model evaluation uses the English CSV and isolated reference files.
