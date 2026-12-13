# Muse dolphin widget (prototype for Windows) v4
#
# - Drag to move; click the dolphin to open/close the chat bubble
# - Type text and press Enter: copies text and opens Muse (Ctrl+V to paste)
# - Paste an image with Ctrl+V in the input, or use the image button;
#   the image path is appended to the copied text so Muse can read it
#   through the ArcGIS bridge
# - Right-click -> 設定 for font size, widget size, position, always-on-top.
#   Settings are saved to muse_widget_config.json next to this file.
#
# Run with ArcGIS Pro's pythonw.exe (tkinter + Pillow included).

import base64
import io
import json
import math
import ctypes
import os
import socket
import sys
import time
import tempfile
import threading
import urllib.parse
import urllib.request
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import filedialog

MUSE_URL = "https://muse.ai"
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 8765
UPDATE_PORT = 8767
UPDATE_TOKEN = ""  # company edition: update receiver disabled
TRANSPARENT = "#010203"
CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "muse_widget_config.json"
)

DEFAULT_CONFIG = {
    "font_size": 11,
    "bubble_font": 11,
    "chat_font": 11,
    "clock_font": 13,
    "temp_font": 13,
    "status_font": 9,
    "commute_font": 10,
    "scale": 100,          # percent
    "position": "右下",     # 右下 / 右上 / 左下 / 左上 / 自由
    "x": None,
    "y": None,
    "topmost": True,
    "auto_paste": True,    # simulate Ctrl+V after opening Muse
    "auto_send": True,     # then simulate Enter
    "paste_delay": 3,      # seconds to wait for the page to load
    "home_place": "",      # e.g. 東京都中央区
    "work_place": "",      # e.g. 神奈川県横浜市
    "weather_mode": "自動",  # 自動 / 自宅 / 仕事場
    "weather_dx": 0,       # weather icon offset, draggable with the mouse
    "weather_dy": 0,
    "dolphin_dx": 0,       # dolphin offset, draggable with the mouse
    "dolphin_dy": 0,
    "character": "イルカ",  # イルカ / Muse / 猫
    "clock_dx": 0,
    "clock_dy": 0,
    "temp_dx": 0,
    "temp_dy": 0,
    "bg_dx": 0,
    "bg_dy": 0,
    "chat_dx": 0,
    "status_dx": 0,
    "status_dy": 0,
    "chat_dy": 0,
    "display_scale": 100,  # legacy combined size (%)
    "dolphin_scale": 100,  # character size (%)
    "weather_scale": 100,  # weather background size (%)
    "show_frame": True,
    "commute_from": "",
    "commute_to": "",
    "commute_line_ids": [22, 48, 134],
    "ai_service": "Copilot",
    "ai_url": "https://m365.cloud.microsoft/chat",
}

# Yahoo!路線情報 diainfo id -> (group, name, line color, short label)
LINE_CATALOG = {
    21: ("JR", "山手線", "#9acd32", "山手"), 22: ("JR", "京浜東北根岸線", "#00b2e5", "京浜"),
    25: ("JR", "湘南新宿ライン", "#e21f26", "湘南"), 27: ("JR", "東海道本線[東京～熱海]", "#f68b1e", "東海"),
    29: ("JR", "横須賀線", "#007ac0", "横須"), 31: ("JR", "横浜線", "#8fc31f", "横浜"),
    38: ("JR", "中央線(快速)[東京～高尾]", "#f15a22", "中央"), 40: ("JR", "中央総武線(各停)", "#ffd400", "総武"),
    48: ("JR", "高崎線", "#f68b1e", "高崎"), 50: ("JR", "埼京川越線[羽沢横浜国大～川越]", "#00ac9b", "埼京"),
    57: ("JR", "常磐線(快速)[品川～取手]", "#00b261", "常磐"), 58: ("JR", "常磐線(各停)", "#00b261", "常各"),
    61: ("JR", "総武線(快速)[東京～千葉]", "#007ac0", "総快"), 69: ("JR", "京葉線", "#c9242f", "京葉"),
    71: ("JR", "武蔵野線", "#f15a22", "武蔵"), 627: ("JR", "上野東京ライン", "#f68b1e", "上東"),
    77: ("私鉄", "東武スカイツリーライン", "#0f6cc3", "東武"), 82: ("私鉄", "東武東上線", "#0f6cc3", "東上"),
    84: ("私鉄", "西武池袋線・秩父線", "#00a7db", "西武"), 86: ("私鉄", "西武新宿線", "#00a7db", "西新"),
    96: ("私鉄", "京成本線", "#005aaa", "京成"), 98: ("私鉄", "京成押上線", "#005aaa", "押上"),
    102: ("私鉄", "京王線", "#dd0077", "京王"), 108: ("私鉄", "京王井の頭線", "#dd0077", "井頭"),
    109: ("私鉄", "小田急小田原線", "#2288cc", "小田"), 112: ("私鉄", "東急東横線", "#da0442", "東横"),
    113: ("私鉄", "東急目黒線", "#009bbf", "目黒"), 114: ("私鉄", "東急田園都市線", "#20a288", "田園"),
    115: ("私鉄", "東急大井町線", "#f18c43", "大井"), 120: ("私鉄", "京急本線", "#e60012", "京急"),
    125: ("私鉄", "相鉄線", "#0068b7", "相鉄"), 401: ("私鉄", "みなとみらい線", "#09357f", "みな"),
    412: ("私鉄", "つくばエクスプレス線", "#000098", "TX"), 143: ("私鉄", "埼玉高速鉄道線", "#7ab8e6", "埼高"),
    144: ("私鉄", "りんかい線", "#00418e", "りん"),
    132: ("地下鉄", "東京メトロ銀座線", "#ff9500", "銀座"), 133: ("地下鉄", "東京メトロ丸ノ内線", "#f62e36", "丸内"),
    134: ("地下鉄", "東京メトロ日比谷線", "#b5b5ac", "日比"), 135: ("地下鉄", "東京メトロ東西線", "#009bbf", "東西"),
    136: ("地下鉄", "東京メトロ千代田線", "#00bb85", "千代"), 137: ("地下鉄", "東京メトロ有楽町線", "#c1a470", "有楽"),
    138: ("地下鉄", "東京メトロ半蔵門線", "#8f76d6", "半蔵"), 139: ("地下鉄", "東京メトロ南北線", "#00ac9b", "南北"),
    540: ("地下鉄", "東京メトロ副都心線", "#9c5e31", "副都"), 128: ("地下鉄", "都営浅草線", "#e85298", "浅草"),
    129: ("地下鉄", "都営三田線", "#0079c2", "三田"), 130: ("地下鉄", "都営新宿線", "#6cbb5a", "新宿"),
    131: ("地下鉄", "都営大江戸線", "#b6007a", "大江"),
}
TRAIN_ASSETS = {22: "train_keihin", 48: "train_takasaki", 134: "train_hibiya"}
TRAIN_ASSETS.update({i: f"train_{i}" for i in LINE_CATALOG if i not in TRAIN_ASSETS})

MESSAGES = [
    "何かお手伝いしましょうか？",
    "ArcGISの作業、任せてください。",
    "クリックでチャットが開きます。",
    "今日もいい地図を作りましょう。",
]


def load_config():
    config = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            config.update(json.load(fh))
    except Exception:
        pass
    return config


