# AI Invoice Extractor

Desktop application that reads PDF invoices on your computer and extracts structured data into CSV files.

**Invoice documents and extracted data are processed locally on this computer and are not uploaded to external services.**

There is no telemetry, no analytics, and no cloud AI. Text is read with PyMuPDF / pdfplumber (and optional local PaddleOCR). Structured fields are extracted with a local [Ollama](https://ollama.com) model on this machine.

This application does **not** use OpenAI, Azure OpenAI, Google Gemini, Anthropic, cloud OCR, or any external invoice API.

---

## 1. Install Python

1. Install **Python 3.11 or newer** from [python.org](https://www.python.org/downloads/).
2. During setup, check **Add python.exe to PATH**.
3. Confirm the install in Command Prompt or PowerShell:

```powershell
py --version
```

If that fails, try `python --version`. You should see `Python 3.11` or higher. On Windows, the `py` launcher is often the most reliable command.

## 2. Set up a virtual environment

In PowerShell, open the project folder:

```powershell
cd "E:\viktor\Ai Invoice Extractor"
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If Windows blocks the script, run this once, then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install customtkinter pymupdf pdfplumber pydantic pandas httpx pytest pyinstaller
```

If `python` is not recognized after activating the venv, use `.\.venv\Scripts\python.exe` instead.

Optional scanned-PDF OCR (large download; skip if it fails):

```powershell
python -m pip install paddleocr paddlepaddle
```

The complete list is in `requirements.txt`.

## 4. Install Ollama

1. Download Ollama for Windows from [https://ollama.com/download](https://ollama.com/download).
2. Install and finish the setup wizard.

## 5. Pull the local model

```powershell
ollama pull qwen3:8b
```

This stores the model on your computer. Nothing is sent to OpenAI or other cloud APIs.

## 6. Start Ollama

Ollama usually runs in the background after install. If needed:

```powershell
ollama serve
```

Default address: `http://localhost:11434`

## 7. Run the application

**Windows GUI (recommended):**

```powershell
python -m invoice_ai.app
```

or:

```powershell
python run.py
```

**Terminal / batch mode:**

```powershell
python -m invoice_ai.app --cli --input "C:\Invoices" --output "C:\Invoices\Output"
```

## 8. Select the invoice folder

In the GUI:

1. Click **Browse** next to Invoice Folder and choose the folder of PDF invoices.
2. Optionally change the Output Folder.
3. Click **PROCESS INVOICES**.

The Process button is disabled while work is running so the window does not freeze. Invoices are processed one at a time.

## 9. Find the generated CSV files

After a successful run, open the output folder (or click **Open Output Folder**):

- `invoices.csv` — one row per invoice
- `invoice_line_items.csv` — one row per line item
- `review_required.csv` — invoices that need a person to check them

Copy `settings.example.json` to `settings.json` if you want to change the Ollama URL, model, validation tolerance, OCR, or default folders.

## 10. Troubleshooting

| Problem | What to try |
| --- | --- |
| `python` is not recognized | Reinstall Python and enable **Add to PATH**, or use `py` / `.\.venv\Scripts\python.exe`. |
| No PDFs found | Confirm the folder path and that files end with `.pdf`. |
| Cannot reach Ollama | Run `ollama serve` and `ollama pull qwen3:8b`. Keep the URL as `http://localhost:11434`. |
| Invoice marked REVIEW | Totals did not match, or a field was missing. Open `review_required.csv` and check the original PDF. |
| Invoice marked ERROR | Open `logs/application.log`. One bad file does not stop the rest of the batch. |
| Scanned PDF / no text | Install PaddleOCR locally, or keep `ocr_enabled` true in `settings.json`. Digital PDFs do not need OCR. |
| Encrypted PDF | Remove the password or export an unlocked copy. |
| GUI looks frozen | Processing runs in a background thread. Watch the log box and progress bar. |

Logs are written to `logs/application.log` (timestamp, filename, stage, error).

---

## Configuration

Copy `settings.example.json` to `settings.json` in the project root. You can set:

- `ollama_url` (default `http://localhost:11434`)
- `ollama_model` (default `qwen3:8b`)
- `validation_tolerance` (default `0.01`)
- `ocr_enabled`
- `output_directory` / `input_directory`

Environment variables (optional): `INVOICE_AI_OLLAMA_URL`, `INVOICE_AI_OLLAMA_MODEL`, `INVOICE_AI_VALIDATION_TOLERANCE`, `INVOICE_AI_OCR_ENABLED`, `INVOICE_AI_OUTPUT_DIRECTORY`.

## Privacy

Invoice documents and extracted data are processed locally on this computer and are not uploaded to external services.

Do not add telemetry. This project has none.

## Tests

From the project root, with the virtual environment activated:

```powershell
python -m pytest -v
```

Tests use mock invoice text and a fake LLM client. You do not need Ollama running to run the test suite.

## Build a Windows .exe

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm invoice_extractor.spec
```

The app folder will be in `dist\AI Invoice Extractor\`. Keep that whole folder together. Ollama must still be installed on the PC that runs the EXE.

PaddleOCR is not bundled in the EXE by default (it is very large). Scanned-PDF OCR works when you run from Python with PaddleOCR installed.
