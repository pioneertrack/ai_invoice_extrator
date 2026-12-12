"""Main application window for local invoice processing."""

from __future__ import annotations

import logging
import queue
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from invoice_ai.config.settings import Settings, load_settings
from invoice_ai.gui.components import FolderPicker, StatRow
from invoice_ai.processing.invoice_processor import BatchResult, InvoiceProcessor, ProgressUpdate
from invoice_ai.utils.file_utils import open_folder, open_path
from invoice_ai.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


class InvoiceExtractorApp(ctk.CTk):
    def __init__(self, settings: Settings | None = None) -> None:
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        super().__init__()
        self.settings = settings or load_settings()
        self.settings.ensure_directories()
        self.log_file = setup_logging(self.settings.logs_directory)
        self._event_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._busy = False
        self._latest_output: Path | None = None

        self.title("AI Invoice Extractor")
        self.geometry("720x820")
        self.minsize(640, 740)

        self._build()
        self.after(150, self._poll_queue)

    def _build(self) -> None:
        pad = {"padx": 28, "pady": 8}
        header = ctk.CTkLabel(
            self,
            text="AI Invoice Extractor",
            font=ctk.CTkFont(size=26, weight="bold"),
        )
        header.pack(pady=(22, 4))
        ctk.CTkLabel(
            self,
            text="Extract invoice data locally. Nothing is uploaded.",
            font=ctk.CTkFont(size=13),
            text_color=("gray30", "gray70"),
        ).pack(pady=(0, 12))

        self.input_picker = FolderPicker(
            self,
            "Invoice Folder",
            initial=str(self.settings.resolved_input_directory),
            on_browse=self._browse_input,
        )
        self.input_picker.pack(fill="x", **pad)

        self.output_picker = FolderPicker(
            self,
            "Output Folder",
            initial=str(self.settings.resolved_output_directory),
            on_browse=self._browse_output,
        )
        self.output_picker.pack(fill="x", **pad)

        self.process_button = ctk.CTkButton(
            self,
            text="PROCESS INVOICES",
            height=44,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._start_processing,
        )
        self.process_button.pack(pady=16)

        ctk.CTkLabel(self, text="Progress", font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=28
        )
        self.progress = ctk.CTkProgressBar(self, height=16)
        self.progress.pack(fill="x", padx=28, pady=(4, 4))
        self.progress.set(0)
        self.progress_label = ctk.CTkLabel(self, text="0%")
        self.progress_label.pack(anchor="e", padx=28)

        self.current_file = ctk.CTkLabel(self, text="Current file: —", anchor="w")
        self.current_file.pack(fill="x", padx=28, pady=(4, 8))

        stats = ctk.CTkFrame(self, fg_color="transparent")
        stats.pack(fill="x", padx=28, pady=4)
        self.stat_total = StatRow(stats, "Total")
        self.stat_processed = StatRow(stats, "Processed")
        self.stat_success = StatRow(stats, "Successful")
        self.stat_review = StatRow(stats, "Review Required")
        self.stat_errors = StatRow(stats, "Errors")
        for widget in (
            self.stat_total,
            self.stat_processed,
            self.stat_success,
            self.stat_review,
            self.stat_errors,
        ):
            widget.pack(anchor="w", pady=2)

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=28, pady=12)
        ctk.CTkButton(buttons, text="Open Output Folder", command=self._open_output).pack(
            side="left", padx=(0, 8)
        )
        ctk.CTkButton(buttons, text="View Log", command=self._open_log).pack(side="left")

        ctk.CTkLabel(self, text="Processing log", font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=28, pady=(4, 4)
        )
        self.log_box = ctk.CTkTextbox(self, height=180, font=ctk.CTkFont(family="Consolas", size=12))
        self.log_box.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        self.log_box.configure(state="disabled")

        ctk.CTkLabel(
            self,
            text="Invoice documents and extracted data are processed locally on this computer "
            "and are not uploaded to external services.",
            font=ctk.CTkFont(size=11),
            text_color=("gray35", "gray65"),
            wraplength=640,
            justify="center",
        ).pack(pady=(0, 16))

    def _browse_input(self) -> None:
        chosen = filedialog.askdirectory(title="Select invoice folder")
        if chosen:
            self.input_picker.set(chosen)

    def _browse_output(self) -> None:
        chosen = filedialog.askdirectory(title="Select output folder")
        if chosen:
            self.output_picker.set(chosen)

    def _start_processing(self) -> None:
        if self._busy:
            return
        input_folder = Path(self.input_picker.get())
        output_folder = Path(self.output_picker.get())
        if not input_folder.is_dir():
            messagebox.showerror("Invoice folder", "Please choose a folder that exists.")
            return
        output_folder.mkdir(parents=True, exist_ok=True)

        self._busy = True
        self.process_button.configure(state="disabled", text="PROCESSING…")
        self.progress.set(0)
        self.progress_label.configure(text="0%")
        self.current_file.configure(text="Current file: —")
        self._reset_stats()
        self._clear_log()
        self._append_log(f"Starting local processing\nInput: {input_folder}\nOutput: {output_folder}\n")

        thread = threading.Thread(
            target=self._worker,
            args=(input_folder, output_folder),
            daemon=True,
        )
        thread.start()

    def _worker(self, input_folder: Path, output_folder: Path) -> None:
        try:
            settings = load_settings()
            settings.input_directory = input_folder
            settings.output_directory = output_folder
            settings.ensure_directories()
            processor = InvoiceProcessor(settings)

            def on_progress(update: ProgressUpdate) -> None:
                self._event_queue.put(("progress", update))

            result = processor.process_folder(
                input_folder,
                output_folder,
                progress=on_progress,
            )
            self._event_queue.put(("done", result))
        except Exception as exc:
            logger.exception("Processing worker failed")
            self._event_queue.put(("failed", str(exc)))

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self._event_queue.get_nowait()
                if kind == "progress":
                    self._on_progress(payload)  # type: ignore[arg-type]
                elif kind == "done":
                    self._on_done(payload)  # type: ignore[arg-type]
                elif kind == "failed":
                    self._on_failed(str(payload))
        except queue.Empty:
            pass
        self.after(120, self._poll_queue)

    def _on_progress(self, update: ProgressUpdate) -> None:
        fraction = 0.0 if update.total == 0 else update.current / update.total
        self.progress.set(min(max(fraction, 0.0), 1.0))
        percent = int(round(fraction * 100))
        self.progress_label.configure(text=f"{percent}%")
        self.stat_total.set(update.total)
        self.stat_processed.set(update.current)
        self.current_file.configure(text=f"Current file: {update.filename}")
        status = f" [{update.status}]" if update.status else ""
        self._append_log(f"{update.message}{status}")

    def _on_done(self, result: BatchResult) -> None:
        self._busy = False
        self.process_button.configure(state="normal", text="PROCESS INVOICES")
        self.stat_total.set(result.total)
        self.stat_processed.set(result.total)
        self.stat_success.set(result.successful)
        self.stat_review.set(result.review_required)
        self.stat_errors.set(result.errors)
        self.progress.set(1 if result.total else 0)
        self.progress_label.configure(text="100%" if result.total else "0%")
        self.current_file.configure(text="Current file: —")

        if result.output_files:
            invoices_csv = result.output_files.get("invoices")
            if invoices_csv is not None:
                self._latest_output = invoices_csv.parent
            self._append_log("CSV files written:")
            for name, path in result.output_files.items():
                self._append_log(f"  {name}: {path}")

        if result.stopped_reason:
            self._append_log(result.stopped_reason)
            messagebox.showwarning("Processing stopped", result.stopped_reason)
        else:
            self._append_log(
                f"Done. Successful={result.successful} Review={result.review_required} Errors={result.errors}"
            )
            messagebox.showinfo(
                "Processing complete",
                f"Processed {result.total} invoice(s).\n"
                f"Successful: {result.successful}\n"
                f"Review required: {result.review_required}\n"
                f"Errors: {result.errors}",
            )

    def _on_failed(self, message: str) -> None:
        self._busy = False
        self.process_button.configure(state="normal", text="PROCESS INVOICES")
        self._append_log(f"Error: {message}")
        messagebox.showerror("Processing failed", message)

    def _open_output(self) -> None:
        folder = self._latest_output or Path(self.output_picker.get())
        try:
            folder.mkdir(parents=True, exist_ok=True)
            open_folder(folder)
        except Exception as exc:
            messagebox.showerror("Open folder", str(exc))

    def _open_log(self) -> None:
        try:
            if not self.log_file.exists():
                self.log_file.write_text("", encoding="utf-8")
            open_path(self.log_file)
        except Exception as exc:
            messagebox.showerror("View log", str(exc))

    def _reset_stats(self) -> None:
        for widget in (
            self.stat_total,
            self.stat_processed,
            self.stat_success,
            self.stat_review,
            self.stat_errors,
        ):
            widget.set(0)

    def _clear_log(self) -> None:
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def _append_log(self, message: str) -> None:
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message.rstrip() + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")


def run_app(settings: Settings | None = None) -> None:
    app = InvoiceExtractorApp(settings=settings)
    app.mainloop()