def save_config(config):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(config, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


class DolphinWidget:
    BASE_WIDTH = 320
    BASE_HEIGHT = 310

    def __init__(self):
        self.config = load_config()
        self.root = tk.Tk()
        self.root.title("Muse")
        self.root.overrideredirect(True)
        try:
            self.root.attributes("-transparentcolor", TRANSPARENT)
        except tk.TclError:
            pass
        self.root.configure(bg=TRANSPARENT)

        # Speech bubble
        self.bubble = tk.Label(
            self.root, text=self._greeting(), bg="#ffffff", fg="#222222",
            justify="left", padx=12, pady=10, relief="solid", borderwidth=1,
        )

        # Faint frame showing the whole widget area (toggle in settings)
        self.frame_box = tk.Frame(
            self.root, bg=TRANSPARENT, highlightthickness=1,
            highlightbackground="#b8c4cc", highlightcolor="#b8c4cc",
        )
        # Grab handle: drag this to move the whole widget
        self.handle = tk.Label(
            self.root, text="✥", bg="#fff8ec", fg="#8a7a63",
            relief="solid", borderwidth=1, cursor="fleur", padx=4, pady=1,
        )
        self.handle.bind("<ButtonPress-1>", self._on_handle_press)
        self.handle.bind("<B1-Motion>", self._on_handle_drag)
        self.handle.bind("<ButtonRelease-1>", self._on_handle_release)
        self.handle.bind("<Button-3>", self._show_menu)
        self._handle_offset = None

        # Chat input row
        self.chat_frame = tk.Frame(
            self.root, bg="#ffffff", relief="solid", borderwidth=1
        )
        self.chat_entry = tk.Entry(self.chat_frame, relief="flat")
        self.chat_entry.pack(side="left", fill="x", expand=True, padx=8, pady=8)
        self.chat_entry.bind("<Return>", lambda _e: self.send_chat())
        self.chat_entry.bind("<Escape>", lambda _e: self.toggle_chat(False))
        self.chat_entry.bind("<Control-v>", self._on_paste)
        self.image_button = tk.Button(
            self.chat_frame, text="画像", command=self.pick_image,
            relief="flat", bg="#eef4ea",
        )
        self.image_button.pack(side="right", padx=2, pady=4)
        self.send_button = tk.Button(
            self.chat_frame, text="送信", command=self.send_chat,
            relief="flat", bg="#e8f2fb",
        )
        self.send_button.pack(side="right", padx=4, pady=4)
        self._chat_open = False
        self._image_path = None
        self._thumb = None
        self.thumb_label = tk.Label(self.root, bg=TRANSPARENT)

        # Dolphin canvas
        self.canvas = tk.Canvas(
            self.root, bg=TRANSPARENT, highlightthickness=0, cursor="hand2"
        )

        # Weather (icon + temperature, from Open-Meteo)
        self.weather_label = tk.Label(
            self.root, text="", fg="#222222", bg="#ffffff", padx=8, pady=3,
            relief="solid", borderwidth=1,
        )
        self._weather_text = ""
        self._weather_code = None
        self._train_status = {}
        self._bridge_ok = None
        self._status_bbox = None
        self._commute_bbox = None
        self._status_dragging = None
        self._train_bboxes = []
        self._weather_temp = None
        self._wind_ms = None
        self._precip_mm = None
        self._weather_bbox = None
        self._weather_drag = None
        self._dolphin_drag = None
        self._dolphin_bbox = None
        self._clock_bbox = None
        self._temp_bbox = None
        self._pill_drag = None
        self._bg_bbox = None
        self._bg_drag = None
        self._asset_cache = {}
        self._chat_drag = None

        # Bridge status
        self.status_dot = tk.Label(
            self.root, text="\u25CF", fg="#999999", bg=TRANSPARENT
        )
        self.status_text = tk.Label(
            self.root, text="ブリッジ確認中…", fg="#222222", bg="#ffffff",
            padx=6, pady=2,
        )

        self.status_button = tk.Button(
            self.root, text="● ブリッジ未起動", relief="flat", bd=1,
            bg="#ffffff", fg="#222222", padx=6, pady=2, cursor="fleur")
        self.commute_button = tk.Button(
            self.root, text="通勤情報", relief="flat", bd=1,
            bg="#e8f5e9", fg="#1b5e20", padx=8, pady=3, cursor="hand2",
            font=("Yu Gothic UI", 10, "bold"),
            command=lambda: webbrowser.open("https://transit.yahoo.co.jp/diainfo/area/4"))
        self._status_btn_drag = None
        self.status_button.bind("<ButtonPress-1>", self._on_status_btn_press)
        self.status_button.bind("<B1-Motion>", self._on_status_btn_drag)
        self.status_button.bind("<ButtonRelease-1>", self._on_status_btn_release)
        self._drag_offset = None
        self._moved = False
        self._status_drag = None
        for widget in (self.status_dot, self.status_text):
            widget.bind("<ButtonPress-1>", self._on_status_press)
            widget.bind("<B1-Motion>", self._on_status_drag)
            widget.bind("<ButtonRelease-1>", self._on_status_release)
            widget.bind("<Button-3>", self._show_menu)
        for widget in (self.canvas, self.bubble):
            widget.bind("<ButtonPress-1>", self._on_press)
            widget.bind("<B1-Motion>", self._on_drag)
            widget.bind("<ButtonRelease-1>", self._on_release)
            widget.bind("<Button-3>", self._show_menu)

        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="AIを開く", command=self.open_muse)
        self.menu.add_command(label="設定…", command=self.open_settings)
        self.menu.add_command(label="ブリッジ状態を再確認", command=self.check_bridge)
        self.menu.add_command(label="チャットを開く", command=lambda: self.toggle_chat(True))
        self.menu.add_command(label="位置をリセット", command=self.reset_positions)
        self.menu.add_separator()
        self.menu.add_command(label="終了", command=self.root.destroy)

        self._bob_phase = 0
        self._message_index = 0
        self._settings_window = None
        self.apply_config(move=True)
        self.root.after(250, self._bob)
        self.root.after(30000, self._rotate_message)
        self.check_bridge()
        self.refresh_weather()
        self.refresh_trains()
        self._start_update_server()

    # ---------- layout / config ----------
    def _s(self, value):
        return int(value * self.config["scale"] / 100)

    def _cs(self, value):
        """Scale for the dolphin/weather display area."""
        return int(value * self.config["scale"] / 100
                   * int(self.config.get("display_scale", 100)) / 100)

    def _layout_size(self):
        """Outer frame grows with the largest font so text never clips."""
        fonts = [int(self.config.get(k, d)) for k, d in (
            ("bubble_font", 11), ("chat_font", 11), ("clock_font", 13),
            ("temp_font", 13), ("status_font", 9), ("commute_font", 10))]
        over = max(0, max(fonts) - 13)
        bubble_h = max(58, int(fonts[0] * 3.4))
        chat_h = max(44, int(fonts[1] * 2.8))
        width = self.BASE_WIDTH + over * 12
        height = self.BASE_HEIGHT + 92 * ((sum(1 for v in getattr(self, '_train_status', {}).values() if v in ('遅延', '見合わせ')) + 2) // 3) + (bubble_h - 58) + (chat_h - 44) + over * 6
        return width, height, bubble_h, chat_h

    def apply_config(self, move=False):
        base_font = int(self.config.get("font_size", 11))
        font = ("Yu Gothic UI", int(self.config.get("bubble_font", base_font)))
        small = ("Yu Gothic UI", max(8, int(self.config.get("chat_font", base_font)) - 2))
        self.bubble.configure(font=font, wraplength=self._s(self._layout_size()[0] - 50))
        self.chat_entry.configure(
            font=("Yu Gothic UI", int(self.config.get("chat_font", base_font))))
        self.image_button.configure(font=small)
        self.send_button.configure(font=small)
        self.status_dot.configure(font=font)
        self.status_text.configure(font=("Yu Gothic UI", int(self.config.get("status_font", 9))))
        self.root.attributes("-topmost", bool(self.config["topmost"]))

        base_w, base_h, bubble_h, chat_h = self._layout_size()
        width, height = self._s(base_w), self._s(base_h)
        if move:
            x, y = self._position_xy(width, height)
        else:
            x, y = self.root.winfo_x(), self.root.winfo_y()
        x = max(0, min(x, self.root.winfo_screenwidth() - width))
        y = max(0, min(y, self.root.winfo_screenheight() - height - 48))
        self.root.geometry(f"{width}x{height}+{x}+{y}")

        chat_x = self._s(15 + int(self.config.get("chat_dx", 0)))
        chat_y = self._s(10 + int(self.config.get("chat_dy", 0)))
        self.bubble.place(x=chat_x, y=chat_y,
                          width=width - self._s(30), height=self._s(bubble_h))
        if self._chat_open:
            self.chat_frame.place(x=chat_x, y=height - self._s(chat_h + 8),
                                  width=width - self._s(30), height=self._s(chat_h))
        canvas_y = self._s(16 + bubble_h)
        self.canvas.configure(width=width, height=height - canvas_y)
        self.canvas.place(x=0, y=canvas_y)
        self.weather_label.place_forget()
        self.status_dot.place_forget()
        self.status_text.place_forget()
        canvas_y0 = self._s(16 + bubble_h)
        self.status_button.place(
            x=self._cs(18 + int(self.config.get("status_dx", 0))),
            y=canvas_y0 + self._cs(168 + int(self.config.get("status_dy", 0))))
        self.status_button.lift()
        self.commute_button.place(x=width - self._s(96), y=canvas_y0 + self._cs(168))
        self.commute_button.lift()
        self._draw_dolphin(0)
        if self.config.get("show_frame", True):
            self.frame_box.place(x=1, y=1, width=width - 2, height=height - 2)
            self.frame_box.lower()
        else:
            self.frame_box.place_forget()
        self.handle.configure(font=("Yu Gothic UI", max(10, int(self.config["font_size"]))))
        self.handle.place(x=width - self._s(30), y=self._s(2))
        self.bubble.lift()
        if self._chat_open:
            self.chat_frame.lift()
        self.handle.lift()

    def _position_xy(self, width, height):
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        pos = self.config["position"]
        if pos == "自由" and self.config["x"] is not None:
            return int(self.config["x"]), int(self.config["y"])
        margin_x, margin_top, margin_bottom = 40, 40, 90
        x = margin_x if pos in ("左下", "左上") else screen_w - width - margin_x
        y = margin_top if pos in ("右上", "左上") else screen_h - height - margin_bottom
        return x, y

    # ---------- settings window ----------
    def open_settings(self):
        if self._settings_window is not None and self._settings_window.winfo_exists():
            self._settings_window.lift()
            return
        win = tk.Toplevel(self.root)
        self._settings_window = win
        win.title("Muse ウィジェット設定（通勤経路入り）")
        win.attributes("-topmost", True)
        win.geometry("640x820")
        win.resizable(True, True)
        win.minsize(520, 480)

        bubble_font_var = tk.IntVar(value=int(self.config.get("bubble_font", self.config.get("font_size", 11))))
        chat_font_var = tk.IntVar(value=int(self.config.get("chat_font", self.config.get("font_size", 11))))
        clock_font_var = tk.IntVar(value=int(self.config.get("clock_font", 13)))
        temp_font_var = tk.IntVar(value=int(self.config.get("temp_font", 13)))
        status_font_var = tk.IntVar(value=int(self.config.get("status_font", 9)))
        commute_font_var = tk.IntVar(value=int(self.config.get("commute_font", 10)))
        scale_var = tk.IntVar(value=int(self.config["scale"]))
        dolphin_var = tk.IntVar(value=int(self.config.get("dolphin_scale", self.config.get("display_scale", 100))))
        wscale_var = tk.IntVar(value=int(self.config.get("weather_scale", self.config.get("display_scale", 100))))
        pos_var = tk.StringVar(value=self.config["position"])
        top_var = tk.BooleanVar(value=bool(self.config["topmost"]))
        frame_var = tk.BooleanVar(value=bool(self.config.get("show_frame", True)))
        paste_var = tk.BooleanVar(value=bool(self.config.get("auto_paste", True)))
        send_var = tk.BooleanVar(value=bool(self.config.get("auto_send", True)))
        delay_var = tk.IntVar(value=int(self.config.get("paste_delay", 3)))
        home_var = tk.StringVar(value=self.config.get("home_place", ""))
        work_var = tk.StringVar(value=self.config.get("work_place", ""))
        weather_var = tk.StringVar(value=self.config.get("weather_mode", "自動"))
        character_var = tk.StringVar(value=self.config.get("character", "イルカ"))
        commute_from_var = tk.StringVar(value=self.config.get("commute_from", ""))
        commute_to_var = tk.StringVar(value=self.config.get("commute_to", ""))
        selected_lines = list(self.config.get("commute_line_ids", [22, 48, 134]))
        ai_var = tk.StringVar(value=self.config.get("ai_service", "Muse"))
        ai_url_var = tk.StringVar(value=self.config.get("ai_url", "https://muse.ai"))
        AI_URLS = {"Muse": "https://muse.ai",
                   "Copilot": "https://m365.cloud.microsoft/chat",
                   "ChatGPT": "https://chatgpt.com",
                   "Gemini": "https://gemini.google.com"}

        def apply_live(*_args):
            self.config["bubble_font"] = bubble_font_var.get()
            self.config["chat_font"] = chat_font_var.get()
            self.config["clock_font"] = clock_font_var.get()
            self.config["temp_font"] = temp_font_var.get()
            self.config["status_font"] = status_font_var.get()
            self.config["commute_font"] = commute_font_var.get()
            self.config["scale"] = scale_var.get()
            self.config["dolphin_scale"] = dolphin_var.get()
            self.config["weather_scale"] = wscale_var.get()
            self.config["position"] = pos_var.get()
            self.config["topmost"] = top_var.get()
            self.config["show_frame"] = frame_var.get()
            self.config["auto_paste"] = paste_var.get()
            self.config["auto_send"] = send_var.get()
            self.config["paste_delay"] = delay_var.get()
            self.config["home_place"] = home_var.get().strip()
            self.config["work_place"] = work_var.get().strip()
            self.config["weather_mode"] = weather_var.get()
            self.config["character"] = character_var.get()
            self.config["commute_from"] = commute_from_var.get().strip()
            self.config["commute_to"] = commute_to_var.get().strip()
            self.config["commute_line_ids"] = list(selected_lines)
            self.config["ai_service"] = ai_var.get()
            self.config["ai_url"] = ai_url_var.get().strip() or AI_URLS.get(ai_var.get(), MUSE_URL)
            self.apply_config(move=True)

        F = ("Yu Gothic UI", 10)
        FB = ("Yu Gothic UI", 10, "bold")
        scroll_canvas = tk.Canvas(win, highlightthickness=0)
        scroll_bar = tk.Scrollbar(win, orient="vertical", command=scroll_canvas.yview)
        outer = tk.Frame(scroll_canvas, padx=14, pady=10)
        outer.bind("<Configure>",
                   lambda e: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all")))
        scroll_canvas.create_window((0, 0), window=outer, anchor="nw", width=610)
        scroll_canvas.configure(yscrollcommand=scroll_bar.set)
        scroll_canvas.pack(side="left", fill="both", expand=True)
        scroll_bar.pack(side="right", fill="y")
        win.bind_all("<MouseWheel>",
                     lambda e: scroll_canvas.yview_scroll(-int(e.delta / 120), "units"))

        def number_row(parent, label, var, low, high, r):
            tk.Label(parent, text=label, font=F).grid(
                row=r, column=0, sticky="w", padx=(8, 12), pady=4)
            entry_var = tk.StringVar(value=str(var.get()))

            def sync_entry(*_a):
                entry_var.set(str(var.get()))

            def commit_entry(*_a):
                try:
                    value = int(entry_var.get())
                except ValueError:
                    sync_entry()
                    return
                var.set(max(low, min(high, value)))
                sync_entry()
                apply_live()

            var.trace_add("write", sync_entry)
            entry = tk.Entry(parent, textvariable=entry_var, width=7,
                             font=F, justify="center")
            entry.grid(row=r, column=1, sticky="e", padx=(0, 8), pady=4)
            entry.bind("<Return>", commit_entry)
            entry.bind("<FocusOut>", commit_entry)

        # 大きさ / 文字サイズ side by side
        top = tk.Frame(outer)
        top.pack(fill="x")
        size_box = tk.LabelFrame(top, text="大きさ", font=FB, padx=6, pady=6)
        size_box.pack(side="left", fill="y", padx=(0, 10))
        font_box = tk.LabelFrame(top, text="文字サイズ", font=FB, padx=6, pady=6)
        font_box.pack(side="left", fill="y")
        number_row(size_box, "ウィジェット (%)", scale_var, 70, 160, 0)
        number_row(size_box, "イルカ (%)", dolphin_var, 40, 180, 1)
        number_row(size_box, "天気 (%)", wscale_var, 40, 180, 2)
        number_row(font_box, "吹き出し", bubble_font_var, 8, 32, 0)
        number_row(font_box, "チャット", chat_font_var, 8, 32, 1)
        number_row(font_box, "日付時刻", clock_font_var, 8, 32, 2)
        number_row(font_box, "気温・風", temp_font_var, 8, 32, 3)
        number_row(font_box, "ブリッジ状態", status_font_var, 7, 24, 4)
        number_row(font_box, "通勤情報", commute_font_var, 7, 24, 5)

        # 表示
        view_box = tk.LabelFrame(outer, text="表示", font=FB, padx=10, pady=8)
        view_box.pack(fill="x", pady=(12, 0))
        tk.Label(view_box, text="表示位置", font=F).grid(row=0, column=0, sticky="w", pady=4)
        pos_frame = tk.Frame(view_box)
        pos_frame.grid(row=0, column=1, sticky="w", padx=(16, 0))
        for label in ("右下", "右上", "左下", "左上", "自由"):
            tk.Radiobutton(pos_frame, text=label, value=label, variable=pos_var,
                           command=apply_live, font=F).pack(side="left")
        tk.Label(view_box, text="「自由」はドラッグした場所を覚えます",
                 font=("Yu Gothic UI", 8), fg="#666666").grid(
                     row=1, column=1, sticky="w", padx=(16, 0))
        tk.Label(view_box, text="キャラクター", font=F).grid(row=2, column=0, sticky="w", pady=4)
        char_frame = tk.Frame(view_box)
        char_frame.grid(row=2, column=1, sticky="w", padx=(16, 0))
        for label in ("イルカ", "Muse", "猫"):
            tk.Radiobutton(char_frame, text=label, value=label, variable=character_var,
                           command=apply_live, font=F).pack(side="left")
        tk.Checkbutton(view_box, text="常に手前に表示", variable=top_var,
                       command=apply_live, font=F).grid(row=3, column=0, columnspan=2, sticky="w", pady=2)
        tk.Checkbutton(view_box, text="外枠を薄く表示", variable=frame_var,
                       command=apply_live, font=F).grid(row=4, column=0, columnspan=2, sticky="w", pady=2)

        # 送信
        send_box = tk.LabelFrame(outer, text="送信", font=FB, padx=10, pady=8)
        send_box.pack(fill="x", pady=(12, 0))
        tk.Checkbutton(send_box, text="送信時に自動で貼り付ける (Ctrl+V)", variable=paste_var,
                       command=apply_live, font=F).pack(anchor="w", pady=2)
        tk.Checkbutton(send_box, text="貼り付け後に自動で送信する (Enter)", variable=send_var,
                       command=apply_live, font=F).pack(anchor="w", pady=2)
        delay_frame = tk.Frame(send_box)
        delay_frame.pack(anchor="w", pady=2)
        number_row(delay_frame, "貼り付けまでの待ち時間 (秒)", delay_var, 1, 10, 0)

        # AI
        ai_box = tk.LabelFrame(outer, text="使用するAI", font=FB, padx=10, pady=8)
        ai_box.pack(fill="x", pady=(12, 0))
        ai_row = tk.Frame(ai_box)
        ai_row.pack(anchor="w")
        def pick_ai():
            if ai_var.get() in AI_URLS:
                ai_url_var.set(AI_URLS[ai_var.get()])
            apply_live()
        for label in ("Muse", "Copilot", "ChatGPT", "Gemini", "カスタム"):
            tk.Radiobutton(ai_row, text=label, value=label, variable=ai_var,
                           command=pick_ai, font=F).pack(side="left")
        url_row = tk.Frame(ai_box)
        url_row.pack(anchor="w", pady=(4, 0))
        tk.Label(url_row, text="URL", font=F).pack(side="left")
        tk.Entry(url_row, textvariable=ai_url_var, font=F, width=42).pack(side="left", padx=(8, 0))

        # 通勤経路
        commute_box = tk.LabelFrame(outer, text="通勤経路", font=FB, padx=10, pady=8)
        commute_box.pack(fill="x", pady=(12, 0))
        tk.Label(commute_box, text="出発駅", font=F).grid(row=0, column=0, sticky="w", pady=4)
        tk.Entry(commute_box, textvariable=commute_from_var, font=F, width=14).grid(
            row=0, column=1, sticky="w", padx=(12, 8), pady=4)
        tk.Label(commute_box, text="→ 到着駅", font=F).grid(row=0, column=2, sticky="w", pady=4)
        tk.Entry(commute_box, textvariable=commute_to_var, font=F, width=14).grid(
            row=0, column=3, sticky="w", padx=(12, 0), pady=4)
        lines_label = tk.Label(commute_box, font=F, wraplength=430, justify="left")
        lines_label.grid(row=1, column=0, columnspan=4, sticky="w", pady=4)

        def refresh_lines_label():
            names = [LINE_CATALOG[i][1] for i in selected_lines if i in LINE_CATALOG]
            lines_label.configure(text="路線：" + ("、".join(names) if names else "未選択"))

        def open_line_picker():
            picker = tk.Toplevel(win)
            picker.title("通勤路線を選ぶ")
            picker.attributes("-topmost", True)
            picker.geometry("520x560")
            tk.Label(picker, text="使う路線にチェックしてください（最大6路線）",
                     font=FB).pack(anchor="w", padx=12, pady=8)
            canvas = tk.Canvas(picker, highlightthickness=0)
            scroll = tk.Scrollbar(picker, orient="vertical", command=canvas.yview)
            inner = tk.Frame(canvas)
            inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.create_window((0, 0), window=inner, anchor="nw")
            canvas.configure(yscrollcommand=scroll.set)
            canvas.pack(side="left", fill="both", expand=True, padx=(12, 0))
            scroll.pack(side="right", fill="y")
            vars_by_id = {}
            for group in ("JR", "私鉄", "地下鉄"):
                tk.Label(inner, text=group, font=FB).pack(anchor="w", pady=(10, 2))
                grid = tk.Frame(inner)
                grid.pack(anchor="w")
                items = [(i, v) for i, v in LINE_CATALOG.items() if v[0] == group]
                for n, (line_id, (_g, name, color, _short)) in enumerate(items):
                    var = tk.BooleanVar(value=line_id in selected_lines)
                    vars_by_id[line_id] = var
                    tk.Checkbutton(grid, text=name, variable=var, font=F,
                                   fg=color).grid(row=n // 2, column=n % 2, sticky="w", padx=6, pady=2)

            def apply_picker():
                chosen = [i for i, v in vars_by_id.items() if v.get()]
                # keep catalog order, cap at 6
                chosen = [i for i in LINE_CATALOG if i in chosen][:6]
                selected_lines.clear()
                selected_lines.extend(chosen)
                refresh_lines_label()
                apply_live()
                self.refresh_trains()
                picker.destroy()

            tk.Button(picker, text="この路線で決定", command=apply_picker,
                      font=F, width=18).pack(pady=10)

        tk.Button(commute_box, text="路線を選ぶ…", command=open_line_picker,
                  font=F).grid(row=2, column=0, sticky="w", pady=4)
        refresh_lines_label()


        # 天気
        weather_box = tk.LabelFrame(outer, text="天気", font=FB, padx=10, pady=8)
        weather_box.pack(fill="x", pady=(12, 0))
        tk.Label(weather_box, text="自宅（県・市町村）", font=F).grid(row=0, column=0, sticky="w", pady=4)
        tk.Entry(weather_box, textvariable=home_var, font=F, width=24).grid(
            row=0, column=1, sticky="w", padx=(16, 0), pady=4)
        tk.Label(weather_box, text="仕事場（県・市町村）", font=F).grid(row=1, column=0, sticky="w", pady=4)
        tk.Entry(weather_box, textvariable=work_var, font=F, width=24).grid(
            row=1, column=1, sticky="w", padx=(16, 0), pady=4)
        tk.Label(weather_box, text="表示先", font=F).grid(row=2, column=0, sticky="w", pady=4)
        weather_frame = tk.Frame(weather_box)
        weather_frame.grid(row=2, column=1, sticky="w", padx=(16, 0))
        for label in ("自動", "自宅", "仕事場"):
            tk.Radiobutton(weather_frame, text=label, value=label, variable=weather_var,
                           font=F).pack(side="left")
        tk.Label(weather_box,
                 text="例：東京都中央区／神奈川県横浜市。「自動」は平日8〜18時に仕事場、それ以外は自宅です。",
                 font=("Yu Gothic UI", 8), fg="#666666", wraplength=420, justify="left").grid(
                     row=3, column=0, columnspan=2, sticky="w", pady=(2, 0))

        def save_and_close():
            apply_live()
            if self.config["position"] == "自由":
                self.config["x"] = self.root.winfo_x()
                self.config["y"] = self.root.winfo_y()
            save_config(self.config)
            self.refresh_weather()
            self.refresh_trains()
            self.bubble.configure(text="設定を保存しました。")
            win.destroy()

        def reset_defaults():
            bubble_font_var.set(DEFAULT_CONFIG["bubble_font"])
            chat_font_var.set(DEFAULT_CONFIG["chat_font"])
            clock_font_var.set(DEFAULT_CONFIG["clock_font"])
            temp_font_var.set(DEFAULT_CONFIG["temp_font"])
            status_font_var.set(DEFAULT_CONFIG["status_font"])
            commute_font_var.set(DEFAULT_CONFIG["commute_font"])
            scale_var.set(DEFAULT_CONFIG["scale"])
            dolphin_var.set(DEFAULT_CONFIG["dolphin_scale"])
            wscale_var.set(DEFAULT_CONFIG["weather_scale"])
            pos_var.set(DEFAULT_CONFIG["position"])
            top_var.set(DEFAULT_CONFIG["topmost"])
            frame_var.set(DEFAULT_CONFIG["show_frame"])
            paste_var.set(DEFAULT_CONFIG["auto_paste"])
            send_var.set(DEFAULT_CONFIG["auto_send"])
            delay_var.set(DEFAULT_CONFIG["paste_delay"])
            home_var.set(DEFAULT_CONFIG["home_place"])
            work_var.set(DEFAULT_CONFIG["work_place"])
            weather_var.set(DEFAULT_CONFIG["weather_mode"])
            character_var.set(DEFAULT_CONFIG["character"])
            commute_from_var.set(DEFAULT_CONFIG["commute_from"])
            commute_to_var.set(DEFAULT_CONFIG["commute_to"])
            selected_lines.clear()
            selected_lines.extend(DEFAULT_CONFIG["commute_line_ids"])
            refresh_lines_label()
            apply_live()

        button_frame = tk.Frame(outer)
        button_frame.pack(pady=(14, 2))
        tk.Button(button_frame, text="保存して閉じる", command=save_and_close,
                  font=("Yu Gothic UI", 10), width=16).pack(side="left", padx=6)
        tk.Button(button_frame, text="初期値に戻す", command=reset_defaults,
                  font=("Yu Gothic UI", 10), width=14).pack(side="left", padx=6)
        tk.Button(button_frame, text="閉じる", command=win.destroy,
                  font=("Yu Gothic UI", 10), width=10).pack(side="left", padx=6)

    # ---------- drawing ----------
    def _asset(self, name, width):
        """Load a transparent PNG from the assets folder next to this file,
        resized to width. Cached; returns None if missing (drawn fallback)."""
        key = (name, width)
        if key in self._asset_cache:
            return self._asset_cache[key]
        image = None
        try:
            from PIL import Image, ImageTk
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "assets", name + ".png")
            pil = Image.open(path).convert("RGBA")
            height = max(1, int(pil.height * width / pil.width))
            image = ImageTk.PhotoImage(pil.resize((width, height), Image.LANCZOS))
        except Exception:
            image = None
        self._asset_cache[key] = image
        return image

    def _draw_dolphin(self, dy):
        c = self.canvas
        c.delete("all")
        s = self._cs
        ox = 150 + int(self.config.get("dolphin_dx", 0))
        oy = 12 + int(self.config.get("dolphin_dy", 0)) + dy

        def X(v):
            return s(ox + v)

        def Y(v):
            return s(oy + v)

        self._draw_weather_background()
        # soft ground shadow (a few nested ovals, no image work)
        for i, shade in enumerate(("#d8dee3", "#c3ccd3", "#aeb9c2")):
            c.create_oval(X(28 + i * 7), Y(90 + i), X(122 - i * 7), Y(100 - i),
                          fill=shade, outline="")
        character = self.config.get("character", "イルカ")
        asset_name = {"イルカ": "dolphin", "Muse": "muse", "猫": "cat"}.get(character)
        asset = self._asset(asset_name, max(20, int(s(150) * int(self.config.get("dolphin_scale", 100)) / 100))) if asset_name else None
        if asset is not None:
            sway = round(3 * math.sin(self._bob_phase * math.pi / 18)) if character == "Muse" else 0
            c.create_image(s(ox + 75 + sway), s(oy + 48), image=asset)
        elif character == "Muse":
            self._draw_muse_character(c, X, Y)
        elif character == "猫":
            self._draw_cat(c, X, Y)
        else:
            self._draw_dolphin_body(c, X, Y)
        self._draw_wind_rain(ox, oy)
        self._dolphin_bbox = (s(ox), s(oy), s(ox + 150), s(oy + 95))
        self._draw_pills()
        self._draw_trains()
        self._draw_status()

    def _draw_dolphin_body(self, c, X, Y):
        c.create_oval(X(15), Y(35), X(120), Y(85),
                      fill="#5aa9e6", outline="#2f6fb2", width=2)
        c.create_oval(X(22), Y(38), X(112), Y(72), fill="#7dbdea", outline="")
        c.create_oval(X(30), Y(40), X(95), Y(60), fill="#a5d4f5", outline="")
        c.create_oval(X(35), Y(58), X(115), Y(88), fill="#dff1fd", outline="")
        c.create_arc(X(28), Y(38), X(105), Y(66), start=25, extent=110,
                     style="arc", outline="#ffffff", width=3)
        c.create_polygon(X(112), Y(52), X(145), Y(60), X(112), Y(68),
                         fill="#5aa9e6", outline="#2f6fb2", width=2)
        c.create_polygon(X(18), Y(55), X(2), Y(38), X(6), Y(62), X(2), Y(82),
                         fill="#5aa9e6", outline="#2f6fb2", width=2)
        c.create_polygon(X(58), Y(38), X(75), Y(16), X(84), Y(40),
                         fill="#2f6fb2", outline="#2f6fb2")
        c.create_oval(X(55), Y(72), X(85), Y(92), fill="#2f6fb2", outline="")
        if self._bob_phase % 45 in (0, 1):
            c.create_line(X(98), Y(54), X(106), Y(54), fill="#123", width=2)
        else:
            c.create_oval(X(98), Y(50), X(106), Y(58), fill="#123", outline="")
            c.create_oval(X(100), Y(51), X(102), Y(53), fill="#ffffff", outline="")
        c.create_arc(X(100), Y(56), X(124), Y(74), start=200, extent=110,
                     style="arc", outline="#123", width=2)

    def _draw_muse_character(self, c, X, Y):
        # Cream hooded blob like the Muse avatar, swaying side to side
        # like the browser animation: the hood moves a little, the face
        # a little more, which reads as a gentle head tilt.
        sway = 3 * math.sin(self._bob_phase * math.pi / 18)
        face = sway * 1.8

        def H(v):  # hood
            return X(v + sway)

        def F(v):  # face
            return X(v + face)

        c.create_oval(H(35), Y(2), H(115), Y(95), fill="#f3e7d7", outline="#d9c6ac", width=2)
        c.create_polygon(H(35), Y(60), H(115), Y(60), X(122), Y(95), X(28), Y(95),
                         fill="#f3e7d7", outline="#d9c6ac", width=2)
        c.create_oval(H(42), Y(6), H(104), Y(88), fill="#f8efe0", outline="")
        c.create_oval(F(48), Y(18), F(102), Y(62), fill="#ffe9d2", outline="#e8d3b8")
        c.create_arc(H(44), Y(8), H(106), Y(70), start=30, extent=100,
                     style="arc", outline="#ffffff", width=3)
        if self._bob_phase % 45 in (0, 1):  # blink
            c.create_line(F(60), Y(42), F(67), Y(42), fill="#222222", width=2)
            c.create_line(F(84), Y(42), F(91), Y(42), fill="#222222", width=2)
        else:
            c.create_oval(F(60), Y(38), F(67), Y(46), fill="#222222", outline="")
            c.create_oval(F(84), Y(38), F(91), Y(46), fill="#222222", outline="")
            c.create_oval(F(62), Y(39), F(64), Y(41), fill="#ffffff", outline="")
            c.create_oval(F(86), Y(39), F(88), Y(41), fill="#ffffff", outline="")
        c.create_oval(F(52), Y(47), F(62), Y(54), fill="#f6c6b8", outline="")
        c.create_oval(F(89), Y(47), F(99), Y(54), fill="#f6c6b8", outline="")
        c.create_arc(F(68), Y(42), F(83), Y(56), start=200, extent=140,
                     style="arc", outline="#222222", width=2)

    def _draw_cat(self, c, X, Y):
        c.create_polygon(X(45), Y(28), X(52), Y(4), X(68), Y(20),
                         fill="#f2b25c", outline="#c9852f", width=2)
        c.create_polygon(X(105), Y(28), X(98), Y(4), X(82), Y(20),
                         fill="#f2b25c", outline="#c9852f", width=2)
        c.create_oval(X(38), Y(16), X(112), Y(88), fill="#f7c47c", outline="#c9852f", width=2)
        c.create_oval(X(46), Y(20), X(100), Y(66), fill="#fad49a", outline="")
        c.create_arc(X(46), Y(20), X(104), Y(72), start=30, extent=100,
                     style="arc", outline="#fff3dd", width=3)
        if self._bob_phase % 45 in (0, 1):
            c.create_line(X(56), Y(47), X(64), Y(47), fill="#222222", width=2)
            c.create_line(X(86), Y(47), X(94), Y(47), fill="#222222", width=2)
        else:
            c.create_oval(X(56), Y(42), X(64), Y(52), fill="#222222", outline="")
            c.create_oval(X(86), Y(42), X(94), Y(52), fill="#222222", outline="")
            c.create_oval(X(58), Y(43), X(60), Y(45), fill="#ffffff", outline="")
            c.create_oval(X(88), Y(43), X(90), Y(45), fill="#ffffff", outline="")
        c.create_polygon(X(72), Y(58), X(78), Y(58), X(75), Y(63),
                         fill="#e58aa5", outline="#e58aa5")
        c.create_arc(X(63), Y(56), X(75), Y(68), start=200, extent=140,
                     style="arc", outline="#222222", width=2)
        c.create_arc(X(75), Y(56), X(87), Y(68), start=200, extent=140,
                     style="arc", outline="#222222", width=2)
        for yy in (54, 62):
            c.create_line(X(40), Y(yy), X(58), Y(yy + 2), fill="#c9852f", width=1)
            c.create_line(X(110), Y(yy), X(92), Y(yy + 2), fill="#c9852f", width=1)

    def _draw_wind_rain(self, ox, oy):
        """Wind as flowing ~ lines by the dolphin (more/faster = stronger),
        rain/snow streaks whose count follows precipitation intensity."""
        c = self.canvas
        s = self._cs
        code = self._weather_code
        phase = self._bob_phase
        # rain / snow streaks
        if code is not None and code >= 51:
            precip = self._precip_mm or 0
            count = 6 if precip < 0.5 else 12 if precip < 2 else 20 if precip < 5 else 30
            snow = code in (71, 73, 75, 77, 85, 86)
            for i in range(count):
                x = ox - 30 + (i * 37) % 210
                speed = 2 if snow else 7
                y = (i * 23 + phase * speed) % 220
                if snow:
                    c.create_oval(s(x), s(y), s(x + 4), s(y + 4), fill="#ffffff", outline="#bcd9ef")
                else:
                    c.create_line(s(x), s(y), s(x - 3), s(y + 11),
                                  fill="#5aa9e6", width=max(1, s(2)))
        # leaves flying with the wind
        wind = self._wind_ms or 0
        count = 2 if wind < 2 else 4 if wind < 5 else 7 if wind < 8 else 10
        width = self._layout_size()[0]
        speed = 25 + wind * 22
        colors = ("#7fb069", "#a3b18a", "#e9c46a", "#f4a261")
        for i in range(count):
            span = width + 60
            x = ((time.time() * speed * (0.8 + (i % 3) * 0.15) + i * span / count) % span) - 30
            y = 25 + (i * 37) % 130 + 10 * math.sin(time.time() * 2.2 + i * 1.7)
            ang = time.time() * (2 + wind * 0.7) + i
            dx, dy = 9 * math.cos(ang), 5 * math.sin(ang)
            c.create_polygon(s(x - dx), s(y - dy), s(x), s(y - 6), s(x + dx), s(y + dy),
                             s(x), s(y + 6), fill=colors[i % len(colors)],
                             outline="#588157", width=1, smooth=True)
            c.create_line(s(x - dx), s(y - dy), s(x + dx), s(y + dy),
                          fill="#588157", width=1)

    def _draw_weather_background(self):
        """Large, soft weather icon behind the character, like a backdrop."""
        code = self._weather_code
        if code is None:
            return
        c = self.canvas
        s = self._cs
        cx = 225 + int(self.config.get('bg_dx', 0))
        cy = 38 + int(self.config.get('bg_dy', 0))
        self._bg_bbox = (s(cx - 80), s(cy - 55), s(cx + 85), s(cy + 60))
        if code in (0, 1, 2):
            asset_name = "weather_sun"
        elif code in (71, 73, 75, 77, 85, 86):
            asset_name = "weather_snow"
        elif code >= 95:
            asset_name = "weather_thunder"
        elif code in (3, 45, 48):
            asset_name = "weather_cloud"
        else:
            asset_name = "weather_rain"
        asset = self._asset(asset_name, max(20, int(s(185) * int(self.config.get("weather_scale", 100)) / 100)))
        if asset is not None:
            c.create_image(s(cx), s(cy), image=asset)
            return

        def sun(dx, dy, r):
            for k in range(8):
                a = k * math.pi / 4
                c.create_line(s(cx + dx + (r + 4) * math.cos(a)),
                              s(cy + dy + (r + 4) * math.sin(a)),
                              s(cx + dx + (r + 13) * math.cos(a)),
                              s(cy + dy + (r + 13) * math.sin(a)),
                              fill="#f6c453", width=max(3, s(4)))
            c.create_oval(s(cx + dx - r), s(cy + dy - r), s(cx + dx + r), s(cy + dy + r),
                          fill="#ffe08a", outline="#f2b93b", width=2)

        def cloud(dx, dy, fill="#f4f8fb", outline="#b9cddd"):
            c.create_oval(s(cx + dx - 62), s(cy + dy - 14), s(cx + dx + 2), s(cy + dy + 34),
                          fill=fill, outline=outline)
            c.create_oval(s(cx + dx - 34), s(cy + dy - 42), s(cx + dx + 34), s(cy + dy + 20),
                          fill=fill, outline=outline)
            c.create_oval(s(cx + dx + 2), s(cy + dy - 18), s(cx + dx + 66), s(cy + dy + 34),
                          fill=fill, outline=outline)
            c.create_rectangle(s(cx + dx - 56), s(cy + dy + 8), s(cx + dx + 60), s(cy + dy + 34),
                               fill=fill, outline="")
            c.create_line(s(cx + dx - 56), s(cy + dy + 34), s(cx + dx + 60), s(cy + dy + 34),
                          fill=outline, width=1)

        if code == 0:
            sun(0, -14, 32)
        elif code in (1, 2):
            sun(-38, -28, 24)
            cloud(14, 6)
        elif code == 3:
            cloud(0, 0, fill="#e9eff5", outline="#a7bccd")
        elif code in (45, 48):
            cloud(0, -12, fill="#e9eff5", outline="#a7bccd")
            for i in range(3):
                c.create_line(s(cx - 38), s(cy + 34 + i * 10), s(cx + 38), s(cy + 34 + i * 10),
                              fill="#a7bccd", width=max(3, s(4)))
        elif code in (71, 73, 75, 77, 85, 86):
            cloud(0, -10)
            for dx in (-26, 0, 26):
                c.create_text(s(cx + dx), s(cy + 42), text="❄", fill="#7dbdea",
                              font=("Yu Gothic UI", max(14, s(18))))
        elif code >= 95:
            cloud(0, -10, fill="#e2eaf1", outline="#93aabd")
            c.create_polygon(s(cx + 6), s(cy + 24), s(cx - 12), s(cy + 54),
                             s(cx + 1), s(cy + 54), s(cx - 6), s(cy + 72),
                             s(cx + 20), s(cy + 38), s(cx + 7), s(cy + 38),
                             fill="#ffd23e", outline="#e0a800")
        else:  # rain
            cloud(0, -10)
            for dx in (-26, 0, 26):
                c.create_line(s(cx + dx), s(cy + 30), s(cx + dx - 8), s(cy + 52),
                              fill="#5aa9e6", width=max(3, s(4)))

    def _commute_ids(self):
        ids = [i for i in self.config.get("commute_line_ids", [22, 48, 134])
               if i in LINE_CATALOG]
        return ids or [22, 48, 134]

    def _draw_trains(self):
        c = self.canvas
        s = self._cs
        width = self._layout_size()[0]
        self._train_bboxes = []
        shown = [i for i in self._commute_ids()
                 if self._train_status.get(i) in ("遅延", "見合わせ")]
        for n, line_id in enumerate(shown):
            _group, name, color, short = LINE_CATALOG[line_id]
            row, col = divmod(n, 3)
            in_row = min(3, len(shown) - row * 3)
            cx = int(width * (col + 0.5) / in_row)
            y = 218 + row * 92
            status = self._train_status.get(line_id, "?")
            ring = "#f97316" if status == "遅延" else "#e5484d"
            asset = self._asset(TRAIN_ASSETS[line_id], s(64)) if line_id in TRAIN_ASSETS else None
            if asset is not None:
                c.create_image(s(cx), s(y), image=asset)
            else:
                c.create_oval(s(cx - 30), s(y - 30), s(cx + 30), s(y + 30),
                              fill=color, outline="#ffffff", width=2)
                c.create_text(s(cx), s(y), text=short, fill="#ffffff",
                              font=("Yu Gothic UI", max(10, s(13)), "bold"))
            c.create_oval(s(cx - 34), s(y - 34), s(cx + 34), s(y + 34),
                          outline=ring, width=max(3, s(4)))
            c.create_oval(s(cx + 20), s(y - 38), s(cx + 38), s(y - 20),
                          fill=ring, outline="#ffffff", width=2)
            label = name.replace("東京メトロ", "").split("[")[0]
            c.create_text(s(cx), s(y + 44), text=label, fill="#333333",
                          font=("Yu Gothic UI", max(8, s(9)), "bold"))
            word = "遅延あり" if status == "遅延" else "運転見合わせ"
            c.create_text(s(cx), s(y + 58), text=word, fill=ring,
                          font=("Yu Gothic UI", max(8, s(9)), "bold"))
            self._train_bboxes.append((line_id, s(cx - 36), s(y - 36), s(cx + 36), s(y + 66)))

    def refresh_trains(self):
        ids = self._commute_ids()

        def fetch():
            status = {}
            try:
                req = urllib.request.Request(
                    "https://transit.yahoo.co.jp/diainfo/area/4",
                    headers={"User-Agent": "Mozilla/5.0"})
                html_text = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "ignore")
                import re as _re
                text = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", html_text))
                for line_id in ids:
                    name = LINE_CATALOG[line_id][1]
                    found = "?"
                    for m in _re.finditer(_re.escape(name), text):
                        chunk = text[m.start():m.start() + 60]
                        if "平常運転" in chunk:
                            found = "平常"
                            break
                        if "運転見合わせ" in chunk:
                            found = "見合わせ"
                            break
                        if "列車遅延" in chunk or "遅延" in chunk:
                            found = "遅延"
                            break
                    status[line_id] = found
            except Exception:
                status = {i: "?" for i in ids}
            self.root.after(0, self._show_trains, status)

        threading.Thread(target=fetch, daemon=True).start()
        self.root.after(5 * 60 * 1000, self.refresh_trains)

    def _show_trains(self, status):
        changed = status != self._train_status
        self._train_status = status
        if changed:
            self.apply_config()
        self._draw_dolphin(round(3 * math.sin(self._bob_phase * math.pi / 12)))
        if changed and not self._chat_open:
            bad = [LINE_CATALOG[i][1].replace("東京メトロ", "").split("[")[0]
                   for i, v in status.items() if v in ("遅延", "見合わせ")]
            if bad:
                self.bubble.configure(text="・".join(bad) + "に遅れ・見合わせがあります。")

    def _draw_status(self):
        self._status_bbox = None
        self._commute_bbox = None
        # refresh button labels/colors
        self.status_button.configure(
            font=("Yu Gothic UI", int(self.config.get("status_font", 9))))
        self.commute_button.configure(
            font=("Yu Gothic UI", int(self.config.get("commute_font", 10)), "bold"))
        if self._bridge_ok:
            self.status_button.configure(text="● ArcGISブリッジ接続中", fg="#1b5e20")
        elif self._bridge_ok is False:
            self.status_button.configure(text="● ブリッジ未起動", fg="#555555")
        vals = list(self._train_status.values())
        if "見合わせ" in vals:
            self.commute_button.configure(bg="#fdecea", fg="#b4232a")
        elif "遅延" in vals:
            self.commute_button.configure(bg="#fff3e0", fg="#e65100")
        elif vals:
            self.commute_button.configure(bg="#e8f5e9", fg="#1b5e20")

    def _on_status_btn_press(self, event):
        self._status_btn_drag = (event.x_root - self.status_button.winfo_x(),
                                 event.y_root - self.status_button.winfo_y())

    def _on_status_btn_drag(self, event):
        if self._status_btn_drag is None:
            return
        x = event.x_root - self._status_btn_drag[0]
        y = event.y_root - self._status_btn_drag[1]
        self.status_button.place(x=x, y=y)
        self.status_button.lift()

    def _on_status_btn_release(self, event):
        if self._status_btn_drag is None:
            return
        self._status_btn_drag = None
        scale = self.config["scale"] / 100 * int(self.config.get("display_scale", 100)) / 100
        bubble_h = self._layout_size()[2]
        canvas_y0 = self._s(16 + bubble_h)
        self.config["status_dx"] = int(self.status_button.winfo_x() / scale) - 18
        self.config["status_dy"] = int((self.status_button.winfo_y() - canvas_y0) / scale) - 168
        save_config(self.config)

    def _draw_pills(self):
        """Clock at the upper left, temperature at the upper right.
        Each pill can be dragged separately."""
        c = self.canvas
        s = self._cs
        now = datetime.now()
        weekdays = "月火水木金土日"
        clock = f"{now.month}/{now.day}({weekdays[now.weekday()]})  " + now.strftime("%H:%M")
        temp = "?" if self._weather_temp is None else f"{self._weather_temp:.0f}°C"
        wind = "風 ?" if self._wind_ms is None else f"風 {self._wind_ms:.0f}m/s"
        clock_f = int(self.config.get("clock_font", 13))
        temp_f = int(self.config.get("temp_font", 13))
        clock_w, clock_h = max(128, clock_f * 10), max(30, int(clock_f * 2.3))
        temp_w, temp_h = max(68, int(temp_f * 5.6)), max(48, int(temp_f * 3.7))
        spots = [
            ("clock", clock, 8 + int(self.config.get("clock_dx", 0)),
             4 + int(self.config.get("clock_dy", 0)), clock_w, clock_h),
            ("temp", temp + "\n" + wind,
             self._layout_size()[0] - temp_w - 8 + int(self.config.get("temp_dx", 0)),
             4 + int(self.config.get("temp_dy", 0)), temp_w, temp_h),
        ]
        for name, text, x, y, w, h in spots:
            r = 10
            c.create_polygon(
                s(x + r), s(y), s(x + w - r), s(y), s(x + w), s(y), s(x + w), s(y + r),
                s(x + w), s(y + h - r), s(x + w), s(y + h), s(x + w - r), s(y + h),
                s(x + r), s(y + h), s(x), s(y + h), s(x), s(y + h - r),
                s(x), s(y + r), s(x), s(y),
                smooth=True, fill="#fff8ec", outline="#e3d5bd", width=1)
            c.create_text(s(x + w // 2), s(y + h // 2), text=text, fill="#5b4a38",
                          justify="center",
                          font=("Yu Gothic UI", int(self.config.get(name + "_font", 13)), "bold"))
            bbox = (s(x), s(y), s(x + w), s(y + h))
            if name == "clock":
                self._clock_bbox = bbox
            else:
                self._temp_bbox = bbox

    def _heartbeat(self):
        try:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".heartbeat")
            with open(path, "w") as fh:
                fh.write(str(time.time()))
        except Exception:
            pass

    def _bob(self):
        # ~8 fps with a sine bob: smooth, but only a few dozen canvas
        # shapes per frame, so it stays light.
        self._bob_phase = (self._bob_phase + 1) % 100
        if self._bob_phase % 10 == 0:
            self._heartbeat()
        self._draw_dolphin(round(3 * math.sin(self._bob_phase * math.pi / 12)))
        self.root.after(120, self._bob)

    # ---------- chat ----------
    def toggle_chat(self, open_it):
        self._chat_open = open_it
        if open_it:
            self.bubble.configure(
                text="どうしましたか？文字はEnter、画像はCtrl+Vで貼れます。"
            )
            self.apply_config()
            self.chat_frame.lift()
            self.bubble.lift()
            self.handle.lift()
            self.chat_entry.focus_set()
        else:
            self.chat_frame.place_forget()
            self.thumb_label.place_forget()
            self.bubble.configure(text="何かあったらクリックしてください。")

    def _on_paste(self, event):
        try:
            from PIL import ImageGrab

            grabbed = ImageGrab.grabclipboard()
        except Exception:
            grabbed = None
        if grabbed is not None and not isinstance(grabbed, list):
            path = os.path.join(tempfile.gettempdir(), "muse_widget_image.png")
            grabbed.save(path)
            self._attach_image(path)
            return "break"
        return None

    def pick_image(self):
        path = filedialog.askopenfilename(
            title="画像を選ぶ",
            filetypes=[("画像", "*.png *.jpg *.jpeg *.gif *.bmp"), ("すべて", "*.*")],
        )
        if path:
            self._attach_image(path)

    def _attach_image(self, path):
        self._image_path = path
        try:
            from PIL import Image, ImageTk

            image = Image.open(path)
            image.thumbnail((self._s(90), self._s(60)))
            self._thumb = ImageTk.PhotoImage(image)
            self.thumb_label.configure(image=self._thumb)
            self.thumb_label.place(x=self._s(18), y=self._s(128))
        except Exception:
            pass
        self.bubble.configure(text="画像を添付しました。文字を書いてEnterで送れます。")
        self.chat_entry.focus_set()

    def send_chat(self):
        text = self.chat_entry.get().strip()
        if not text and not self._image_path:
            return
        if self._image_path:
            text = (text + "\n" if text else "") + f"（添付画像: {self._image_path}）"
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.chat_entry.delete(0, "end")
        self._image_path = None
        self.toggle_chat(False)
        hwnd = self._focus_existing_muse()
        if not hwnd:
            webbrowser.open(self.config.get("ai_url") or MUSE_URL)
        if self.config.get("auto_paste", True):
            self.bubble.configure(text="Museを開いています。自動で貼り付けます…")
            delay = 1.2 if hwnd else max(1, int(self.config.get("paste_delay", 3)))
            threading.Thread(
                target=self._auto_paste, args=(delay, hwnd), daemon=True
            ).start()
        else:
            self.bubble.configure(
                text="Museを開きました。入力欄でCtrl+Vで貼って送信してください。"
            )

    def _focus_existing_muse(self):
        """Bring an already-open Muse browser window to the front instead
        of opening a new tab every time. Returns True if one was found."""
        try:
            user32 = ctypes.windll.user32
            found = []

            @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            def enum_proc(hwnd, _lparam):
                if not user32.IsWindowVisible(hwnd):
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length == 0:
                    return True
                buffer = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buffer, length + 1)
                title = buffer.value
                # Browser window titles contain the page title plus the
                # browser name; the Muse page title contains "Muse".
                if "Muse" in title and any(
                    name in title
                    for name in ("Chrome", "Edge", "Firefox", "Brave", "Opera")
                ):
                    found.append(hwnd)
                    return False
                return True

            user32.EnumWindows(enum_proc, 0)
            if not found:
                return None
            hwnd = found[0]
            SW_RESTORE = 9
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
            return hwnd
        except Exception:
            return None

    def _click_composer(self, hwnd):
        """Click near the bottom center of the Muse window, where the
        chat composer sits, so Ctrl+V lands in the input box."""
        try:
            user32 = ctypes.windll.user32

            class RECT(ctypes.Structure):
                _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                            ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

            rect = RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return
            x = (rect.left + rect.right) // 2
            y = rect.bottom - 90

            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            old = POINT()
            user32.GetCursorPos(ctypes.byref(old))
            user32.SetCursorPos(x, y)
            MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
            user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            time.sleep(0.3)
            user32.SetCursorPos(old.x, old.y)
        except Exception:
            pass

    def _auto_paste(self, delay=3, hwnd=None):
        # Wait for the Muse page to load, focus its composer, then
        # simulate Ctrl+V (and Enter) with the Windows keyboard API.
        time.sleep(delay)
        if hwnd:
            self._click_composer(hwnd)
        try:
            user32 = ctypes.windll.user32
            VK_CONTROL, VK_V, VK_RETURN = 0x11, 0x56, 0x0D
            KEYUP = 0x0002
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            user32.keybd_event(VK_V, 0, 0, 0)
            user32.keybd_event(VK_V, 0, KEYUP, 0)
            user32.keybd_event(VK_CONTROL, 0, KEYUP, 0)
            if self.config.get("auto_send", True):
                time.sleep(0.6)
                user32.keybd_event(VK_RETURN, 0, 0, 0)
                user32.keybd_event(VK_RETURN, 0, KEYUP, 0)
            message = "貼り付けて送信しました。"
        except Exception:
            message = "自動貼り付けに失敗しました。Ctrl+Vで貼ってください。"
        self.root.after(0, lambda: self.bubble.configure(text=message))

    # ---------- weather ----------
    def _weather_target(self):
        mode = self.config.get("weather_mode", "自動")
        home = self.config.get("home_place", "").strip()
        work = self.config.get("work_place", "").strip()
        if mode == "仕事場":
            return ("仕事場", work) if work else ("自宅", home)
        if mode == "自宅":
            return ("自宅", home) if home else ("仕事場", work)
        now = datetime.now()
        if work and now.weekday() < 5 and 8 <= now.hour < 18:
            return "仕事場", work
        return ("自宅", home) if home else ("仕事場", work)

    @staticmethod
    def _weather_icon(code):
        if code == 0:
            return "☀", "#e8912d"
        if code in (1, 2):
            return "⛅", "#e8912d"
        if code == 3:
            return "☁", "#666666"
        if code in (45, 48):
            return "≡", "#888888"
        if code in (71, 73, 75, 77, 85, 86):
            return "❄", "#5aa9e6"
        if code >= 95:
            return "⚡", "#c9a227"
        return "☂", "#2f6fb2"

    def refresh_weather(self):
        label, place = self._weather_target()
        if not place:
            self._weather_text = ""
            self._weather_code = None
            self._weather_temp = None
            self.apply_config()
            return

        def fetch():
            try:
                pref, city = "", place
                for suffix in ("都", "道", "府", "県"):
                    idx = place.find(suffix)
                    if 0 < idx < 5:
                        pref, city = place[: idx + 1], place[idx + 1:]
                        break
                # Try progressively simpler place names until one matches
                candidates = [city or place]
                for i, ch in enumerate(city):
                    if ch in "市区町村" and i >= 1:
                        candidates.append(city[: i + 1])
                        candidates.append(city[:i])
                        candidates.append(city[i + 1:])
                results = []
                for name in dict.fromkeys(c for c in candidates if c):
                    query = urllib.parse.urlencode(
                        {"name": name, "count": 10, "language": "ja",
                         "format": "json"})
                    with urllib.request.urlopen(
                        f"https://geocoding-api.open-meteo.com/v1/search?{query}",
                        timeout=10,
                    ) as resp:
                        found = json.load(resp).get("results") or []
                    if pref:
                        found = [r for r in found
                                 if pref in (r.get("admin1") or "")]
                    if found:
                        results = found
                        break
                if not results:
                    raise ValueError("place not found")
                spot = next(
                    (r for r in results if pref and pref in (r.get("admin1") or "")),
                    results[0],
                )
                query = urllib.parse.urlencode(
                    {"latitude": spot["latitude"], "longitude": spot["longitude"],
                     "current": "temperature_2m,weather_code,wind_speed_10m,precipitation",
                     "timezone": "Asia/Tokyo"})
                with urllib.request.urlopen(
                    f"https://api.open-meteo.com/v1/forecast?{query}", timeout=10
                ) as resp:
                    current = json.load(resp)["current"]
                self.root.after(
                    0, self._show_weather,
                    int(current["weather_code"]), float(current["temperature_2m"]),
                    float(current.get("wind_speed_10m") or 0) / 3.6,
                    float(current.get("precipitation") or 0))
            except Exception:
                self.root.after(0, self._show_weather, None, None, None, None)

        threading.Thread(target=fetch, daemon=True).start()
        self.root.after(30 * 60 * 1000, self.refresh_weather)

    def _show_weather(self, code, temp, wind=None, precip=None):
        self._weather_code = code
        self._weather_temp = temp
        self._wind_ms = wind
        self._precip_mm = precip
        self._weather_text = "?" if temp is None else f"{temp:.0f}°C"
        self._draw_dolphin(round(3 * math.sin(self._bob_phase * math.pi / 12)))

    # ---------- misc ----------
    def _greeting(self):
        hour = datetime.now().hour
        if hour < 5:
            return "夜更かしですね。無理しないでくださいね。"
        if hour < 11:
            return "おはようございます、。"
        if hour < 17:
            return "こんにちは、。"
        return "こんばんは、。"

    def _rotate_message(self):
        if not self._chat_open:
            self.bubble.configure(text=MESSAGES[self._message_index % len(MESSAGES)])
            self._message_index += 1
        self.root.after(45000, self._rotate_message)

    def _on_handle_press(self, event):
        self._handle_offset = (event.x_root - self.root.winfo_x(),
                               event.y_root - self.root.winfo_y())

    def _on_handle_drag(self, event):
        if self._handle_offset is None:
            return
        x = event.x_root - self._handle_offset[0]
        y = event.y_root - self._handle_offset[1]
        self.root.geometry(f"+{x}+{y}")

    def _on_handle_release(self, event):
        if self.config["position"] == "自由":
            self.config["x"] = self.root.winfo_x()
            self.config["y"] = self.root.winfo_y()
            save_config(self.config)
        self._handle_offset = None

    def _on_status_press(self, event):
        self._status_drag = (event.x_root - self._s(int(self.config.get("status_dx", 0))),
                             event.y_root - self._s(int(self.config.get("status_dy", 0))))

    def _on_status_drag(self, event):
        if self._status_drag is None:
            return
        scale = max(0.1, self.config['scale'] / 100)
        width, height = self._layout_size()
        self.config["status_dx"] = max(-18, min(width - 150, int((event.x_root - self._status_drag[0]) / scale)))
        self.config["status_dy"] = max(-(height - 80), min(30, int((event.y_root - self._status_drag[1]) / scale)))
        self.apply_config()

    def _on_status_release(self, event):
        if self._status_drag is not None:
            save_config(self.config)
        self._status_drag = None

    def _show_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def open_muse(self):
        if not self._focus_existing_muse():
            webbrowser.open(self.config.get("ai_url") or MUSE_URL)

    def reset_positions(self):
        for key in ("weather_dx", "weather_dy", "dolphin_dx", "dolphin_dy",
                    "clock_dx", "clock_dy", "temp_dx", "temp_dy",
                    "bg_dx", "bg_dy", "chat_dx", "chat_dy",
                    "status_dx", "status_dy"):
            self.config[key] = 0
        self.config["position"] = "自由"
        save_config(self.config)
        self.apply_config(move=True)

    def check_bridge(self):
        def probe():
            ok = False
            try:
                with socket.create_connection((BRIDGE_HOST, 8765), timeout=2):
                    ok = True
            except Exception:
                ok = False
            self.root.after(0, lambda: self._show_bridge(ok))
        threading.Thread(target=probe, daemon=True).start()
        self.root.after(15000, self.check_bridge)

    def _show_bridge(self, ok):
        self._bridge_ok = ok
        self._draw_status()

    def _on_press(self, event):
        self._press_xy = (event.x_root, event.y_root)
        self._moved = False
        if event.widget is self.bubble:
            self._chat_drag = (event.x_root - self._s(int(self.config.get("chat_dx", 0))),
                               event.y_root - self._s(int(self.config.get("chat_dy", 0))))
            return
        if event.widget is self.canvas:
            for key, x0, y0, x1, y1 in getattr(self, "_train_bboxes", []):
                if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                    webbrowser.open(f"https://transit.yahoo.co.jp/diainfo/{key}/0")
                    self._drag_offset = None
                    return
            for bbox, kind in ((self._clock_bbox, "clock"), (self._temp_bbox, "temp")):
                if bbox and bbox[0] <= event.x <= bbox[2] and bbox[1] <= event.y <= bbox[3]:
                    self._pill_drag = (kind, event.x_root, event.y_root,
                                       int(self.config.get(kind + "_dx", 0)),
                                       int(self.config.get(kind + "_dy", 0)))
                    return
            if self._dolphin_bbox and self._dolphin_bbox[0] <= event.x <= self._dolphin_bbox[2] \
                    and self._dolphin_bbox[1] <= event.y <= self._dolphin_bbox[3]:
                self._dolphin_drag = (event.x_root, event.y_root,
                                      int(self.config.get("dolphin_dx", 0)),
                                      int(self.config.get("dolphin_dy", 0)))
                return
            if self._bg_bbox and self._bg_bbox[0] <= event.x <= self._bg_bbox[2] \
                    and self._bg_bbox[1] <= event.y <= self._bg_bbox[3]:
                self._bg_drag = (event.x_root, event.y_root,
                                 int(self.config.get("bg_dx", 0)),
                                 int(self.config.get("bg_dy", 0)))
                return
        self._drag_offset = (event.x_root - self.root.winfo_x(),
                             event.y_root - self.root.winfo_y())

    def _on_drag(self, event):
        if abs(event.x_root - self._press_xy[0]) + abs(event.y_root - self._press_xy[1]) > 4:
            self._moved = True
        scale = max(0.1, self.config["scale"] / 100)
        if self._chat_drag:
            self.config["chat_dx"] = int((event.x_root - self._chat_drag[0]) / scale)
            self.config["chat_dy"] = int((event.y_root - self._chat_drag[1]) / scale)
            self.apply_config()
        elif self._pill_drag:
            kind, sx, sy, dx0, dy0 = self._pill_drag
            self.config[kind + "_dx"] = dx0 + int((event.x_root - sx) / scale)
            self.config[kind + "_dy"] = dy0 + int((event.y_root - sy) / scale)
            self._draw_dolphin(0)
        elif self._dolphin_drag:
            sx, sy, dx0, dy0 = self._dolphin_drag
            self.config["dolphin_dx"] = dx0 + int((event.x_root - sx) / scale)
            self.config["dolphin_dy"] = dy0 + int((event.y_root - sy) / scale)
            self._draw_dolphin(0)
        elif self._bg_drag:
            sx, sy, dx0, dy0 = self._bg_drag
            self.config["bg_dx"] = dx0 + int((event.x_root - sx) / scale)
            self.config["bg_dy"] = dy0 + int((event.y_root - sy) / scale)
            self._draw_dolphin(0)
        elif self._drag_offset:
            x = event.x_root - self._drag_offset[0]
            y = event.y_root - self._drag_offset[1]
            self.root.geometry(f"+{x}+{y}")

    def _on_release(self, event):
        was_click = not self._moved
        if self._chat_drag or self._pill_drag or self._dolphin_drag or self._bg_drag:
            save_config(self.config)
        self._chat_drag = self._pill_drag = self._dolphin_drag = self._bg_drag = None
        if self._drag_offset and self._moved:
            self.config["position"] = "自由"
            self.config["x"] = self.root.winfo_x()
            self.config["y"] = self.root.winfo_y()
            save_config(self.config)
        self._drag_offset = None
        if was_click and event.widget is self.canvas and self._bg_bbox \
                and self._bg_bbox[0] <= event.x <= self._bg_bbox[2] \
                and self._bg_bbox[1] <= event.y <= self._bg_bbox[3] \
                and not (self._dolphin_bbox and self._dolphin_bbox[0] <= event.x <= self._dolphin_bbox[2]
                         and self._dolphin_bbox[1] <= event.y <= self._dolphin_bbox[3]):
            webbrowser.open("https://www.jma.go.jp/bosai/nowc/")
        elif was_click and event.widget is self.canvas and self._dolphin_bbox \
                and self._dolphin_bbox[0] <= event.x <= self._dolphin_bbox[2] \
                and self._dolphin_bbox[1] <= event.y <= self._dolphin_bbox[3]:
            self.toggle_chat(not self._chat_open)

    def _start_update_server(self):
        if not UPDATE_TOKEN:
            return
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import zipfile
        widget = self
        root_dir = os.path.dirname(os.path.abspath(__file__))

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _authorized(self):
                return self.headers.get("X-Update-Token") == UPDATE_TOKEN

            def _reply(self, code, payload):
                body = json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/ping" and self._authorized():
                    self._reply(200, {"ok": True, "app": "muse-widget"})
                else:
                    self._reply(403, {"ok": False})

            def do_POST(self):
                if not self._authorized():
                    self._reply(403, {"ok": False})
                    return
                try:
                    length = int(self.headers.get("Content-Length", 0))
                    data = json.loads(self.rfile.read(length) or b"{}")
                    if self.path == "/update-zip":
                        raw = base64.b64decode(data["zip_b64"])
                        written = []
                        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                            entries = []
                            for name in zf.namelist():
                                if name.endswith("/") or ".." in name:
                                    continue
                                dest = os.path.normpath(os.path.join(root_dir, name))
                                if not dest.startswith(root_dir):
                                    continue
                                entries.append((name, dest, zf.read(name)))
                            for name, dest, blob in entries:
                                if name.endswith(".pyw"):
                                    compile(blob.decode("utf-8"), name, "exec")
                            import shutil
                            for name, dest, blob in entries:
                                if os.path.exists(dest):
                                    bak = os.path.join(root_dir, "backup", "last-good", name)
                                    os.makedirs(os.path.dirname(bak), exist_ok=True)
                                    shutil.copy2(dest, bak)
                            for name, dest, blob in entries:
                                os.makedirs(os.path.dirname(dest), exist_ok=True)
                                with open(dest, "wb") as fh:
                                    fh.write(blob)
                                written.append(name)
                        self._reply(200, {"ok": True, "written": written})
                        if data.get("restart"):
                            widget.root.after(300, widget._restart_self)
                    elif self.path == "/restart":
                        self._reply(200, {"ok": True})
                        widget.root.after(300, widget._restart_self)
                    else:
                        self._reply(404, {"ok": False})
                except Exception as exc:
                    self._reply(500, {"ok": False, "error": str(exc)})

        def serve():
            for _ in range(20):
                try:
                    ThreadingHTTPServer((BRIDGE_HOST, UPDATE_PORT), Handler).serve_forever()
                    return
                except Exception:
                    time.sleep(0.5)

        threading.Thread(target=serve, daemon=True).start()

    def _restart_self(self):
        import subprocess
        root_dir = os.path.dirname(os.path.abspath(__file__))
        try:
            watchdog = os.path.join(root_dir, "watchdog.pyw")
            if os.path.exists(watchdog):
                subprocess.Popen([sys.executable, watchdog, str(time.time())])
            subprocess.Popen([sys.executable, os.path.abspath(__file__)])
        except Exception:
            pass
        os._exit(0)

    def run(self):
        self.root.mainloop()


def _unpack_assets():
    root = os.path.dirname(os.path.abspath(__file__))
    import glob as _glob
    packs = sorted(_glob.glob(os.path.join(root, "assets_pack*.txt")))
    if os.path.isdir(os.path.join(root, "assets")) or not packs:
        return
    try:
        import base64 as _b64, io as _io, zipfile as _zf
        raw = _b64.b64decode("".join(open(f, encoding="utf-8").read() for f in packs))
        with _zf.ZipFile(_io.BytesIO(raw)) as zf:
            for name in zf.namelist():
                dest = os.path.normpath(os.path.join(root, name))
                if dest.startswith(root):
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with open(dest, "wb") as fh:
                        fh.write(zf.read(name))
    except Exception:
        pass


if __name__ == "__main__":
    _unpack_assets()
    # single instance: kill any previous widget process recorded in .pid
    try:
        _pid_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pid")
        with open(_pid_file, "w") as _f:
            _f.write(str(os.getpid()))
    except Exception:
        pass
    try:
        DolphinWidget().run()
    except Exception:
        import traceback
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "widget_error.log"), "w", encoding="utf-8") as _ef:
            _ef.write(traceback.format_exc())
        raise
