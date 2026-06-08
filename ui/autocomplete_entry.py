# ui/autocomplete_entry.py
import tkinter as tk
from config import COLORS, FONTS


class AutocompleteEntry(tk.Frame):
    """
    A text entry with a dropdown suggestion list using a floating Toplevel window.
    Enforces that the user MUST pick a value from the dropdown before moving on.
    """

    def __init__(self, parent, values=None, on_select=None, enforce_selection=False, **kwargs):
        super().__init__(parent, bg=COLORS["bg_secondary"])
        self.all_values = values or []
        self.on_select  = on_select
        self.enforce_selection = enforce_selection  # If True, user MUST pick from list
        self._valid_selection = False  # Track if user picked a valid option
        self._dropdown_open = False
        self.listbox_window = None
        self._build(kwargs)

    def _build(self, kwargs):
        self.var = tk.StringVar()
        self._trace_id = self.var.trace_add("write", self._on_type)

        self.entry = tk.Entry(
            self,
            textvariable=self.var,
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            bd=0,
            highlightthickness=2,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["accent"],
            **kwargs
        )
        self.entry.pack(fill="x", ipady=6)

        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.entry.bind("<Escape>",   self._close_dropdown)
        self.entry.bind("<Down>",     self._focus_list)
        self.entry.bind("<Return>",   self._on_entry_return)
        self.entry.bind("<Tab>",      self._on_entry_tab)

    def _create_dropdown_window(self):
        if self.listbox_window:
            return

        self.listbox_window = tk.Toplevel(self)
        self.listbox_window.wm_overrideredirect(True)
        self.listbox_window.configure(bg=COLORS["border"])
        self.listbox_window.attributes("-topmost", True)

        self.listbox = tk.Listbox(
            self.listbox_window,
            font=FONTS["body"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            selectbackground=COLORS["accent"],
            selectforeground=COLORS["text_primary"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            activestyle="none",
            height=8
        )
        self.listbox.pack(fill="both", expand=True, padx=1, pady=1)
        self.listbox.bind("<ButtonRelease-1>", self._on_select)
        self.listbox.bind("<Return>",          self._on_select)
        self.listbox.bind("<FocusOut>",        self._on_focus_out)

    def _on_type(self, *args):
        # Any typing invalidates a previous selection
        self._valid_selection = False
        self._set_border_normal()

        typed = self.var.get().strip().lower()
        if not typed:
            self._close_dropdown()
            return

        matches = [v for v in self.all_values if typed in v.lower()]
        if matches:
            self._show_dropdown(matches)
        else:
            self._close_dropdown()

    def _show_dropdown(self, matches):
        self._create_dropdown_window()
        self.listbox.delete(0, "end")
        self.listbox.selection_clear(0, "end")
        for m in matches:
            self.listbox.insert("end", m)
        # Auto highlight the first item
        self.listbox.selection_set(0)

        x = self.entry.winfo_rootx()
        y = self.entry.winfo_rooty() + self.entry.winfo_height()
        w = self.entry.winfo_width()
        listbox_height = min(len(matches), 8) * 32 + 2
        self.listbox_window.geometry(f"{w}x{listbox_height}+{x}+{y}")
        self.listbox_window.deiconify()
        self.listbox_window.lift()
        self._dropdown_open = True

    def _close_dropdown(self, *args):
        if hasattr(self, 'listbox_window') and self.listbox_window:
            self.listbox_window.withdraw()
        self._dropdown_open = False

    def _on_select(self, *args):
        selection = self.listbox.curselection()
        if not selection:
            return
        value = self.listbox.get(selection[0])

        # Stop ONLY our own trace briefly so we don't re-trigger the dropdown
        if hasattr(self, '_trace_id'):
            self.var.trace_remove("write", self._trace_id)

        self.var.set(value)
        self._valid_selection = True
        self._set_border_valid()
        
        self._close_dropdown()
        self.entry.icursor("end")
        if self.on_select:
            self.on_select(value)

        # Restore our trace LAST (so internal .set() calls don't re-trigger dropdown)
        self._trace_id = self.var.trace_add("write", self._on_type)

    def _on_entry_return(self, event=None):
        """On Enter: if dropdown is open, auto-select. If closed, open dropdown if no selection."""
        if self._dropdown_open and self.listbox.size() > 0:
            self._auto_select_first()
            # Removed 'return "break"' to allow parent focus-move bindings to trigger on the same Enter press
        elif not self._valid_selection:
            # If closed and not valid, show suggestions IF typing something
            typed = self.var.get().strip().lower()
            if typed:
                matches = [v for v in self.all_values if typed in v.lower()]
                if matches:
                    self._show_dropdown(matches)
                    return "break" # Block to allow selection
            
            # If not enforcing, allow Enter to propagate even if not in list
            if not self.enforce_selection:
                return None
            return "break"

        # If valid and closed, let the event through
        return None

    def _on_entry_tab(self, event=None):
        """On Tab: if dropdown is open, auto-select the first item then allow Tab to proceed."""
        if self._dropdown_open and self.listbox.size() > 0:
            self._auto_select_first()
            return "break"  # We'll manage focus manually after selection
        elif self.enforce_selection and not self._valid_selection:
            self._set_border_invalid()
            return "break"  # Block tab from moving focus away

    def _auto_select_first(self):
        """Auto-select the first (highlighted) item in the dropdown."""
        if self.listbox.size() > 0:
            self.listbox.selection_set(0)
            self._on_select()

    def _on_focus_out(self, event):
        self.after(200, self._check_focus_closure)

    def _check_focus_closure(self):
        try:
            focus_widget = self.focus_displayof()
            listbox_ref = getattr(self, 'listbox', None)
            if focus_widget != self.entry and focus_widget != listbox_ref:
                self._close_dropdown()
                # If enforce_selection mode and no valid selection, show invalid state
                if self.enforce_selection and not self._valid_selection and self.var.get().strip():
                    self._set_border_invalid()
        except tk.TclError:
            # Widget likely destroyed during navigation
            pass
        except Exception:
            pass

    def _focus_list(self, event):
        if self._dropdown_open and self.listbox.size() > 0:
            self.listbox.focus_set()
            self.listbox.selection_set(0)

    def _set_border_valid(self):
        self.entry.config(highlightbackground=COLORS["success"], highlightcolor=COLORS["success"])

    def _set_border_invalid(self):
        self.entry.config(highlightbackground=COLORS["danger"], highlightcolor=COLORS["danger"])

    def _set_border_normal(self):
        self.entry.config(highlightbackground=COLORS["border"], highlightcolor=COLORS["accent"])

    def is_selection_valid(self):
        return self._valid_selection

    def is_open(self):
        return self._dropdown_open

    def get(self):
        return self.var.get()

    def set(self, value):
        self.var.set(value)

    def clear(self):
        self.var.set("")
        self._valid_selection = False
        self._set_border_normal()
        self._close_dropdown()

    def update_values(self, values):
        self.all_values = values