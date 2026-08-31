import argparse
import json
import os
import shutil
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import customtkinter as ctk
from tkinter import filedialog

# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent
INPUT_DIR = ROOT / "input"
OUTPUT_DIR = ROOT / "output"
CONFIG_PATH = ROOT / "config.json"
SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}

# CustomTkinter global appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# Brand colours
YT_RED    = "#FF0000"
YT_RED_DK = "#CC0000"
BG_DARK   = "#0F0F0F"
BG_PANEL  = "#1A1A1A"
BG_CARD   = "#222222"
BG_HOVER  = "#2A2A2A"
TEXT_PRI  = "#FFFFFF"
TEXT_SEC  = "#AAAAAA"
ACCENT    = YT_RED
BORDER    = "#333333"


# ──────────────────────────────────────────────────────────────────────────────
# Pipeline Logic  (unchanged from original)
# ──────────────────────────────────────────────────────────────────────────────

def load_config() -> Dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_config(data: Dict[str, Any]) -> None:
    with CONFIG_PATH.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def ensure_folders() -> None:
    INPUT_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)


def list_videos(input_dir: Path) -> List[Path]:
    if not input_dir.exists():
        return []
    return sorted(
        [p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS],
        key=lambda p: p.name.lower(),
    )


def build_title(video_path: Path, config: Dict[str, Any]) -> str:
    base_name = video_path.stem.replace("_", " ").replace("-", " ")
    prefix = config.get("title_prefix", "").strip()
    if prefix:
        return f"{prefix} {base_name}"
    return base_name


def build_description(video_path: Path, config: Dict[str, Any]) -> str:
    template = config.get("description_template", "")
    if not template:
        template = "Uploaded automatically from the videos folder.\n\nMore content coming soon."
    return template.replace("{{filename}}", video_path.stem)


def build_tags(config: Dict[str, Any]) -> List[str]:
    tags = config.get("tags", [])
    if not isinstance(tags, list):
        return []
    return [str(tag).strip() for tag in tags if str(tag).strip()]


def build_upload_payload(video_path: Path, config: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "title": build_title(video_path, config),
        "description": build_description(video_path, config),
        "tags": build_tags(config),
        "privacy": config.get("privacy", "private"),
        "category_id": config.get("category_id", "22"),
    }


def prepare_video(video_path: Path, output_dir: Path) -> Dict[str, Any]:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = output_dir / f"{timestamp}_{video_path.stem}{video_path.suffix}"
    shutil.copy2(video_path, destination)
    return {
        "source": str(video_path),
        "prepared": str(destination),
        "size_bytes": destination.stat().st_size,
    }


def create_thumbnail(video_path: Path, output_dir: Path) -> Optional[Path]:
    try:
        from PIL import Image
    except ImportError:
        return None
    thumbnail_path = output_dir / f"{video_path.stem}_thumbnail.png"
    image = Image.new("RGB", (1280, 720), color=(15, 23, 42))
    image.save(thumbnail_path)
    return thumbnail_path


def simulate_upload(video_path: Path, config: Dict[str, Any]) -> Dict[str, Any]:
    payload = build_upload_payload(video_path, config)
    if not config.get("upload", False):
        return {
            "status": "skipped",
            "reason": "upload disabled in config.json",
            "payload": payload,
        }
    return {"status": "ready", "payload": payload}


def run_pipeline(
    video_paths: Optional[List[Path]] = None,
    log_fn=None,
) -> List[Dict[str, Any]]:
    ensure_folders()
    config = load_config()
    if video_paths is None:
        video_paths = list_videos(INPUT_DIR)

    if not video_paths:
        return []

    results: List[Dict[str, Any]] = []
    for video_path in video_paths:
        if log_fn:
            log_fn(f"⚙  Processing: {video_path.name}")
        prepared = prepare_video(video_path, OUTPUT_DIR)
        thumbnail = create_thumbnail(video_path, OUTPUT_DIR) if config.get("thumbnail", False) else None
        upload_result = simulate_upload(video_path, config)

        result = {
            "filename": video_path.name,
            "title": build_title(video_path, config),
            "description": build_description(video_path, config),
            "tags": build_tags(config),
            "prepared_path": prepared["prepared"],
            "thumbnail_path": str(thumbnail) if thumbnail else None,
            "upload": upload_result,
        }
        results.append(result)
        if log_fn:
            status = upload_result.get("status", "unknown")
            log_fn(f"✅  Done — {video_path.name}  [{status}]")

    return results


