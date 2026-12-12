"""Reusable CustomTkinter widgets."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import customtkinter as ctk


class FolderPicker(ctk.CTkFrame):
    def __init__(
        self,
        master: Any,
        label: str,
        initial: str = "",
        on_browse: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self._on_browse = on_browse

        ctk.CTkLabel(self, text=label, font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", pady=(0, 6)
        )
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x")
        self.entry = ctk.CTkEntry(row, height=36)
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if initial:
            self.entry.insert(0, initial)
        ctk.CTkButton(row, text="Browse", width=90, height=36, command=self._browse).pack(side="right")

    def _browse(self) -> None:
        if self._on_browse:
            self._on_browse()

    def get(self) -> str:
        return self.entry.get().strip()

    def set(self, value: str) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, value)


class StatRow(ctk.CTkFrame):
    def __init__(self, master: Any, label: str) -> None:
        super().__init__(master, fg_color="transparent")
        ctk.CTkLabel(self, text=f"{label}:", font=ctk.CTkFont(size=13)).pack(side="left")
        self.value = ctk.CTkLabel(self, text="0", font=ctk.CTkFont(size=13, weight="bold"))
        self.value.pack(side="left", padx=(8, 0))

    def set(self, number: int | str) -> None:
        self.value.configure(text=str(number))
