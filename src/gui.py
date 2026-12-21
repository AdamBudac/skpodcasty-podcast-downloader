"""Moderné, rýchle, tmavé a HiDPI-kompatibilné Tkinter rozhranie pre SKPodcasty Downloader."""

from __future__ import annotations

import logging
import os
import queue
import sys
import threading
from typing import Callable, List, Optional, Tuple

from src.config import CFG, THEME, URL_PLACEHOLDER
from src.downloader import PodcastDownloaderEngine
from src.logging_setup import configure_gui_logging
from src.models import DownloadSummary, ScrapeStrategy
from src.utils import is_valid_input_url, open_folder_in_file_manager

try:
    import tkinter as tk
    from tkinter import filedialog, font as tkfont, messagebox, ttk

    HAS_TKINTER = True
except ImportError:
    HAS_TKINTER = False


def enable_hidpi_awareness() -> None:
    """Zapne HiDPI (Per-Monitor V2) vykresľovanie na Windows pred vytvorením Tk okna."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        dpi_context_pm_v2 = ctypes.c_void_p(-4)
        user32 = getattr(ctypes.windll, "user32", None)
        if user32 is not None and hasattr(user32, "SetProcessDpiAwarenessContext"):
            if user32.SetProcessDpiAwarenessContext(dpi_context_pm_v2):
                return

        shcore = getattr(ctypes.windll, "shcore", None)
        if shcore is not None and hasattr(shcore, "SetProcessDpiAwareness"):
            shcore.SetProcessDpiAwareness(2)
            return

        if user32 is not None and hasattr(user32, "SetProcessDPIAware"):
            user32.SetProcessDPIAware()
    except Exception:
        pass


def detect_window_dpi(root: "tk.Tk") -> Tuple[float, float]:
    """
    Zistí reálne DPI aktuálneho monitora a nastaví interné škálovanie Tk.
    Vracia (dpi, scale_factor), kde scale_factor == 1.0 pri 96 DPI.
    """
    dpi = 96.0
    if sys.platform == "win32":
        try:
            import ctypes

            root.update_idletasks()
            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
            if hasattr(user32, "GetDpiForWindow"):
                win_dpi = user32.GetDpiForWindow(hwnd)
                if win_dpi and win_dpi >= 72:
                    dpi = float(win_dpi)
            elif hasattr(user32, "GetDpiForSystem"):
                sys_dpi = user32.GetDpiForSystem()
                if sys_dpi and sys_dpi >= 72:
                    dpi = float(sys_dpi)
        except Exception:
            try:
                dpi = float(root.winfo_fpixels("1i"))
            except Exception:
                dpi = 96.0
    else:
        try:
            dpi = float(root.winfo_fpixels("1i"))
        except Exception:
            dpi = 96.0

    dpi = max(72.0, min(dpi, 384.0))
    try:
        root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass

    scale = max(1.0, dpi / 96.0)
    return dpi, scale


def enable_dark_titlebar(root: "tk.Tk") -> None:
    """Zapne natívnu tmavú hornú lištu okna na Windows 10/11 (DWMWA_USE_IMMERSIVE_DARK_MODE)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        dwmapi = getattr(ctypes.windll, "dwmapi", None)
        if dwmapi is None:
            return
        value = ctypes.c_int(1)
        for attr in (20, 19):
            res = dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_int(attr),
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
            if res == 0:
                break
    except Exception:
        pass


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _blend_rgb(
    bg: Tuple[int, int, int], fg: Tuple[int, int, int], alpha: float
) -> Tuple[int, int, int]:
    return (
        round(bg[0] * (1.0 - alpha) + fg[0] * alpha),
        round(bg[1] * (1.0 - alpha) + fg[1] * alpha),
        round(bg[2] * (1.0 - alpha) + fg[2] * alpha),
    )


def _rounded_rect_points(x1: float, y1: float, x2: float, y2: float, r: float) -> List[float]:
    """Body pre hladký zaoblený obdĺžnik na tk.Canvas (1 GDI volanie)."""
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    return [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]


def _draw_rounded_rect(
    canvas: "tk.Canvas",
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    fill: str,
    outline: str,
    width: int = 1,
) -> int:
    return canvas.create_polygon(
        _rounded_rect_points(x1, y1, x2, y2, radius),
        smooth=True,
        splinesteps=12,
        fill=fill,
        outline=outline,
        width=width,
    )


def _ppm_photo(width: int, height: int, rgb_bytes: bytearray) -> "tk.PhotoImage":
    """Okamžite vytvorí tk.PhotoImage z binárneho PPM bufferu (bez pomalého Tcl img.put)."""
    header = f"P6\n{width} {height}\n255\n".encode("ascii")
    return tk.PhotoImage(data=header + bytes(rgb_bytes), format="PPM")