# ──────────────────────────────────────────────────────────────────────────────
# Reusable UI helpers
# ──────────────────────────────────────────────────────────────────────────────

def _card(parent, **kwargs) -> ctk.CTkFrame:
    defaults = dict(fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER)
    defaults.update(kwargs)
    return ctk.CTkFrame(parent, **defaults)


def _label(parent, text, size=13, weight="normal", color=TEXT_PRI, **kwargs) -> ctk.CTkLabel:
    return ctk.CTkLabel(
        parent, text=text,
        font=ctk.CTkFont(family="Segoe UI", size=size, weight=weight),
        text_color=color, **kwargs,
    )


def _btn(parent, text, command, width=140, height=36, fg=ACCENT, hover=YT_RED_DK, **kwargs) -> ctk.CTkButton:
    return ctk.CTkButton(
        parent, text=text, command=command,
        width=width, height=height,
        fg_color=fg, hover_color=hover,
        font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
        corner_radius=8, **kwargs,
    )


# ──────────────────────────────────────────────────────────────────────────────
# Main Application
# ──────────────────────────────────────────────────────────────────────────────

class YoutubeAutomationApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("YouTube Automation")
        self.geometry("1050x660")
        self.minsize(900, 600)
        self._center_window()
        self.configure(fg_color=BG_DARK)

        # Try to set window icon
        try:
            self.iconbitmap(default="")
        except Exception:
            pass

        self._active_tab = "dashboard"
        self._video_path_var = ctk.StringVar(value="")
        self._log_lines: List[str] = []
        self._stats = {"ready": 0, "processed": 0, "output_mb": 0.0}

        self._refresh_stats()
        self._build_ui()
        self._show_tab("dashboard")

    # ── window helpers ──────────────────────────────────────────────────────

    def _center_window(self) -> None:
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - 1050) // 2
        y = (sh - 660) // 2
        self.geometry(f"1050x660+{x}+{y}")

    # ── stats ───────────────────────────────────────────────────────────────

    def _refresh_stats(self) -> None:
        ready = len(list_videos(INPUT_DIR))
        out_files = list(OUTPUT_DIR.iterdir()) if OUTPUT_DIR.exists() else []
        processed = len([f for f in out_files if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS])
        size = sum(f.stat().st_size for f in out_files if f.is_file()) / (1024 * 1024)
        self._stats = {"ready": ready, "processed": processed, "output_mb": size}

    # ── top-level layout ────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        # ── Sidebar ──────────────────────────────────────────────────────────
        self._sidebar = ctk.CTkFrame(self, width=220, fg_color=BG_PANEL, corner_radius=0)
        self._sidebar.pack(side="left", fill="y")
        self._sidebar.pack_propagate(False)

        # Logo area
        logo_frame = ctk.CTkFrame(self._sidebar, fg_color="transparent", height=80)
        logo_frame.pack(fill="x", padx=0, pady=0)
        logo_frame.pack_propagate(False)

        yt_badge = ctk.CTkLabel(
            logo_frame, text="▶",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color=ACCENT,
        )
        yt_badge.place(relx=0.18, rely=0.5, anchor="center")

        app_name = ctk.CTkLabel(
            logo_frame, text="YT Auto",
            font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"),
            text_color=TEXT_PRI,
        )
        app_name.place(relx=0.62, rely=0.5, anchor="center")

        divider = ctk.CTkFrame(self._sidebar, height=1, fg_color=BORDER)
        divider.pack(fill="x", padx=0)

        # Nav buttons
        self._nav_btns: Dict[str, ctk.CTkButton] = {}
        nav_items = [
            ("dashboard", "🏠  Dashboard"),
            ("upload",    "⬆  Upload"),
            ("settings",  "⚙  Settings"),
            ("logs",      "📋  Logs"),
        ]
        nav_frame = ctk.CTkFrame(self._sidebar, fg_color="transparent")
        nav_frame.pack(fill="both", expand=True, pady=(12, 0))

        for key, label in nav_items:
            btn = ctk.CTkButton(
                nav_frame, text=label,
                anchor="w",
                font=ctk.CTkFont(family="Segoe UI", size=13),
                fg_color="transparent",
                hover_color=BG_HOVER,
                text_color=TEXT_SEC,
                height=44,
                corner_radius=8,
                command=lambda k=key: self._show_tab(k),
            )
            btn.pack(fill="x", padx=10, pady=2)
            self._nav_btns[key] = btn

        # Version label at bottom
        _label(self._sidebar, "v2.0 — Desktop Edition", size=10, color=BORDER).pack(
            side="bottom", pady=10
        )

        # ── Main content area ─────────────────────────────────────────────
        self._content = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        self._content.pack(side="left", fill="both", expand=True)

        # Build all tab frames (hidden by default)
        self._tabs: Dict[str, ctk.CTkFrame] = {}
        for key in ("dashboard", "upload", "settings", "logs"):
            frame = ctk.CTkFrame(self._content, fg_color=BG_DARK, corner_radius=0)
            self._tabs[key] = frame

        self._build_dashboard(self._tabs["dashboard"])
        self._build_upload(self._tabs["upload"])
        self._build_settings(self._tabs["settings"])
        self._build_logs(self._tabs["logs"])

    # ── Tab switching ───────────────────────────────────────────────────────

    def _show_tab(self, key: str) -> None:
        self._active_tab = key
        for k, frame in self._tabs.items():
            if k == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        for k, btn in self._nav_btns.items():
            if k == key:
                btn.configure(fg_color=BG_CARD, text_color=TEXT_PRI)
            else:
                btn.configure(fg_color="transparent", text_color=TEXT_SEC)

        if key == "dashboard":
            self._refresh_stats()
            self._update_stat_cards()

    # ── Dashboard tab ───────────────────────────────────────────────────────

    def _build_dashboard(self, parent: ctk.CTkFrame) -> None:
        _label(parent, "Dashboard", size=22, weight="bold").pack(anchor="w", padx=30, pady=(28, 4))
        _label(parent, "Overview of your YouTube automation pipeline.", size=13, color=TEXT_SEC).pack(
            anchor="w", padx=30, pady=(0, 20)
        )

        # Stat cards row
        cards_frame = ctk.CTkFrame(parent, fg_color="transparent")
        cards_frame.pack(fill="x", padx=30)

        self._stat_cards: Dict[str, dict] = {}
        stat_defs = [
            ("ready",     "Videos Ready",    "🎬", "#FF6B35"),
            ("processed", "Processed",        "✅", "#00C896"),
            ("output_mb", "Output Size (MB)", "💾", "#5B6EF5"),
        ]
        for col, (key, title, icon, color) in enumerate(stat_defs):
            card = _card(cards_frame)
            card.grid(row=0, column=col, padx=8, pady=0, sticky="nsew")
            cards_frame.grid_columnconfigure(col, weight=1)

            ctk.CTkLabel(card, text=icon, font=ctk.CTkFont(size=28)).pack(anchor="w", padx=18, pady=(18, 4))
            val_lbl = _label(card, "0", size=28, weight="bold", color=color)
            val_lbl.pack(anchor="w", padx=18, pady=(0, 2))
            _label(card, title, size=12, color=TEXT_SEC).pack(anchor="w", padx=18, pady=(0, 18))

            self._stat_cards[key] = {"value_label": val_lbl}

        # Quick-action buttons
        _label(parent, "Quick Actions", size=15, weight="bold").pack(anchor="w", padx=30, pady=(28, 10))
        qa_frame = ctk.CTkFrame(parent, fg_color="transparent")
        qa_frame.pack(fill="x", padx=30)

        _btn(qa_frame, "⬆  Upload Tab", lambda: self._show_tab("upload"), width=160).pack(side="left", padx=(0, 10))
        _btn(
            qa_frame, "📂  Open Output", self._open_output_folder,
            width=160, fg=BG_CARD, hover=BG_HOVER,
        ).pack(side="left", padx=(0, 10))
        _btn(
            qa_frame, "🔄  Refresh Stats", self._on_refresh_dashboard,
            width=160, fg=BG_CARD, hover=BG_HOVER,
        ).pack(side="left")

        # Info card
        info = _card(parent, fg_color="#1A1A2E", border_color="#5B6EF5")
        info.pack(fill="x", padx=30, pady=(28, 0))
        _label(info, "💡  Tip", size=13, weight="bold", color="#5B6EF5").pack(anchor="w", padx=16, pady=(14, 2))
        _label(
            info,
            "Drop video files into the  input/  folder, then use the Upload tab to process them.\n"
            "Configure title, description, tags and privacy in the Settings tab.",
            size=12, color=TEXT_SEC, wraplength=640, justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 14))

    def _update_stat_cards(self) -> None:
        for key, info in self._stat_cards.items():
            val = self._stats.get(key, 0)
            display = f"{val:.1f}" if isinstance(val, float) else str(val)
            info["value_label"].configure(text=display)

    def _on_refresh_dashboard(self) -> None:
        self._refresh_stats()
        self._update_stat_cards()
        self._log(f"📊  Stats refreshed at {datetime.now().strftime('%H:%M:%S')}")

    # ── Upload tab ──────────────────────────────────────────────────────────

    def _build_upload(self, parent: ctk.CTkFrame) -> None:
        _label(parent, "Upload", size=22, weight="bold").pack(anchor="w", padx=30, pady=(28, 4))
        _label(parent, "Process a single video or everything in the input folder.", size=13, color=TEXT_SEC).pack(
            anchor="w", padx=30, pady=(0, 20)
        )

        # File picker card
        picker_card = _card(parent)
        picker_card.pack(fill="x", padx=30, pady=(0, 16))

        _label(picker_card, "Select Video File", size=13, weight="bold").pack(anchor="w", padx=18, pady=(16, 8))

        row = ctk.CTkFrame(picker_card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 16))

        self._file_entry = ctk.CTkEntry(
            row,
            textvariable=self._video_path_var,
            placeholder_text="No file selected — or leave blank to use input/ folder…",
            fg_color=BG_DARK, border_color=BORDER,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            height=38,
        )
        self._file_entry.pack(side="left", fill="x", expand=True)

        _btn(row, "Browse…", self._choose_file, width=110, height=38).pack(side="left", padx=(10, 0))

        # Batch mode card
        batch_card = _card(parent)
        batch_card.pack(fill="x", padx=30, pady=(0, 20))

        batch_row = ctk.CTkFrame(batch_card, fg_color="transparent")
        batch_row.pack(fill="x", padx=18, pady=14)

        _label(batch_row, "Batch mode (process entire input/ folder)", size=13).pack(side="left")
        self._batch_switch = ctk.CTkSwitch(
            batch_row, text="", width=46, height=24,
            fg_color=BORDER, progress_color=ACCENT,
        )
        self._batch_switch.pack(side="right")

        # Progress bar
        self._progress_var = ctk.DoubleVar(value=0)
        self._progress_bar = ctk.CTkProgressBar(
            parent, variable=self._progress_var,
            fg_color=BG_CARD, progress_color=ACCENT,
            height=6, corner_radius=3,
        )
        self._progress_bar.pack(fill="x", padx=30, pady=(0, 10))

        # Status label
        self._upload_status = _label(parent, "", size=12, color=TEXT_SEC)
        self._upload_status.pack(anchor="w", padx=30, pady=(0, 14))

        # Action buttons
        btn_row = ctk.CTkFrame(parent, fg_color="transparent")
        btn_row.pack(fill="x", padx=30)

        self._process_btn = _btn(btn_row, "⬆  Process Video", self._on_process_video, width=180)
        self._process_btn.pack(side="left", padx=(0, 12))

        _btn(
            btn_row, "📂  Open Output", self._open_output_folder,
            width=160, fg=BG_CARD, hover=BG_HOVER,
        ).pack(side="left")

    def _choose_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select a video file",
            filetypes=[("Video files", "*.mp4 *.mov *.mkv *.avi *.webm"), ("All files", "*.*")],
        )
        if path:
            self._video_path_var.set(path)
            self._batch_switch.deselect()

    def _on_process_video(self) -> None:
        self._process_btn.configure(state="disabled", text="Processing…")
        self._progress_var.set(0)
        self._upload_status.configure(text="Starting…", text_color=TEXT_SEC)
        self._log("─" * 48)

        batch_mode = self._batch_switch.get()
        chosen = self._video_path_var.get().strip()

        if batch_mode or not chosen:
            video_paths = list_videos(INPUT_DIR)
            if not video_paths:
                self._upload_status.configure(text="⚠  No videos found in input/ folder.", text_color="#FF6B35")
                self._process_btn.configure(state="normal", text="⬆  Process Video")
                return
        else:
            p = Path(chosen)
            if not p.exists() or not p.is_file():
                self._upload_status.configure(text="⚠  File not found.", text_color=YT_RED)
                self._process_btn.configure(state="normal", text="⬆  Process Video")
                return
            video_paths = [p]

        def worker():
            try:
                total = len(video_paths)
                for i, vp in enumerate(video_paths, 1):
                    self._log(f"⚙  Processing ({i}/{total}): {vp.name}")
                    run_pipeline([vp], log_fn=self._log)
                    self._progress_var.set(i / total)
                    self._upload_status.configure(
                        text=f"✅  Processed {i}/{total} — {vp.name}",
                        text_color="#00C896",
                    )
                self._refresh_stats()
                self._log(f"🎉  All {total} video(s) processed successfully.")
                self._upload_status.configure(
                    text=f"🎉  Done! {total} video(s) processed.",
                    text_color="#00C896",
                )
            except Exception as exc:
                self._log(f"❌  Error: {exc}")
                self._upload_status.configure(text=f"❌  Error: {exc}", text_color=YT_RED)
            finally:
                self._process_btn.configure(state="normal", text="⬆  Process Video")

        threading.Thread(target=worker, daemon=True).start()

    # ── Settings tab ────────────────────────────────────────────────────────

    def _build_settings(self, parent: ctk.CTkFrame) -> None:
        _label(parent, "Settings", size=22, weight="bold").pack(anchor="w", padx=30, pady=(28, 4))
        _label(parent, "Edit your automation config without touching config.json directly.", size=13, color=TEXT_SEC).pack(
            anchor="w", padx=30, pady=(0, 20)
        )

        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent", scrollbar_button_color=BORDER)
        scroll.pack(fill="both", expand=True, padx=30, pady=(0, 20))

        cfg = load_config()

        # Helper to make a labelled field
        def field(label, widget_fn):
            row = ctk.CTkFrame(scroll, fg_color="transparent")
            row.pack(fill="x", pady=6)
            _label(row, label, size=12, color=TEXT_SEC).pack(anchor="w", pady=(0, 4))
            w = widget_fn(row)
            w.pack(fill="x")
            return w

        def entry(parent_row, value="", placeholder=""):
            e = ctk.CTkEntry(
                parent_row, fg_color=BG_CARD, border_color=BORDER,
                font=ctk.CTkFont(family="Segoe UI", size=12), height=36,
                placeholder_text=placeholder,
            )
            e.insert(0, value)
            return e

        def textbox(parent_row, value=""):
            tb = ctk.CTkTextbox(
                parent_row, fg_color=BG_CARD, border_color=BORDER,
                font=ctk.CTkFont(family="Segoe UI", size=12), height=90, border_width=1,
            )
            tb.insert("1.0", value)
            return tb

        self._s_prefix = field(
            "Title Prefix  (prepended to every video title)",
            lambda p: entry(p, cfg.get("title_prefix", ""), "e.g. 'My Channel |'"),
        )
        self._s_desc = field(
            "Description Template  (use {{filename}} as placeholder)",
            lambda p: textbox(p, cfg.get("description_template", "")),
        )
        self._s_tags = field(
            "Tags  (comma-separated)",
            lambda p: entry(p, ", ".join(cfg.get("tags", [])), "e.g. gaming, tutorial, vlog"),
        )

        # Privacy dropdown
        priv_row = ctk.CTkFrame(scroll, fg_color="transparent")
        priv_row.pack(fill="x", pady=6)
        _label(priv_row, "Privacy", size=12, color=TEXT_SEC).pack(anchor="w", pady=(0, 4))
        self._s_privacy = ctk.CTkOptionMenu(
            priv_row,
            values=["private", "unlisted", "public"],
            fg_color=BG_CARD, button_color=BORDER, button_hover_color=BG_HOVER,
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self._s_privacy.set(cfg.get("privacy", "private"))
        self._s_privacy.pack(fill="x")

        # Toggle switches
        toggles = ctk.CTkFrame(scroll, fg_color="transparent")
        toggles.pack(fill="x", pady=(12, 0))

        def switch_row(label, current_val):
            r = ctk.CTkFrame(toggles, fg_color=BG_CARD, corner_radius=8)
            r.pack(fill="x", pady=4)
            _label(r, label, size=12).pack(side="left", padx=14, pady=12)
            sw = ctk.CTkSwitch(r, text="", fg_color=BORDER, progress_color=ACCENT, width=46, height=24)
            if current_val:
                sw.select()
            sw.pack(side="right", padx=14)
            return sw

        self._s_upload = switch_row("Enable upload (set to true to actually upload)", cfg.get("upload", False))
        self._s_thumb  = switch_row("Generate thumbnail", cfg.get("thumbnail", False))

        # Save button
        _btn(scroll, "💾  Save Settings", self._save_settings, width=180).pack(anchor="w", pady=(20, 0))

        self._settings_status = _label(scroll, "", size=12, color="#00C896")
        self._settings_status.pack(anchor="w", pady=(8, 0))

    def _save_settings(self) -> None:
        cfg = load_config()
        cfg["title_prefix"]          = self._s_prefix.get().strip()
        cfg["description_template"]  = self._s_desc.get("1.0", "end-1c").strip()
        raw_tags                      = self._s_tags.get().strip()
        cfg["tags"]                  = [t.strip() for t in raw_tags.split(",") if t.strip()] if raw_tags else []
        cfg["privacy"]               = self._s_privacy.get()
        cfg["upload"]                = bool(self._s_upload.get())
        cfg["thumbnail"]             = bool(self._s_thumb.get())
        save_config(cfg)
        self._settings_status.configure(text="✅  Settings saved!", text_color="#00C896")
        self._log("💾  Settings saved.")

    # ── Logs tab ────────────────────────────────────────────────────────────

    def _build_logs(self, parent: ctk.CTkFrame) -> None:
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.pack(fill="x", padx=30, pady=(28, 0))

        _label(header, "Logs", size=22, weight="bold").pack(side="left")
        _btn(
            header, "🗑  Clear", self._clear_logs,
            width=100, height=32, fg=BG_CARD, hover=BG_HOVER,
        ).pack(side="right")

        _label(parent, "Real-time pipeline activity log.", size=13, color=TEXT_SEC).pack(
            anchor="w", padx=30, pady=(4, 16)
        )

        self._log_box = ctk.CTkTextbox(
            parent,
            fg_color=BG_CARD, border_color=BORDER, border_width=1,
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color=TEXT_PRI,
            state="disabled",
            corner_radius=10,
        )
        self._log_box.pack(fill="both", expand=True, padx=30, pady=(0, 20))

    def _log(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}]  {message}"
        self._log_lines.append(line)

        def _update():
            self._log_box.configure(state="normal")
            self._log_box.insert("end", line + "\n")
            self._log_box.see("end")
            self._log_box.configure(state="disabled")

        try:
            self.after(0, _update)
        except Exception:
            pass

    def _clear_logs(self) -> None:
        self._log_lines.clear()
        self._log_box.configure(state="normal")
        self._log_box.delete("1.0", "end")
        self._log_box.configure(state="disabled")

    # ── Utilities ───────────────────────────────────────────────────────────

    def _open_output_folder(self) -> None:
        OUTPUT_DIR.mkdir(exist_ok=True)
        if sys.platform.startswith("win"):
            os.startfile(OUTPUT_DIR)  # type: ignore[attr-defined]
        else:
            os.system(f'xdg-open "{OUTPUT_DIR}"')


# ──────────────────────────────────────────────────────────────────────────────
# CLI entry-point
# ──────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="YouTube automation desktop app")
    parser.add_argument("--cli", action="store_true", help="Run without opening the GUI")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.cli:
        results = run_pipeline()
        if not results:
            print("No video files found.")
        else:
            print(f"Processed {len(results)} video(s).")
        return

    ensure_folders()
    app = YoutubeAutomationApp()
    app.mainloop()


if __name__ == "__main__":
    main()
