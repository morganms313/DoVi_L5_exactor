#!/usr/bin/env python3
"""
DoVi Level 5 Extractor — macOS GUI
Wraps dovi_level5_extractor.process() with a simple tkinter interface.
"""

import threading
import tkinter as tk
from tkinter import filedialog, ttk

from dovi_level5_extractor import parse_edit_rate, process

PADDING = {"padx": 12, "pady": 6}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("DoVi L5 Extractor")
        self.resizable(False, False)
        self._fps: float = 24.0
        self._build_ui()

    def _build_ui(self):
        frame = ttk.Frame(self, padding=16)
        frame.grid(sticky="nsew")

        # ── XML File row ──────────────────────────────────────────────
        ttk.Label(frame, text="XML File:").grid(row=0, column=0, sticky="e", **PADDING)

        self._xml_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self._xml_var, width=48, state="readonly").grid(
            row=0, column=1, sticky="ew", **PADDING
        )
        ttk.Button(frame, text="Browse…", command=self._browse_xml).grid(
            row=0, column=2, **PADDING
        )

        # ── Frame Rate row ────────────────────────────────────────────
        ttk.Label(frame, text="Frame Rate:").grid(row=1, column=0, sticky="e", **PADDING)

        self._fps_label = ttk.Label(frame, text="— (select XML first)", foreground="gray")
        self._fps_label.grid(row=1, column=1, sticky="w", **PADDING)

        # ── Extract button ────────────────────────────────────────────
        self._run_btn = ttk.Button(frame, text="Extract →", command=self._run, state="disabled")
        self._run_btn.grid(row=2, column=1, sticky="e", **PADDING)

        # ── Status label ──────────────────────────────────────────────
        self._status_var = tk.StringVar(value="Select an XML file to begin.")
        self._status = ttk.Label(frame, textvariable=self._status_var, wraplength=480)
        self._status.grid(row=3, column=0, columnspan=3, sticky="w", **PADDING)

        frame.columnconfigure(1, weight=1)

    # ── Actions ───────────────────────────────────────────────────────

    def _browse_xml(self):
        path = filedialog.askopenfilename(
            title="Select Dolby Vision XML",
            filetypes=[("XML files", "*.xml"), ("All files", "*.*")],
        )
        if not path:
            return
        self._xml_var.set(path)
        self._detect_fps(path)
        self._run_btn.configure(state="normal")
        self._set_status("Ready. Click Extract to generate CSV.", color="black")

    def _detect_fps(self, xml_path: str):
        self._fps = parse_edit_rate(xml_path)
        if self._fps != 24.0:
            self._fps_label.configure(
                text=f"{self._fps} fps (auto-detected)", foreground="black"
            )
        else:
            self._fps_label.configure(
                text="24.0 fps (default — no EditRate found)", foreground="gray"
            )

    def _run(self):
        xml_path = self._xml_var.get()
        if not xml_path:
            return

        out_path = filedialog.asksaveasfilename(
            title="Save CSV as…",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="level5_aspect.csv",
        )
        if not out_path:
            return

        self._run_btn.configure(state="disabled")
        self._set_status("Processing…", color="black")
        threading.Thread(
            target=self._worker, args=(xml_path, out_path, self._fps), daemon=True
        ).start()

    def _worker(self, xml_path: str, out_path: str, fps: float):
        try:
            count = process(xml_path, out_path, fps=fps)
            self.after(0, self._on_done, count, out_path)
        except Exception as exc:
            self.after(0, self._on_error, str(exc))

    def _on_done(self, count: int, out_path: str):
        self._set_status(f"Done. Wrote {count} rows to:\n{out_path}", color="green")
        self._run_btn.configure(state="normal")

    def _on_error(self, msg: str):
        self._set_status(f"Error: {msg}", color="red")
        self._run_btn.configure(state="normal")

    def _set_status(self, text: str, color: str = "black"):
        self._status_var.set(text)
        self._status.configure(foreground=color)


if __name__ == "__main__":
    app = App()
    app.mainloop()