if HAS_TKINTER:

    class RoundedCard(tk.Canvas):
        """Rýchla karta so zaoblenými rohmi kreslená 1 natívnym GDI polygónom."""

        def __init__(
            self,
            parent: "tk.Widget",
            *,
            radius: int,
            pad: int,
            bg_outside: str,
            fill: str,
            border: str,
            expand_inner: bool = False,
        ) -> None:
            super().__init__(parent, bg=bg_outside, highlightthickness=0, bd=0)
            self._radius = radius
            self._pad = pad
            self._fill = fill
            self._border = border
            self._expand_inner = expand_inner
            self._last_size: Tuple[int, int] = (0, 0)
            self._bg_item: Optional[int] = None

            self.inner = tk.Frame(self, bg=fill, highlightthickness=0, bd=0)
            self._win_id = self.create_window(pad, pad, window=self.inner, anchor="nw")

            self.bind("<Configure>", self._on_canvas_configure)
            if not expand_inner:
                self.inner.bind("<Configure>", self._on_inner_configure)

        def _on_inner_configure(self, _event: "tk.Event") -> None:
            req_h = self.inner.winfo_reqheight() + 2 * self._pad
            if req_h != self.winfo_reqheight():
                self.configure(height=req_h)

        def _on_canvas_configure(self, event: "tk.Event") -> None:
            w, h = event.width, event.height
            if w <= 2 or h <= 2 or (w, h) == self._last_size:
                return
            self._last_size = (w, h)

            inner_w = max(1, w - 2 * self._pad)
            inner_h = max(1, h - 2 * self._pad)
            self.itemconfigure(self._win_id, width=inner_w)
            if self._expand_inner:
                self.itemconfigure(self._win_id, height=inner_h)

            pts = _rounded_rect_points(0, 0, w - 1, h - 1, float(self._radius))
            if self._bg_item is None:
                self._bg_item = self.create_polygon(
                    pts,
                    smooth=True,
                    splinesteps=12,
                    fill=self._fill,
                    outline=self._border,
                    width=1,
                )
                self.tag_lower(self._bg_item)
            else:
                self.coords(self._bg_item, *pts)

        def set_border_color(self, color: str) -> None:
            self._border = color
            if self._bg_item is not None:
                self.itemconfigure(self._bg_item, outline=color)

        def set_fill_color(self, color: str) -> None:
            self._fill = color
            self.inner.configure(bg=color)
            if self._bg_item is not None:
                self.itemconfigure(self._bg_item, fill=color)

    class RoundedButton(tk.Canvas):
        """Rýchle zaoblené tlačidlo na Canvas-e (okamžitý hover/klik bez PhotoImage tilingu)."""

        def __init__(
            self,
            parent: "tk.Widget",
            *,
            text: str,
            font: Tuple,
            command: Callable[[], None],
            radius: int,
            pad_x: int,
            pad_y: int,
            bg_outside: str,
            bg_norm: str,
            bg_hover: str,
            bg_press: str,
            bg_dis: str,
            fg_norm: str,
            fg_dis: str,
            border_norm: str = "",
            border_hover: str = "",
            border_dis: str = "",
            min_width: int = 0,
            state: str = tk.NORMAL,
        ) -> None:
            self._font_obj = tkfont.Font(root=parent.winfo_toplevel(), font=font)
            text_w = self._font_obj.measure(text)
            text_h = self._font_obj.metrics("linespace")
            w = max(min_width, text_w + 2 * pad_x)
            h = text_h + 2 * pad_y

            super().__init__(
                parent,
                width=w,
                height=h,
                bg=bg_outside,
                highlightthickness=0,
                bd=0,
                takefocus=1,
            )
            self._text = text
            self._command = command
            self._radius = radius
            self._bg_norm = bg_norm
            self._bg_hover = bg_hover
            self._bg_press = bg_press
            self._bg_dis = bg_dis
            self._fg_norm = fg_norm
            self._fg_dis = fg_dis
            self._border_norm = border_norm or bg_norm
            self._border_hover = border_hover or bg_hover
            self._border_dis = border_dis or bg_dis
            self._state = state
            self._hovered = False
            self._pressed = False

            self._rect_id = _draw_rounded_rect(
                self,
                0,
                0,
                w - 1,
                h - 1,
                float(radius),
                fill=bg_norm,
                outline=self._border_norm,
                width=1,
            )
            self._text_id = self.create_text(
                w / 2.0,
                h / 2.0,
                text=text,
                font=self._font_obj,
                fill=fg_norm,
            )

            self.bind("<Enter>", self._on_enter)
            self.bind("<Leave>", self._on_leave)
            self.bind("<ButtonPress-1>", self._on_press)
            self.bind("<ButtonRelease-1>", self._on_release)
            self.bind("<Return>", lambda _: self._invoke())
            self.bind("<space>", lambda _: self._invoke())

            self._apply_visuals()

        def set_state(self, state: str) -> None:
            self._state = state
            if state == tk.DISABLED:
                self._hovered = False
                self._pressed = False
            self._apply_visuals()

        def configure(self, cnf=None, **kw):  # type: ignore[override]
            if "state" in kw:
                self.set_state(kw.pop("state"))
            if kw or cnf is not None:
                return super().configure(cnf, **kw)
            return None

        config = configure

        def _invoke(self) -> None:
            if self._state != tk.DISABLED:
                self._command()

        def _on_enter(self, _event: "tk.Event") -> None:
            if self._state != tk.DISABLED:
                self._hovered = True
                self._apply_visuals()

        def _on_leave(self, _event: "tk.Event") -> None:
            self._hovered = False
            self._pressed = False
            self._apply_visuals()

        def _on_press(self, _event: "tk.Event") -> None:
            if self._state != tk.DISABLED:
                self._pressed = True
                self._apply_visuals()

        def _on_release(self, event: "tk.Event") -> None:
            was_pressed = self._pressed
            self._pressed = False
            inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
            self._hovered = inside and self._state != tk.DISABLED
            self._apply_visuals()
            if was_pressed and inside and self._state != tk.DISABLED:
                self._command()

        def _apply_visuals(self) -> None:
            if self._state == tk.DISABLED:
                fill, outline, fg, cursor = self._bg_dis, self._border_dis, self._fg_dis, ""
            elif self._pressed:
                fill, outline, fg, cursor = self._bg_press, self._border_hover, self._fg_norm, "hand2"
            elif self._hovered:
                fill, outline, fg, cursor = self._bg_hover, self._border_hover, self._fg_norm, "hand2"
            else:
                fill, outline, fg, cursor = self._bg_norm, self._border_norm, self._fg_norm, "hand2"

            self.itemconfigure(self._rect_id, fill=fill, outline=outline)
            self.itemconfigure(self._text_id, fill=fg)
            super().configure(cursor=cursor)

    class RoundedPill(tk.Canvas):
        """Rýchly zaoblený štítok / odznak (stavová pilulka a počítadlá)."""

        def __init__(
            self,
            parent: "tk.Widget",
            *,
            text: str,
            font: Tuple,
            radius: int,
            pad_x: int,
            pad_y: int,
            bg_outside: str,
            fill: str,
            fg: str,
        ) -> None:
            self._font_obj = tkfont.Font(root=parent.winfo_toplevel(), font=font)
            self._radius = radius
            self._pad_x = pad_x
            self._pad_y = pad_y
            self._fill = fill
            self._fg = fg

            w, h = self._calc_size(text)
            super().__init__(parent, width=w, height=h, bg=bg_outside, highlightthickness=0, bd=0)
            self._rect_id = _draw_rounded_rect(
                self, 0, 0, w - 1, h - 1, float(radius), fill=fill, outline=fill, width=1
            )
            self._text_id = self.create_text(
                w / 2.0, h / 2.0, text=text, font=self._font_obj, fill=fg
            )

        def _calc_size(self, text: str) -> Tuple[int, int]:
            return (
                self._font_obj.measure(text) + 2 * self._pad_x,
                self._font_obj.metrics("linespace") + 2 * self._pad_y,
            )

        def update_pill(self, text: str, fill: Optional[str] = None, fg: Optional[str] = None) -> None:
            if fill is not None:
                self._fill = fill
            if fg is not None:
                self._fg = fg
            w, h = self._calc_size(text)
            self.configure(width=w, height=h)
            self.coords(self._rect_id, *_rounded_rect_points(0, 0, w - 1, h - 1, float(self._radius)))
            self.itemconfigure(self._rect_id, fill=self._fill, outline=self._fill)
            self.coords(self._text_id, w / 2.0, h / 2.0)
            self.itemconfigure(self._text_id, text=text, fill=self._fg)

    class RoundedProgressBar(tk.Canvas):
        """Rýchly zaoblený progres bar kreslený 2 natívnymi GDI polygónmi."""

        def __init__(
            self,
            parent: "tk.Widget",
            *,
            height: int,
            bg_outside: str,
            track_color: str,
            fill_color: str,
        ) -> None:
            super().__init__(parent, height=height, bg=bg_outside, highlightthickness=0, bd=0)
            self._h = height
            self._radius = max(2.0, height / 2.0)
            self._track_color = track_color
            self._fill_color = fill_color
            self._maximum = 100.0
            self._value = 0.0
            self._width = 100
            self._track_id: Optional[int] = None
            self._fill_id: Optional[int] = None
            self.bind("<Configure>", self._on_configure)

        def set_progress(self, value: float, maximum: Optional[float] = None) -> None:
            if maximum is not None and maximum > 0:
                self._maximum = float(maximum)
            self._value = max(0.0, min(float(value), self._maximum))
            self._redraw_fill()

        def __setitem__(self, key: str, val: float) -> None:
            if key == "maximum":
                self._maximum = max(1.0, float(val))
                self._redraw_fill()
            elif key == "value":
                self.set_progress(val)
            else:
                super().__setitem__(key, val)

        def _on_configure(self, event: "tk.Event") -> None:
            if event.width <= 2 or event.width == self._width:
                return
            self._width = event.width
            pts = _rounded_rect_points(0, 0, self._width - 1, self._h - 1, self._radius)
            if self._track_id is None:
                self._track_id = self.create_polygon(
                    pts,
                    smooth=True,
                    splinesteps=10,
                    fill=self._track_color,
                    outline=self._track_color,
                    width=0,
                )
            else:
                self.coords(self._track_id, *pts)
            self._redraw_fill()

        def _redraw_fill(self) -> None:
            ratio = (self._value / self._maximum) if self._maximum > 0 else 0.0
            fill_w = round(self._width * ratio)
            if fill_w <= 1:
                if self._fill_id is not None:
                    self.itemconfigure(self._fill_id, state="hidden")
                return

            fill_w = max(fill_w, self._h)
            fill_w = min(fill_w, self._width)
            pts = _rounded_rect_points(0, 0, fill_w - 1, self._h - 1, self._radius)
            if self._fill_id is None:
                self._fill_id = self.create_polygon(
                    pts,
                    smooth=True,
                    splinesteps=10,
                    fill=self._fill_color,
                    outline=self._fill_color,
                    width=0,
                )
            else:
                self.coords(self._fill_id, *pts)
                self.itemconfigure(self._fill_id, state="normal")

    class RoundedDropdown(RoundedCard):
        """Moderný zaoblený výberový zoznam s rovnakou šírkou a pohodlným riadkovaním položiek."""

        def __init__(
            self,
            parent: "tk.Widget",
            *,
            variable: "tk.StringVar",
            values: List[str],
            font: Tuple,
            radius: int,
            pad: int,
            bg_outside: str,
            item_pad_x: int,
            item_pad_y: int,
        ) -> None:
            super().__init__(
                parent,
                radius=radius,
                pad=pad,
                bg_outside=bg_outside,
                fill=THEME.input_bg,
                border=THEME.input_border,
                expand_inner=False,
            )
            self._variable = variable
            self._values = list(values)
            self._font = font
            self._item_pad_x = item_pad_x
            self._item_pad_y = item_pad_y
            self._state = "readonly"
            self._popup: Optional["tk.Toplevel"] = None
            self._root_click_bind: Optional[str] = None
            self._root_conf_bind: Optional[str] = None

            self.configure(cursor="hand2", takefocus=1)
            self.inner.configure(cursor="hand2")

            self._value_lbl = tk.Label(
                self.inner,
                textvariable=self._variable,
                font=self._font,
                bg=THEME.input_bg,
                fg=THEME.text,
                anchor=tk.W,
                cursor="hand2",
            )
            self._value_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

            self._arrow_lbl = tk.Label(
                self.inner,
                text="▾",
                font=self._font,
                bg=THEME.input_bg,
                fg=THEME.text_muted,
                padx=max(2, pad // 2),
                cursor="hand2",
            )
            self._arrow_lbl.pack(side=tk.RIGHT)

            for widget in (self, self.inner, self._value_lbl, self._arrow_lbl):
                widget.bind("<Button-1>", self._toggle_popup)
                widget.bind("<Enter>", self._on_enter)
                widget.bind("<Leave>", self._on_leave)

            self.bind("<FocusIn>", lambda _: self._refresh_border())
            self.bind("<FocusOut>", lambda _: self._refresh_border())
            self.bind("<Return>", self._toggle_popup)
            self.bind("<space>", self._toggle_popup)
            self.bind("<Down>", lambda _: self._step_selection(1))
            self.bind("<Up>", lambda _: self._step_selection(-1))

        def configure(self, cnf=None, **kw):  # type: ignore[override]
            if "state" in kw:
                self._set_state(kw.pop("state"))
            if kw or cnf is not None:
                return super().configure(cnf, **kw)
            return None

        config = configure

        def _set_state(self, state: str) -> None:
            self._state = state
            disabled = state == tk.DISABLED
            if disabled:
                self.close_popup()
            fill = THEME.input_disabled_bg if disabled else THEME.input_bg
            fg = THEME.disabled_fg if disabled else THEME.text
            arrow_fg = THEME.disabled_fg if disabled else THEME.text_muted
            cursor = "" if disabled else "hand2"

            self.set_fill_color(fill)
            self._value_lbl.configure(bg=fill, fg=fg, cursor=cursor)
            self._arrow_lbl.configure(bg=fill, fg=arrow_fg, cursor=cursor)
            self.inner.configure(cursor=cursor)
            super().configure(cursor=cursor)
            self._refresh_border()

        def _on_enter(self, _event: "tk.Event") -> None:
            if self._state != tk.DISABLED and self._popup is None:
                self.set_border_color("#475569")
                self._arrow_lbl.configure(fg=THEME.text)

        def _on_leave(self, _event: "tk.Event") -> None:
            if self._state != tk.DISABLED and self._popup is None:
                self._arrow_lbl.configure(fg=THEME.text_muted)
                self._refresh_border()

        def _refresh_border(self) -> None:
            if self._state == tk.DISABLED:
                self.set_border_color(THEME.card_border)
            elif self._popup is not None or self.focus_get() is self:
                self.set_border_color(THEME.input_focus)
            else:
                self.set_border_color(THEME.input_border)

        def _step_selection(self, delta: int) -> str:
            if self._state == tk.DISABLED or not self._values:
                return "break"
            curr = self._variable.get()
            idx = self._values.index(curr) if curr in self._values else 0
            self._variable.set(self._values[(idx + delta) % len(self._values)])
            return "break"

        def _toggle_popup(self, _event: Optional["tk.Event"] = None) -> str:
            if self._state == tk.DISABLED:
                return "break"
            if self._popup is not None:
                self.close_popup()
            else:
                self.open_popup()
            return "break"

        def open_popup(self) -> None:
            if self._state == tk.DISABLED or self._popup is not None:
                return

            self.focus_set()
            self.update_idletasks()
            x = self.winfo_rootx()
            y = self.winfo_rooty() + self.winfo_height() + 4
            w = self.winfo_width()

            popup = tk.Toplevel(self)
            popup.withdraw()
            popup.overrideredirect(True)
            popup.configure(bg=THEME.input_border)
            try:
                popup.attributes("-topmost", True)
            except Exception:
                pass

            panel = tk.Frame(popup, bg=THEME.input_bg, padx=4, pady=4, highlightthickness=0, bd=0)
            panel.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

            current_val = self._variable.get()
            for val in self._values:
                is_selected = val == current_val
                row_bg = THEME.accent_soft if is_selected else THEME.input_bg
                row_fg = THEME.accent_text if is_selected else THEME.text

                row = tk.Frame(panel, bg=row_bg, cursor="hand2")
                row.pack(fill=tk.X, pady=1)

                lbl = tk.Label(
                    row,
                    text=val,
                    font=self._font,
                    bg=row_bg,
                    fg=row_fg,
                    anchor=tk.W,
                    padx=self._item_pad_x,
                    pady=self._item_pad_y,
                    cursor="hand2",
                )
                lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

                chk = tk.Label(
                    row,
                    text="✓" if is_selected else "",
                    font=self._font,
                    bg=row_bg,
                    fg=THEME.accent_text,
                    padx=self._item_pad_x,
                    pady=self._item_pad_y,
                    cursor="hand2",
                )
                chk.pack(side=tk.RIGHT)

                def bind_row(r_frame, r_lbl, r_chk, value, selected):
                    base_bg = THEME.accent_soft if selected else THEME.input_bg
                    base_fg = THEME.accent_text if selected else THEME.text

                    def on_in(_e):
                        hv = THEME.accent_soft if selected else THEME.secondary_hover
                        r_frame.configure(bg=hv)
                        r_lbl.configure(bg=hv)
                        r_chk.configure(bg=hv)

                    def on_out(_e):
                        r_frame.configure(bg=base_bg)
                        r_lbl.configure(bg=base_bg, fg=base_fg)
                        r_chk.configure(bg=base_bg)

                    def on_pick(_e):
                        self._variable.set(value)
                        self.close_popup()

                    for w_item in (r_frame, r_lbl, r_chk):
                        w_item.bind("<Enter>", on_in)
                        w_item.bind("<Leave>", on_out)
                        w_item.bind("<Button-1>", on_pick)

                bind_row(row, lbl, chk, val, is_selected)

            popup.update_idletasks()
            h = popup.winfo_reqheight()
            screen_h = self.winfo_screenheight()
            if y + h > screen_h - 16:
                y = max(8, self.winfo_rooty() - h - 4)

            popup.geometry(f"{w}x{h}+{x}+{y}")
            popup.deiconify()
            popup.lift()
            popup.bind("<Escape>", lambda _: self.close_popup())

            self._popup = popup
            self._arrow_lbl.configure(text="▴", fg=THEME.accent_text)
            self._refresh_border()

            top = self.winfo_toplevel()
            self._root_click_bind = top.bind("<Button-1>", self._on_root_click, add="+")
            self._root_conf_bind = top.bind("<Configure>", lambda _: self.close_popup(), add="+")

        def _on_root_click(self, event: "tk.Event") -> None:
            if self._popup is None:
                return
            widget = event.widget
            # Ak používateľ klikol mimo dropdownu a mimo popup okna, zavrieme ho
            if widget in (self, self.inner, self._value_lbl, self._arrow_lbl):
                return
            try:
                if str(widget).startswith(str(self._popup)):
                    return
            except Exception:
                pass
            self.close_popup()

        def close_popup(self) -> None:
            if self._popup is None:
                return
            top = self.winfo_toplevel()
            if self._root_click_bind:
                try:
                    top.unbind("<Button-1>", self._root_click_bind)
                except Exception:
                    pass
                self._root_click_bind = None
            if self._root_conf_bind:
                try:
                    top.unbind("<Configure>", self._root_conf_bind)
                except Exception:
                    pass
                self._root_conf_bind = None
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None
            self._arrow_lbl.configure(text="▾", fg=THEME.text_muted if self._state != tk.DISABLED else THEME.disabled_fg)
            self._refresh_border()


class DownloaderGUI:
    """Moderné, rýchle, tmavé a HiDPI-kompatibilné Tkinter rozhranie pre sťahovač podcastov."""

    def __init__(self) -> None:
        if not HAS_TKINTER:
            raise RuntimeError("Tkinter nie je dostupný v tejto inštalácii Pythonu.")

        enable_hidpi_awareness()

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(CFG.WINDOW_TITLE)
        self.root.configure(bg=THEME.bg)

        self.dpi, self.dpi_scale = detect_window_dpi(self.root)
        self.ui_font, self.mono_font = self._pick_fonts()

        # Jednotná 8 / 16 px mriežka medzier (škálovaná podľa DPI)
        self.sp8 = self._s(8)
        self.sp16 = self._s(16)
        self.r_card = self._s(10)
        self.r_ctrl = self._s(6)

        self._img_refs: List["tk.PhotoImage"] = []

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win_w = min(self._s(CFG.WINDOW_WIDTH), int(sw * 0.92))
        win_h = min(self._s(CFG.WINDOW_HEIGHT), int(sh * 0.90))
        min_w = win_w
        min_h = win_h
        cx = max(0, (sw - win_w) // 2)
        cy = max(0, (sh - win_h) // 2)

        self.root.minsize(min_w, min_h)
        self.root.geometry(f"{win_w}x{win_h}+{cx}+{cy}")

        self._app_icon = self._create_app_icon()
        if self._app_icon is not None:
            try:
                self.root.iconphoto(True, self._app_icon)
            except Exception:
                pass

        self.ui_queue: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self.worker_thread: Optional[threading.Thread] = None
        self.last_download_folder: str = ""
        self._has_placeholder: bool = False
        self._is_running: bool = False

        self.url_var = tk.StringVar(value="")
        self.folder_var = tk.StringVar(value=os.getcwd())
        self.strategy_var = tk.StringVar(value="Auto (HTML scraping + RSS fallback)")
        self.overwrite_var = tk.BooleanVar(value=False)
        self.keep_meta_var = tk.BooleanVar(value=False)
        self.debug_html_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Pripravený na sťahovanie.")
        self.progress_detail_var = tk.StringVar(value="0 / 0")

        self.strategy_map = {
            "Auto (HTML scraping + RSS fallback)": ScrapeStrategy.AUTO,
            "Len HTML scraping (skpodcasty.sk)": ScrapeStrategy.WEB_ONLY,
            "Priamo RSS / Apple Podcasts API": ScrapeStrategy.RSS_DIRECT,
        }

        self._configure_styles()
        self._build_ui()
        self._set_placeholder()
        configure_gui_logging(self.ui_queue)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Escape>", lambda _: self._stop_download() if self._is_running else None)
        self.root.after(100, self._poll_queue)
        self.root.deiconify()
        enable_dark_titlebar(self.root)

    def _s(self, px: int) -> int:
        """Škáluje logické pixely (pri 96 DPI) na fyzické pixely podľa aktuálneho DPI."""
        return max(1, round(px * self.dpi_scale))

    def _keep_img(self, img: "tk.PhotoImage") -> "tk.PhotoImage":
        self._img_refs.append(img)
        return img

    def _pick_fonts(self) -> Tuple[str, str]:
        """Vyberie najkrajšie dostupné systémové písma pre danú platformu."""
        try:
            available = set(tkfont.families(self.root))
        except Exception:
            available = set()

        if sys.platform == "win32":
            ui_candidates = ("Segoe UI Variable Text", "Segoe UI", "Calibri", "Arial")
            mono_candidates = ("Cascadia Mono", "Consolas", "Courier New")
        elif sys.platform == "darwin":
            ui_candidates = ("SF Pro Text", "Helvetica Neue", "Helvetica")
            mono_candidates = ("SF Mono", "Menlo", "Monaco")
        else:
            ui_candidates = ("Inter", "Ubuntu", "Cantarell", "DejaVu Sans", "Liberation Sans")
            mono_candidates = ("JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", "Monospace")

        ui_family = next((f for f in ui_candidates if f in available), "TkDefaultFont")
        mono_family = next((f for f in mono_candidates if f in available), "TkFixedFont")
        return ui_family, mono_family

    def _create_app_icon(self) -> Optional["tk.PhotoImage"]:
        """Vygeneruje čistú ikonu aplikácie cez binárny PPM (< 1 ms)."""
        try:
            size = 32
            radius = 7
            rgb_bg = _hex_to_rgb(THEME.header_bg)
            rgb_accent = _hex_to_rgb(THEME.accent)
            rgb_fg = (255, 255, 255)
            buf = bytearray(size * size * 3)
            idx = 0
            for y in range(size):
                for x in range(size):
                    dx = max(radius - x, 0, x - (size - 1 - radius))
                    dy = max(radius - y, 0, y - (size - 1 - radius))
                    if (dx * dx + dy * dy) > (radius * radius):
                        c = rgb_bg
                    elif (
                        (7 <= x <= 9 and 13 <= y <= 19)
                        or (12 <= x <= 14 and 9 <= y <= 23)
                        or (17 <= x <= 19 and 6 <= y <= 26)
                        or (22 <= x <= 24 and 11 <= y <= 21)
                    ):
                        c = rgb_fg
                    else:
                        c = rgb_accent
                    buf[idx : idx + 3] = c
                    idx += 3
            return self._keep_img(_ppm_photo(size, size, buf))
        except Exception:
            return None

    def _create_checkbox_images(
        self,
    ) -> Tuple["tk.PhotoImage", "tk.PhotoImage", "tk.PhotoImage", "tk.PhotoImage"]:
        """Vygeneruje zaoblené HiDPI ikony checkboxu cez rýchly binárny PPM (bez tilingu)."""
        box = self._s(16)
        gap = self.sp8
        width = box + gap
        radius = float(max(3, self._s(4)))
        rgb_card = _hex_to_rgb(THEME.card_bg)
        offsets = (0.25, 0.75)

        def sdf(px: float, py: float, s: float, r: float) -> float:
            half = s / 2.0
            qx = abs(px - half) - (half - r)
            qy = abs(py - half) - (half - r)
            return (max(qx, 0.0) ** 2 + max(qy, 0.0) ** 2) ** 0.5 + min(max(qx, qy), 0.0) - r

        def make_box(fill: str, border: str, check_color: Optional[str]) -> "tk.PhotoImage":
            rgb_fill = _hex_to_rgb(fill)
            rgb_border = _hex_to_rgb(border)
            rgb_check = _hex_to_rgb(check_color) if check_color else None

            p1 = (0.24 * box, 0.52 * box)
            p2 = (0.43 * box, 0.72 * box)
            p3 = (0.77 * box, 0.29 * box)
            stroke_r = max(0.85, box * 0.085)

            def dist_to_seg(px: float, py: float, a: Tuple[float, float], b: Tuple[float, float]) -> float:
                vx, vy = b[0] - a[0], b[1] - a[1]
                seg_len_sq = vx * vx + vy * vy
                t = max(0.0, min(1.0, ((px - a[0]) * vx + (py - a[1]) * vy) / seg_len_sq))
                cx, cy = a[0] + t * vx, a[1] + t * vy
                return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5

            buf = bytearray(width * box * 3)
            idx = 0
            for y in range(box):
                for x in range(width):
                    if x >= box:
                        c = rgb_card
                    else:
                        out_hits = 0
                        in_hits = 0
                        chk_hits = 0
                        for oy in offsets:
                            py = y + oy
                            for ox in offsets:
                                px = x + ox
                                if sdf(px, py, float(box), radius) <= 0.0:
                                    out_hits += 1
                                    if sdf(px - 1.0, py - 1.0, box - 2.0, max(0.0, radius - 1.0)) <= 0.0:
                                        in_hits += 1
                                        if rgb_check and (
                                            dist_to_seg(px, py, p1, p2) <= stroke_r
                                            or dist_to_seg(px, py, p2, p3) <= stroke_r
                                        ):
                                            chk_hits += 1
                        if out_hits == 0:
                            c = rgb_card
                        else:
                            a_out = out_hits / 4.0
                            a_in = in_hits / 4.0
                            c = _blend_rgb(rgb_card, rgb_border, a_out)
                            if a_in > 0.0:
                                c = _blend_rgb(c, rgb_fill, a_in / a_out)
                            if rgb_check and chk_hits > 0:
                                c = _blend_rgb(c, rgb_check, chk_hits / 4.0)
                    buf[idx : idx + 3] = c
                    idx += 3
            return self._keep_img(_ppm_photo(width, box, buf))

        return (
            make_box(THEME.input_bg, THEME.input_border, None),
            make_box(THEME.accent, THEME.accent, "#FFFFFF"),
            make_box(THEME.input_disabled_bg, THEME.card_border, None),
            make_box(THEME.disabled_bg, THEME.disabled_bg, "#94A3B8"),
        )

    def _configure_styles(self) -> None:
        """Nastaví rýchle natívne ttk štýly (bez pomalých 9-slice PhotoImage elementov)."""
        style = ttk.Style(self.root)
        try:
            if "clam" in style.theme_names():
                style.theme_use("clam")
        except Exception:
            pass

        base_font = (self.ui_font, 10)
        bold_font = (self.ui_font, 10, "bold")
        small_font = (self.ui_font, 9)
        section_font = (self.ui_font, 10, "bold")

        self.root.option_add("*TCombobox*Listbox.font", base_font)
        self.root.option_add("*TCombobox*Listbox.background", THEME.input_bg)
        self.root.option_add("*TCombobox*Listbox.foreground", THEME.text)
        self.root.option_add("*TCombobox*Listbox.selectBackground", THEME.accent_soft)
        self.root.option_add("*TCombobox*Listbox.selectForeground", THEME.accent_text)
        self.root.option_add("*TCombobox*Listbox.relief", "flat")

        style.configure(".", font=base_font, background=THEME.bg, foreground=THEME.text)
        style.configure("App.TFrame", background=THEME.bg)
        style.configure("Header.TFrame", background=THEME.header_bg)
        style.configure("Card.TFrame", background=THEME.card_bg)

        style.configure(
            "Title.TLabel",
            background=THEME.header_bg,
            foreground=THEME.text,
            font=(self.ui_font, 14, "bold"),
        )
        style.configure("Subtitle.TLabel", background=THEME.header_bg, foreground=THEME.text_muted, font=small_font)
        style.configure("Section.TLabel", background=THEME.card_bg, foreground=THEME.text, font=section_font)
        style.configure("Card.TLabel", background=THEME.card_bg, foreground=THEME.text_secondary, font=base_font)
        style.configure("Status.TLabel", background=THEME.card_bg, foreground=THEME.text, font=bold_font)
        style.configure("Detail.TLabel", background=THEME.card_bg, foreground=THEME.text_muted, font=small_font)

        # Bezrámový Combobox vnútri zaobleného RoundedCard obalu (bez focus rámika témy clam)
        style.configure(
            "Borderless.TCombobox",
            font=base_font,
            foreground=THEME.text,
            fieldbackground=THEME.input_bg,
            background=THEME.input_bg,
            bordercolor=THEME.input_bg,
            lightcolor=THEME.input_bg,
            darkcolor=THEME.input_bg,
            focuscolor=THEME.input_bg,
            arrowcolor=THEME.text_muted,
            arrowsize=self._s(14),
            borderwidth=0,
            relief="flat",
            padding=(0, 0),
        )
        style.map(
            "Borderless.TCombobox",
            fieldbackground=[("disabled", THEME.input_disabled_bg), ("!disabled", THEME.input_bg)],
            foreground=[("disabled", THEME.disabled_fg), ("!disabled", THEME.text)],
            selectbackground=[("readonly", THEME.input_bg), ("focus", THEME.input_bg)],
            selectforeground=[("readonly", THEME.text), ("focus", THEME.text)],
            background=[("disabled", THEME.input_disabled_bg), ("active", THEME.secondary_bg), ("!disabled", THEME.input_bg)],
            bordercolor=[("disabled", THEME.input_disabled_bg), ("focus", THEME.input_bg), ("!disabled", THEME.input_bg)],
            lightcolor=[("disabled", THEME.input_disabled_bg), ("focus", THEME.input_bg), ("!disabled", THEME.input_bg)],
            darkcolor=[("disabled", THEME.input_disabled_bg), ("focus", THEME.input_bg), ("!disabled", THEME.input_bg)],
            arrowcolor=[("active", THEME.text), ("disabled", THEME.disabled_fg)],
        )

        # Checkbuttony s pevnou zaoblenou PPM ikonou (nerozťahuje sa, takže je blesková)
        self._chk_img_off, self._chk_img_on, self._chk_img_dis_off, self._chk_img_dis_on = (
            self._create_checkbox_images()
        )
        try:
            style.element_create(
                "ModernCheck.indicator",
                "image",
                self._chk_img_off,
                ("disabled", "selected", self._chk_img_dis_on),
                ("disabled", self._chk_img_dis_off),
                ("selected", self._chk_img_on),
                sticky="w",
            )
            style.layout(
                "Modern.TCheckbutton",
                [
                    (
                        "Checkbutton.padding",
                        {
                            "sticky": "nswe",
                            "children": [
                                ("ModernCheck.indicator", {"side": "left", "sticky": ""}),
                                ("Checkbutton.label", {"side": "left", "sticky": "nswe"}),
                            ],
                        },
                    )
                ],
            )
        except tk.TclError:
            pass

        style.configure(
            "Modern.TCheckbutton",
            font=small_font,
            background=THEME.card_bg,
            foreground=THEME.text_secondary,
            focuscolor=THEME.card_bg,
            focusthickness=0,
            padding=(0, self._s(2)),
        )
        style.map(
            "Modern.TCheckbutton",
            background=[("active", THEME.card_bg)],
            foreground=[("disabled", THEME.disabled_fg), ("active", THEME.text)],
        )

        # Tmavý scrollbar pre konzolu logu
        style.configure(
            "Log.Vertical.TScrollbar",
            background="#334155",
            troughcolor=THEME.log_bg,
            bordercolor=THEME.log_bg,
            lightcolor="#334155",
            darkcolor="#334155",
            arrowcolor="#94A3B8",
            arrowsize=self._s(11),
            width=self._s(12),
            relief="flat",
            borderwidth=0,
        )
        style.map(
            "Log.Vertical.TScrollbar",
            background=[("active", "#475569"), ("pressed", "#64748B")],
        )

    def _create_card(self, parent: "tk.Widget", expand_inner: bool = False) -> Tuple["RoundedCard", "tk.Frame"]:
        """Vytvorí rýchlu zaoblenú tmavú kartu s jednotným 16px vnútorným odsadením."""
        card = RoundedCard(
            parent,
            radius=self.r_card,
            pad=self.sp16,
            bg_outside=THEME.bg,
            fill=THEME.card_bg,
            border=THEME.card_border,
            expand_inner=expand_inner,
        )
        return card, card.inner

    def _create_rounded_input(self, parent: "tk.Widget") -> "RoundedCard":
        """Vytvorí zaoblený obal pre Entry / Combobox s 8px vnútorným odsadením."""
        return RoundedCard(
            parent,
            radius=self.r_ctrl,
            pad=self.sp8,
            bg_outside=THEME.card_bg,
            fill=THEME.input_bg,
            border=THEME.input_border,
            expand_inner=False,
        )

    def _build_header_badge(self, parent: "tk.Widget") -> "tk.Canvas":
        """Vykreslí ostrú vektorovú ikonu v hlavičke okna (škálovanú podľa DPI)."""
        sz = self._s(40)
        canvas = tk.Canvas(
            parent,
            width=sz,
            height=sz,
            bg=THEME.header_bg,
            highlightthickness=0,
            bd=0,
        )
        _draw_rounded_rect(
            canvas, 0, 0, sz - 1, sz - 1, float(self._s(10)), fill=THEME.accent, outline=THEME.accent, width=0
        )
        bars = ((0.24, 0.38, 0.62), (0.40, 0.26, 0.74), (0.56, 0.18, 0.82), (0.72, 0.32, 0.68))
        bar_w = max(2, self._s(3))
        for cx_ratio, y1_ratio, y2_ratio in bars:
            cx = int(sz * cx_ratio)
            y1 = int(sz * y1_ratio)
            y2 = int(sz * y2_ratio)
            canvas.create_line(cx, y1, cx, y2, fill="#FFFFFF", width=bar_w, capstyle=tk.ROUND)
        return canvas

    def _build_ui(self) -> None:
        bold_font = (self.ui_font, 10, "bold")
        small_font = (self.ui_font, 9)
        pill_font = (self.ui_font, 9, "bold")
        chip_font = (self.ui_font, 8, "bold")

        # 1. HLAVIČKA (16px odsadenie na všetkých stranách)
        header_wrap = tk.Frame(self.root, bg=THEME.header_bg, highlightthickness=0, bd=0)
        header_wrap.pack(fill=tk.X)

        header = ttk.Frame(header_wrap, style="Header.TFrame", padding=self.sp16)
        header.pack(fill=tk.X)

        badge_canvas = self._build_header_badge(header)
        badge_canvas.pack(side=tk.LEFT, padx=(0, self.sp16))

        title_block = ttk.Frame(header, style="Header.TFrame")
        title_block.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Label(title_block, text="SKPodcasty Downloader", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            title_block,
            text="Sťahovanie epizód podcastov zo skpodcasty.sk.",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W)

        self.state_pill = RoundedPill(
            header,
            text="● Pripravený",
            font=pill_font,
            radius=self.r_ctrl,
            pad_x=self.sp16,
            pad_y=self._s(6),
            bg_outside=THEME.header_bg,
            fill=THEME.neutral_soft,
            fg=THEME.neutral_text,
        )
        self.state_pill.pack(side=tk.RIGHT, padx=(self.sp16, 0))

        tk.Frame(self.root, bg=THEME.card_border, height=1).pack(fill=tk.X)

        # 2. HLAVNÝ OBSAH (16px vonkajšie okraje + 16px medzery medzi kartami)
        content = ttk.Frame(self.root, style="App.TFrame", padding=self.sp16)
        content.pack(fill=tk.BOTH, expand=True)

        # Karta 1: URL podcastu
        url_card_outer, url_card = self._create_card(content)
        url_card_outer.pack(fill=tk.X, pady=(0, self.sp16))

        ttk.Label(url_card, text="URL podcastu", style="Section.TLabel").pack(
            anchor=tk.W, pady=(0, self.sp8)
        )

        url_row = ttk.Frame(url_card, style="Card.TFrame")
        url_row.pack(fill=tk.X)

        self.url_box = self._create_rounded_input(url_row)
        self.url_box.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, self.sp8))

        self.url_entry = tk.Entry(
            self.url_box.inner,
            textvariable=self.url_var,
            font=(self.ui_font, 10),
            bg=THEME.input_bg,
            fg=THEME.text,
            insertbackground=THEME.text,
            selectbackground=THEME.accent_soft,
            selectforeground=THEME.accent_text,
            disabledbackground=THEME.input_disabled_bg,
            disabledforeground=THEME.disabled_fg,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
        )
        self.url_entry.pack(fill=tk.X, expand=True)
        self.url_entry.bind("<FocusIn>", self._on_url_focus_in)
        self.url_entry.bind("<FocusOut>", self._on_url_focus_out)
        self.url_entry.bind("<Return>", lambda _: self._start_download())
        self._attach_entry_context_menu(self.url_entry)

        self.paste_btn = RoundedButton(
            url_row,
            text="Vložiť",
            font=small_font,
            command=self._paste_url,
            radius=self.r_ctrl,
            pad_x=self.sp16,
            pad_y=self.sp8,
            bg_outside=THEME.card_bg,
            bg_norm=THEME.secondary_bg,
            bg_hover=THEME.secondary_hover,
            bg_press=THEME.secondary_active,
            bg_dis=THEME.input_disabled_bg,
            fg_norm=THEME.text,
            fg_dis=THEME.disabled_fg,
            border_norm=THEME.secondary_border,
            border_hover="#475569",
            border_dis=THEME.card_border,
        )
        self.paste_btn.pack(side=tk.LEFT, padx=(0, self.sp8))

        self.clear_url_btn = RoundedButton(
            url_row,
            text="✕",
            font=small_font,
            command=self._clear_url,
            radius=self.r_ctrl,
            pad_x=self.sp8,
            pad_y=self.sp8,
            min_width=self._s(34),
            bg_outside=THEME.card_bg,
            bg_norm=THEME.secondary_bg,
            bg_hover=THEME.secondary_hover,
            bg_press=THEME.secondary_active,
            bg_dis=THEME.input_disabled_bg,
            fg_norm=THEME.text,
            fg_dis=THEME.disabled_fg,
            border_norm=THEME.secondary_border,
            border_hover="#475569",
            border_dis=THEME.card_border,
        )
        self.clear_url_btn.pack(side=tk.LEFT)

        # Karta 2: Nastavenia
        opts_card_outer, opts_card = self._create_card(content)
        opts_card_outer.pack(fill=tk.X, pady=(0, self.sp16))

        ttk.Label(opts_card, text="Nastavenia", style="Section.TLabel").pack(
            anchor=tk.W, pady=(0, self.sp8)
        )

        grid = ttk.Frame(opts_card, style="Card.TFrame")
        grid.pack(fill=tk.X)
        grid.columnconfigure(1, weight=1)

        ttk.Label(grid, text="Cieľový priečinok:", style="Card.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=(0, self.sp16), pady=(0, self.sp8)
        )
        self.folder_box = self._create_rounded_input(grid)
        self.folder_box.grid(row=0, column=1, sticky=tk.EW, padx=(0, self.sp8), pady=(0, self.sp8))

        self.folder_entry = tk.Entry(
            self.folder_box.inner,
            textvariable=self.folder_var,
            font=(self.ui_font, 10),
            bg=THEME.input_bg,
            fg=THEME.text,
            insertbackground=THEME.text,
            selectbackground=THEME.accent_soft,
            selectforeground=THEME.accent_text,
            disabledbackground=THEME.input_disabled_bg,
            disabledforeground=THEME.disabled_fg,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
        )
        self.folder_entry.pack(fill=tk.X, expand=True)
        self.folder_entry.bind("<FocusIn>", lambda _: self.folder_box.set_border_color(THEME.input_focus))
        self.folder_entry.bind("<FocusOut>", lambda _: self.folder_box.set_border_color(THEME.input_border))
        self._attach_entry_context_menu(self.folder_entry)

        folder_btns = ttk.Frame(grid, style="Card.TFrame")
        folder_btns.grid(row=0, column=2, sticky=tk.E, pady=(0, self.sp8))
        self.browse_btn = RoundedButton(
            folder_btns,
            text="Vybrať...",
            font=small_font,
            command=self._choose_folder,
            radius=self.r_ctrl,
            pad_x=self.sp16,
            pad_y=self.sp8,
            bg_outside=THEME.card_bg,
            bg_norm=THEME.secondary_bg,
            bg_hover=THEME.secondary_hover,
            bg_press=THEME.secondary_active,
            bg_dis=THEME.input_disabled_bg,
            fg_norm=THEME.text,
            fg_dis=THEME.disabled_fg,
            border_norm=THEME.secondary_border,
            border_hover="#475569",
            border_dis=THEME.card_border,
        )
        self.browse_btn.pack(side=tk.LEFT, padx=(0, self.sp8))

        self.open_folder_btn = RoundedButton(
            folder_btns,
            text="Otvoriť",
            font=small_font,
            command=self._open_target_folder,
            radius=self.r_ctrl,
            pad_x=self.sp16,
            pad_y=self.sp8,
            bg_outside=THEME.card_bg,
            bg_norm=THEME.secondary_bg,
            bg_hover=THEME.secondary_hover,
            bg_press=THEME.secondary_active,
            bg_dis=THEME.input_disabled_bg,
            fg_norm=THEME.text,
            fg_dis=THEME.disabled_fg,
            border_norm=THEME.secondary_border,
            border_hover="#475569",
            border_dis=THEME.card_border,
        )
        self.open_folder_btn.pack(side=tk.LEFT)

        ttk.Label(grid, text="Režim získania:", style="Card.TLabel").grid(
            row=1, column=0, sticky=tk.W, padx=(0, self.sp16)
        )
        self.strategy_combo = RoundedDropdown(
            grid,
            variable=self.strategy_var,
            values=list(self.strategy_map.keys()),
            font=(self.ui_font, 10),
            radius=self.r_ctrl,
            pad=self.sp8,
            bg_outside=THEME.card_bg,
            item_pad_x=self.sp8,
            item_pad_y=self.sp8,
        )
        self.strategy_combo.grid(row=1, column=1, columnspan=2, sticky=tk.EW)

        tk.Frame(opts_card, bg=THEME.divider, height=1).pack(fill=tk.X, pady=self.sp8)

        checks_row = ttk.Frame(opts_card, style="Card.TFrame")
        checks_row.pack(fill=tk.X)
        self.chk_overwrite = ttk.Checkbutton(
            checks_row,
            text="Prepísať existujúce epizódy",
            variable=self.overwrite_var,
            style="Modern.TCheckbutton",
        )
        self.chk_overwrite.pack(side=tk.LEFT, padx=(0, self.sp16))

        self.chk_keep_meta = ttk.Checkbutton(
            checks_row,
            text="Ponechať episodes.txt a log",
            variable=self.keep_meta_var,
            style="Modern.TCheckbutton",
        )
        self.chk_keep_meta.pack(side=tk.LEFT, padx=(0, self.sp16))

        self.chk_debug_html = ttk.Checkbutton(
            checks_row,
            text="Uložiť debug HTML",
            variable=self.debug_html_var,
            style="Modern.TCheckbutton",
        )
        self.chk_debug_html.pack(side=tk.LEFT)

        # Karta 3: Akcie a priebeh
        prog_card_outer, prog_card = self._create_card(content)
        prog_card_outer.pack(fill=tk.X, pady=(0, self.sp16))

        action_row = ttk.Frame(prog_card, style="Card.TFrame")
        action_row.pack(fill=tk.X, pady=(0, self.sp16))

        self.start_btn = RoundedButton(
            action_row,
            text="▶  Stiahnuť epizódy",
            font=bold_font,
            command=self._start_download,
            radius=self.r_ctrl,
            pad_x=self.sp16,
            pad_y=self.sp8,
            bg_outside=THEME.card_bg,
            bg_norm=THEME.accent,
            bg_hover=THEME.accent_hover,
            bg_press=THEME.accent_active,
            bg_dis=THEME.disabled_bg,
            fg_norm="#FFFFFF",
            fg_dis=THEME.disabled_fg,
        )
        self.start_btn.pack(side=tk.LEFT, padx=(0, self.sp8))

        self.stop_btn = RoundedButton(
            action_row,
            text="■  Zastaviť",
            font=bold_font,
            command=self._stop_download,
            radius=self.r_ctrl,
            pad_x=self.sp16,
            pad_y=self.sp8,
            bg_outside=THEME.card_bg,
            bg_norm=THEME.danger,
            bg_hover=THEME.danger_hover,
            bg_press=THEME.danger_active,
            bg_dis=THEME.disabled_bg,
            fg_norm="#FFFFFF",
            fg_dis=THEME.disabled_fg,
            state=tk.DISABLED,
        )
        self.stop_btn.pack(side=tk.LEFT)

        stats_wrap = ttk.Frame(action_row, style="Card.TFrame")
        stats_wrap.pack(side=tk.RIGHT)

        self.stat_ok_lbl = RoundedPill(
            stats_wrap,
            text="Stiahnuté: 0",
            font=chip_font,
            radius=self.r_ctrl,
            pad_x=self.sp8,
            pad_y=self._s(4),
            bg_outside=THEME.card_bg,
            fill=THEME.success_soft,
            fg=THEME.success_text,
        )
        self.stat_ok_lbl.pack(side=tk.LEFT, padx=(0, self.sp8))

        self.stat_skip_lbl = RoundedPill(
            stats_wrap,
            text="Preskočené: 0",
            font=chip_font,
            radius=self.r_ctrl,
            pad_x=self.sp8,
            pad_y=self._s(4),
            bg_outside=THEME.card_bg,
            fill=THEME.neutral_soft,
            fg=THEME.neutral_text,
        )
        self.stat_skip_lbl.pack(side=tk.LEFT, padx=(0, self.sp8))

        self.stat_fail_lbl = RoundedPill(
            stats_wrap,
            text="Zlyhané: 0",
            font=chip_font,
            radius=self.r_ctrl,
            pad_x=self.sp8,
            pad_y=self._s(4),
            bg_outside=THEME.card_bg,
            fill=THEME.danger_soft,
            fg=THEME.danger_text,
        )
        self.stat_fail_lbl.pack(side=tk.LEFT)

        status_row = ttk.Frame(prog_card, style="Card.TFrame")
        status_row.pack(fill=tk.X, pady=(0, self.sp8))
        ttk.Label(status_row, textvariable=self.status_var, style="Status.TLabel").pack(side=tk.LEFT)
        ttk.Label(status_row, textvariable=self.progress_detail_var, style="Detail.TLabel").pack(side=tk.RIGHT)

        self.progress_bar = RoundedProgressBar(
            prog_card,
            height=self.sp8,
            bg_outside=THEME.card_bg,
            track_color=THEME.progress_track,
            fill_color=THEME.progress_fill,
        )
        self.progress_bar.pack(fill=tk.X)

        # Karta 4: Log konzola
        log_card_outer, log_card = self._create_card(content, expand_inner=True)
        log_card_outer.pack(fill=tk.BOTH, expand=True)

        log_header = ttk.Frame(log_card, style="Card.TFrame")
        log_header.pack(fill=tk.X, pady=(0, self.sp8))
        ttk.Label(log_header, text="Priebeh sťahovania", style="Section.TLabel").pack(side=tk.LEFT)

        self.clear_log_btn = RoundedButton(
            log_header,
            text="Vymazať log",
            font=small_font,
            command=self._clear_log,
            radius=self.r_ctrl,
            pad_x=self.sp8,
            pad_y=self._s(4),
            bg_outside=THEME.card_bg,
            bg_norm=THEME.card_bg,
            bg_hover=THEME.secondary_bg,
            bg_press=THEME.secondary_hover,
            bg_dis=THEME.card_bg,
            fg_norm=THEME.text_muted,
            fg_dis=THEME.disabled_fg,
        )
        self.clear_log_btn.pack(side=tk.RIGHT)

        log_box = RoundedCard(
            log_card,
            radius=self.r_ctrl,
            pad=self.sp8,
            bg_outside=THEME.card_bg,
            fill=THEME.log_bg,
            border=THEME.card_border,
            expand_inner=True,
        )
        log_box.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(
            log_box.inner,
            height=8,
            state=tk.DISABLED,
            font=(self.mono_font, 9),
            bg=THEME.log_bg,
            fg=THEME.log_fg,
            insertbackground=THEME.log_fg,
            selectbackground=THEME.log_select,
            selectforeground="#FFFFFF",
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            wrap=tk.WORD,
            padx=self.sp8,
            pady=0,
        )
        log_scroll = ttk.Scrollbar(
            log_box.inner, orient=tk.VERTICAL, command=self.log_text.yview, style="Log.Vertical.TScrollbar"
        )
        self.log_text.configure(yscrollcommand=log_scroll.set)

        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.log_text.tag_config("TS", foreground=THEME.log_ts)
        self.log_text.tag_config("INFO", foreground=THEME.log_info)
        self.log_text.tag_config("SUCCESS", foreground=THEME.log_success)
        self.log_text.tag_config("WARNING", foreground=THEME.log_warning)
        self.log_text.tag_config("ERROR", foreground=THEME.log_error)

    def _set_state_pill(self, text: str, variant: str = "neutral") -> None:
        colors = {
            "neutral": (THEME.neutral_soft, THEME.neutral_text),
            "accent": (THEME.accent_soft, THEME.accent_text),
            "success": (THEME.success_soft, THEME.success_text),
            "warning": (THEME.warning_soft, THEME.warning_text),
            "danger": (THEME.danger_soft, THEME.danger_text),
        }
        fill, fg = colors.get(variant, colors["neutral"])
        self.state_pill.update_pill(text, fill=fill, fg=fg)

    def _update_stat_chips(self, successful: int, skipped: int, failed: int) -> None:
        self.stat_ok_lbl.update_pill(f"Stiahnuté: {successful}")
        self.stat_skip_lbl.update_pill(f"Preskočené: {skipped}")
        self.stat_fail_lbl.update_pill(f"Zlyhané: {failed}")

    def _attach_entry_context_menu(self, entry: "tk.Entry") -> None:
        menu = tk.Menu(
            entry,
            tearoff=0,
            font=(self.ui_font, 9),
            bg=THEME.card_bg,
            fg=THEME.text,
            activebackground=THEME.accent,
            activeforeground="#FFFFFF",
            bd=0,
        )
        menu.add_command(label="Vystrihnúť", command=lambda: entry.event_generate("<<Cut>>"))
        menu.add_command(label="Kopírovať", command=lambda: entry.event_generate("<<Copy>>"))
        menu.add_command(label="Vložiť", command=lambda: self._paste_into_entry(entry))
        menu.add_separator()
        menu.add_command(label="Vybrať všetko", command=lambda: entry.select_range(0, tk.END))

        def show_menu(event: "tk.Event") -> None:
            if str(entry.cget("state")) == "disabled":
                return
            entry.focus_set()
            if entry is self.url_entry and self._has_placeholder:
                self._clear_placeholder()
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        entry.bind("<Button-3>", show_menu)

    def _paste_into_entry(self, entry: "tk.Entry") -> None:
        if entry is self.url_entry and self._has_placeholder:
            self._clear_placeholder()
        entry.event_generate("<<Paste>>")

    def _set_placeholder(self) -> None:
        if not self.url_var.get().strip():
            self._has_placeholder = True
            self.url_var.set(URL_PLACEHOLDER)
            self.url_entry.configure(fg=THEME.placeholder)

    def _clear_placeholder(self) -> None:
        if self._has_placeholder:
            self._has_placeholder = False
            self.url_var.set("")
            self.url_entry.configure(fg=THEME.text)

    def _on_url_focus_in(self, _event: "tk.Event") -> None:
        self._clear_placeholder()
        self.url_box.set_border_color(THEME.input_focus)

    def _on_url_focus_out(self, _event: "tk.Event") -> None:
        self._set_placeholder()
        self.url_box.set_border_color(THEME.input_border)

    def _get_url_value(self) -> str:
        if self._has_placeholder:
            return ""
        return self.url_var.get().strip()

    def _paste_url(self) -> None:
        if self._is_running:
            return
        try:
            clip = self.root.clipboard_get().strip()
        except tk.TclError:
            return
        if clip:
            self._clear_placeholder()
            self.url_var.set(clip)
            self.url_entry.focus_set()
            self.url_entry.icursor(tk.END)

    def _clear_url(self) -> None:
        if self._is_running:
            return
        self._has_placeholder = False
        self.url_var.set("")
        self.url_entry.configure(fg=THEME.text)
        self.url_entry.focus_set()

    def _clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _choose_folder(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.folder_var.get() or os.getcwd())
        if chosen:
            self.folder_var.set(chosen)

    def _open_target_folder(self) -> None:
        target = (
            self.last_download_folder
            if (self.last_download_folder and os.path.isdir(self.last_download_folder))
            else self.folder_var.get().strip()
        )
        if not target or not open_folder_in_file_manager(target):
            messagebox.showinfo("Priečinok neexistuje", "Cieľový priečinok zatiaľ neexistuje.")

    def _set_running_state(self, running: bool) -> None:
        self._is_running = running
        state_inputs = tk.DISABLED if running else tk.NORMAL
        fill_input = THEME.input_disabled_bg if running else THEME.input_bg
        border_input = THEME.card_border if running else THEME.input_border

        self.start_btn.configure(state=state_inputs)
        self.browse_btn.configure(state=state_inputs)
        self.folder_entry.configure(state=state_inputs)
        self.url_entry.configure(state=state_inputs)
        self.paste_btn.configure(state=state_inputs)
        self.clear_url_btn.configure(state=state_inputs)
        self.chk_overwrite.configure(state=state_inputs)
        self.chk_keep_meta.configure(state=state_inputs)
        self.chk_debug_html.configure(state=state_inputs)
        self.strategy_combo.configure(state=tk.DISABLED if running else "readonly")
        self.stop_btn.configure(state=tk.NORMAL if running else tk.DISABLED)

        for box in (self.url_box, self.folder_box):
            box.set_fill_color(fill_input)
            box.set_border_color(border_input)

        if running:
            self._set_state_pill("● Sťahujem...", "accent")

    def _start_download(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            return

        url = self._get_url_value()
        valid, err = is_valid_input_url(url)
        if not valid:
            messagebox.showerror("Neplatná URL", err)
            return

        output_dir = self.folder_var.get().strip() or os.getcwd()
        strategy = self.strategy_map[self.strategy_var.get()]
        overwrite = self.overwrite_var.get()
        keep_meta = self.keep_meta_var.get()
        debug_html = self.debug_html_var.get()

        self._clear_log()
        self.progress_bar.set_progress(0, 100)
        self.progress_detail_var.set("0 / 0")
        self._update_stat_chips(0, 0, 0)
        self.status_var.set("Spúšťam...")

        self.stop_event.clear()
        self._set_running_state(True)

        self.worker_thread = threading.Thread(
            target=self._worker,
            args=(url, output_dir, strategy, overwrite, keep_meta, debug_html),
            daemon=True,
        )
        self.worker_thread.start()

    def _stop_download(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            self.stop_event.set()
            self.status_var.set("Zastavujem sťahovanie...")
            self._set_state_pill("● Zastavujem...", "warning")
            self.stop_btn.configure(state=tk.DISABLED)

    def _worker(
        self,
        url: str,
        output_dir: str,
        strategy: ScrapeStrategy,
        overwrite: bool,
        keep_meta: bool,
        debug_html: bool,
    ) -> None:
        try:
            engine = PodcastDownloaderEngine(
                stop_event=self.stop_event,
                status_cb=lambda msg: self.ui_queue.put(("status", msg)),
                progress_cb=lambda cur, tot, det: self.ui_queue.put(("progress", (cur, tot, det))),
                stats_cb=lambda tot, ok, skp, fail: self.ui_queue.put(("stats", (tot, ok, skp, fail))),
                low_disk_prompt_cb=self._ask_low_disk_from_thread,
            )
            summary = engine.run(
                input_url=url,
                output_base_dir=output_dir,
                strategy=strategy,
                overwrite_existing=overwrite,
                keep_metadata_files=keep_meta,
                save_debug_html=debug_html,
            )
            self.ui_queue.put(("done", summary))
        except Exception as exc:
            logging.error("Kritická chyba: %s", exc, exc_info=True)
            self.ui_queue.put(("error", str(exc)))

    def _ask_low_disk_from_thread(self, free_mb: float) -> bool:
        reply_event = threading.Event()
        holder = {"retry": False}
        self.ui_queue.put(("ask_disk", (free_mb, reply_event, holder)))
        reply_event.wait()
        return holder["retry"]

    def _append_log_line(self, level: str, msg: str) -> None:
        tag = level if level in ("INFO", "WARNING", "ERROR") else "INFO"
        if tag == "INFO" and "✓" in msg:
            tag = "SUCCESS"

        self.log_text.configure(state=tk.NORMAL)
        if len(msg) >= 11 and msg[2] == ":" and msg[5] == ":" and msg[8:11] == " - ":
            self.log_text.insert(tk.END, msg[:11], "TS")
            self.log_text.insert(tk.END, msg[11:] + "\n", tag)
        else:
            self.log_text.insert(tk.END, msg + "\n", tag)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _poll_queue(self) -> None:
        try:
            while True:
                event_type, payload = self.ui_queue.get_nowait()

                if event_type == "log":
                    level, msg = payload
                    self._append_log_line(level, msg)

                elif event_type == "status":
                    self.status_var.set(payload)

                elif event_type == "progress":
                    cur, tot, detail = payload
                    if tot > 0:
                        self.progress_bar.set_progress(cur, tot)
                    self.progress_detail_var.set(detail)

                elif event_type == "stats":
                    _tot, ok, skp, fail = payload
                    self._update_stat_chips(ok, skp, fail)

                elif event_type == "ask_disk":
                    free_mb, reply_event, holder = payload
                    holder["retry"] = messagebox.askyesno(
                        "Málo miesta na disku",
                        f"Voľné miesto na disku je len {free_mb:.1f} MB (minimum {CFG.MIN_DISK_SPACE_MB} MB).\n"
                        "Uvoľni miesto a klikni 'Áno' pre pokračovanie, alebo 'Nie' pre ukončenie.",
                    )
                    reply_event.set()

                elif event_type == "done":
                    summary: DownloadSummary = payload
                    self.last_download_folder = summary.download_folder
                    self._update_stat_chips(summary.successful, summary.skipped, summary.failed)
                    self._set_running_state(False)
                    if summary.cancelled:
                        self.status_var.set("Sťahovanie bolo zastavené.")
                        self._set_state_pill("● Zastavené", "warning")
                    elif summary.total == 0:
                        self.status_var.set("Neboli nájdené žiadne epizódy.")
                        self._set_state_pill("● Bez výsledku", "warning")
                        messagebox.showwarning(
                            "Žiadne epizódy",
                            "Nepodarilo sa nájsť žiadne epizódy.\n"
                            "Tip: Skontroluj zadanú URL podcastu alebo zapni 'Uložiť debug HTML'.",
                        )
                    else:
                        self.status_var.set("Hotovo!")
                        self._set_state_pill("● Hotovo", "success")
                        messagebox.showinfo(
                            "Sťahovanie dokončené",
                            f"Zdroj: {summary.source_used}\n"
                            f"Celkom epizód: {summary.total}\n"
                            f"Stiahnuté: {summary.successful}\n"
                            f"Preskočené: {summary.skipped}\n"
                            f"Zlyhané: {summary.failed}\n\n"
                            f"Priečinok: {summary.download_folder}",
                        )

                elif event_type == "error":
                    self._set_running_state(False)
                    self.status_var.set("Nastala chyba.")
                    self._set_state_pill("● Chyba", "danger")
                    messagebox.showerror(
                        "Chyba", f"Počas sťahovania nastala neočakávaná chyba:\n{payload}"
                    )

        except queue.Empty:
            pass

        self.root.after(100, self._poll_queue)

    def _on_close(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            if not messagebox.askyesno(
                "Ukončiť", "Sťahovanie ešte beží. Naozaj chceš program zavrieť?"
            ):
                return
            self.stop_event.set()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
