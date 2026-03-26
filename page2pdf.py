"""
page2pdf.py - 電子書籍を自動キャプチャしてPDF化するツール
0秒読書 相当の機能をPythonで実装

必要なライブラリのインストール:
    pip install pyautogui Pillow pygetwindow
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import time
import os
import sys

try:
    import pyautogui
    import pygetwindow as gw
    from PIL import Image
    DEPS_OK = True
except ImportError as e:
    DEPS_OK = False
    MISSING_DEP = str(e)

# ──────────────────────────────────────────────
# カラーパレット & スタイル
# ──────────────────────────────────────────────
BG         = "#0f1117"
SURFACE    = "#1a1d27"
CARD       = "#222535"
ACCENT     = "#4f8ef7"
ACCENT2    = "#7c5cfc"
SUCCESS    = "#3ecf8e"
DANGER     = "#f26b6b"
TEXT       = "#e8eaf0"
SUBTEXT    = "#8890a8"
BORDER     = "#2e3348"

FONT_TITLE = ("Segoe UI", 22, "bold")
FONT_H2    = ("Segoe UI", 13, "bold")
FONT_BODY  = ("Segoe UI", 11)
FONT_SMALL = ("Segoe UI", 9)
FONT_MONO  = ("Consolas", 10)


class Page2PDF(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("page2pdf — 電子書籍 → PDF 自動キャプチャ")
        self.configure(bg=BG)
        self.resizable(False, False)

        self._running       = False
        self._stop_flag     = False
        self._frames        = []
        self._countdown     = 0
        self._custom_region = None  # (x, y, w, h) or None

        self._build_ui()
        self.after(300, self._refresh_windows)

        # ウィンドウを画面中央に
        self.update_idletasks()
        w, h = 640, 1060
        x = (self.winfo_screenwidth()  - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        if not DEPS_OK:
            messagebox.showerror(
                "ライブラリ不足",
                f"必要なライブラリが見つかりません:\n{MISSING_DEP}\n\n"
                "pip install pyautogui Pillow pygetwindow\n"
                "を実行してください。"
            )

    # ──────────────────────────────────────────
    # UI 構築
    # ──────────────────────────────────────────
    def _build_ui(self):
        outer = tk.Frame(self, bg=BG, padx=24, pady=20)
        outer.pack(fill="both", expand=True)

        # ── タイトル ──
        header = tk.Frame(outer, bg=BG)
        header.pack(fill="x", pady=(0, 20))
        tk.Label(header, text="page2pdf", font=FONT_TITLE,
                 bg=BG, fg=ACCENT).pack(side="left")
        tk.Label(header, text=" 電子書籍 → PDF 自動キャプチャ",
                 font=("Segoe UI", 11), bg=BG, fg=SUBTEXT).pack(
                     side="left", pady=(10, 0))

        # ── 依存関係チェック ──
        if not DEPS_OK:
            self._dep_banner(outer)
            return

        # ── Step 1: ウィンドウ選択 ──
        self._card(outer, "① キャプチャするウィンドウを選択", self._build_window_section)

        # ── Step 2: 設定 ──
        self._card(outer, "② キャプチャ設定", self._build_settings_section)

        # ── Step 3: 出力先 ──
        self._card(outer, "③ 出力PDFファイル", self._build_output_section)

        # ── コントロール ──
        self._build_controls(outer)

        # ── ログ ──
        self._build_log(outer)

    def _dep_banner(self, parent):
        f = tk.Frame(parent, bg="#2a1a1a", bd=0, relief="flat",
                     padx=16, pady=14)
        f.pack(fill="x", pady=8)
        tk.Label(f, text="⚠  ライブラリをインストールしてください",
                 font=FONT_H2, bg="#2a1a1a", fg=DANGER).pack(anchor="w")
        tk.Label(f,
                 text="pip install pyautogui Pillow pygetwindow",
                 font=FONT_MONO, bg="#2a1a1a", fg=TEXT).pack(
                     anchor="w", pady=(6, 0))

    def _card(self, parent, title, builder):
        frame = tk.Frame(parent, bg=CARD, bd=0, relief="flat",
                         padx=16, pady=12)
        frame.pack(fill="x", pady=(0, 10))
        tk.Label(frame, text=title, font=FONT_H2,
                 bg=CARD, fg=ACCENT).pack(anchor="w", pady=(0, 8))
        sep = tk.Frame(frame, bg=BORDER, height=1)
        sep.pack(fill="x", pady=(0, 10))
        builder(frame)

    # ── ウィンドウ選択 ──
    def _build_window_section(self, parent):
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x")

        self._win_var = tk.StringVar()
        self._win_combo = ttk.Combobox(row, textvariable=self._win_var,
                                       font=FONT_BODY, state="readonly",
                                       width=34)
        self._win_combo.pack(side="left", ipady=4)

        btn = tk.Button(row, text="🔄 更新", font=FONT_SMALL,
                        bg=SURFACE, fg=TEXT, bd=0, padx=10, pady=4,
                        cursor="hand2",
                        activebackground=BORDER, activeforeground=TEXT,
                        command=self._refresh_windows)
        btn.pack(side="left", padx=(8, 0))

        tk.Label(parent,
                 text="Kindle for PC、Kobo、AmazonなどのリーダーウィンドウをKindleで本を開いた後に選択",
                 font=FONT_SMALL, bg=CARD, fg=SUBTEXT).pack(
                     anchor="w", pady=(6, 0))

        # キャプチャ領域指定
        region_row = tk.Frame(parent, bg=CARD)
        region_row.pack(fill="x", pady=(8, 0))
        region_btn = tk.Button(region_row, text="🔲 キャプチャ領域を指定",
                               font=FONT_SMALL,
                               bg=SURFACE, fg=TEXT, bd=0, padx=10, pady=4,
                               cursor="hand2",
                               activebackground=BORDER, activeforeground=TEXT,
                               command=self._select_region)
        region_btn.pack(side="left")
        reset_btn = tk.Button(region_row, text="✕ リセット",
                              font=FONT_SMALL,
                              bg=SURFACE, fg=SUBTEXT, bd=0, padx=8, pady=4,
                              cursor="hand2",
                              activebackground=BORDER, activeforeground=TEXT,
                              command=self._reset_region)
        reset_btn.pack(side="left", padx=(6, 0))
        self._region_lbl = tk.Label(region_row,
                                    text="領域: ウィンドウ全体",
                                    font=FONT_SMALL, bg=CARD, fg=SUBTEXT)
        self._region_lbl.pack(side="left", padx=(10, 0))

    # ── 設定 ──
    def _setting_row(self, parent, label_text):
        """設定行を作成: ラベル(上) + コントロール用フレーム(下) を返す"""
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x", pady=(0, 6))
        tk.Label(row, text=label_text, font=FONT_BODY,
                 bg=CARD, fg=TEXT).pack(anchor="w")
        ctrl = tk.Frame(row, bg=CARD)
        ctrl.pack(anchor="w", padx=(16, 0), pady=(2, 0))
        return ctrl

    def _build_settings_section(self, parent):

        # ページ送り方向
        ctrl = self._setting_row(parent, "ページ送り方向")
        self._dir_var = tk.StringVar(value="right")

        style = ttk.Style()
        style.configure("Dark.TRadiobutton",
                        background=CARD, foreground=TEXT,
                        font=FONT_BODY)
        style.map("Dark.TRadiobutton",
                  background=[("active", CARD)],
                  foreground=[("active", ACCENT)])

        for label, val in [("← 左キー (右→左)", "left"),
                            ("→ 右キー (左→右)", "right")]:
            ttk.Radiobutton(ctrl, text=label, variable=self._dir_var,
                            value=val,
                            style="Dark.TRadiobutton").pack(
                                side="left", padx=(0, 16))

        # ページ間隔
        ctrl = self._setting_row(parent, "ページ間隔（秒）")
        self._delay_var = tk.DoubleVar(value=1.0)
        tk.Scale(ctrl, from_=0.5, to=5.0,
                 resolution=0.5, orient="horizontal",
                 variable=self._delay_var,
                 bg=CARD, fg=TEXT, troughcolor=SURFACE,
                 highlightthickness=0, length=200,
                 font=FONT_SMALL).pack(side="left")
        tk.Label(ctrl, textvariable=self._delay_var,
                 font=FONT_BODY, bg=CARD, fg=ACCENT, width=4).pack(
                     side="left", padx=(4, 0))
        tk.Label(ctrl, text="秒", font=FONT_BODY,
                 bg=CARD, fg=SUBTEXT).pack(side="left")

        # ページ範囲
        ctrl = self._setting_row(parent, "ページ範囲")
        self._start_page_var = tk.StringVar(value="1")
        tk.Entry(ctrl, textvariable=self._start_page_var,
                 font=FONT_BODY, width=5,
                 bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=4).pack(side="left")
        tk.Label(ctrl, text="〜", font=FONT_BODY,
                 bg=CARD, fg=SUBTEXT).pack(side="left", padx=(4, 4))
        self._end_page_var = tk.StringVar(value="999")
        tk.Entry(ctrl, textvariable=self._end_page_var,
                 font=FONT_BODY, width=5,
                 bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=4).pack(side="left")
        tk.Label(ctrl, text="ページ", font=FONT_BODY,
                 bg=CARD, fg=SUBTEXT).pack(side="left", padx=(6, 0))

        # PDF分割数
        ctrl = self._setting_row(parent, "PDF分割数")
        self._split_var = tk.StringVar(value="1")
        tk.Entry(ctrl, textvariable=self._split_var,
                 font=FONT_BODY, width=4,
                 bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=4).pack(side="left")
        tk.Label(ctrl, text="個のPDFに分割（1＝分割しない）",
                 font=FONT_BODY, bg=CARD, fg=SUBTEXT).pack(
                     side="left", padx=(6, 0))

        # 開始カウントダウン
        ctrl = self._setting_row(parent, "開始前カウントダウン")
        self._countdown_var = tk.StringVar(value="5")
        tk.Entry(ctrl, textvariable=self._countdown_var,
                 font=FONT_BODY, width=4,
                 bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=4).pack(side="left")
        tk.Label(ctrl, text="秒（ウィンドウを切り替える時間）",
                 font=FONT_BODY, bg=CARD, fg=SUBTEXT).pack(
                     side="left", padx=(6, 0))

    # ── 出力先 ──
    def _build_output_section(self, parent):
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x")
        self._output_var = tk.StringVar(
            value=os.path.join(os.path.expanduser("~"),
                               "Desktop", "output.pdf"))
        entry = tk.Entry(row, textvariable=self._output_var,
                         font=FONT_BODY,
                         bg=SURFACE, fg=TEXT, insertbackground=TEXT,
                         relief="flat", bd=4)
        entry.pack(side="left", fill="x", expand=True, ipady=4)
        btn = tk.Button(row, text="📁 選択", font=FONT_SMALL,
                        bg=SURFACE, fg=TEXT, bd=0, padx=10, pady=4,
                        cursor="hand2",
                        activebackground=BORDER, activeforeground=TEXT,
                        command=self._choose_output)
        btn.pack(side="left", padx=(8, 0))

    # ── コントロールボタン ──
    def _build_controls(self, parent):
        ctrl = tk.Frame(parent, bg=BG, pady=12)
        ctrl.pack(fill="x")

        self._start_btn = tk.Button(
            ctrl, text="▶  キャプチャ開始",
            font=("Segoe UI", 13, "bold"),
            bg=ACCENT, fg="white", bd=0,
            padx=28, pady=10, cursor="hand2",
            activebackground=ACCENT2, activeforeground="white",
            command=self._start)
        self._start_btn.pack(side="left")

        self._stop_btn = tk.Button(
            ctrl, text="■  停止",
            font=("Segoe UI", 13, "bold"),
            bg=DANGER, fg="white", bd=0,
            padx=20, pady=10, cursor="hand2",
            state="disabled",
            activebackground="#c0504a", activeforeground="white",
            command=self._stop)
        self._stop_btn.pack(side="left", padx=(10, 0))

        self._status_lbl = tk.Label(
            ctrl, text="待機中", font=FONT_BODY,
            bg=BG, fg=SUBTEXT)
        self._status_lbl.pack(side="left", padx=(16, 0))

    # ── ログ ──
    def _build_log(self, parent):
        log_frame = tk.Frame(parent, bg=CARD, bd=0, relief="flat",
                             padx=12, pady=10)
        log_frame.pack(fill="both", expand=True)
        tk.Label(log_frame, text="ログ", font=FONT_H2,
                 bg=CARD, fg=SUBTEXT).pack(anchor="w", pady=(0, 6))

        self._log_text = tk.Text(
            log_frame, height=8, font=FONT_MONO,
            bg=SURFACE, fg=TEXT, insertbackground=TEXT,
            relief="flat", bd=0, state="disabled",
            wrap="word")
        self._log_text.pack(fill="both", expand=True)
        self._log_text.tag_config("info",    foreground=TEXT)
        self._log_text.tag_config("success", foreground=SUCCESS)
        self._log_text.tag_config("warn",    foreground="#f5c842")
        self._log_text.tag_config("error",   foreground=DANGER)
        self._log_text.tag_config("accent",  foreground=ACCENT)

        # プログレスバー
        self._progress = ttk.Progressbar(
            log_frame, mode="determinate", maximum=100)
        self._progress.pack(fill="x", pady=(8, 0))

        style = ttk.Style()
        style.theme_use("default")
        style.configure("TProgressbar",
                        background=ACCENT, troughcolor=SURFACE,
                        thickness=6)
        style.configure("TCombobox",
                        fieldbackground=SURFACE, background=SURFACE,
                        foreground=TEXT, selectbackground=ACCENT)

    # ──────────────────────────────────────────
    # ロジック
    # ──────────────────────────────────────────
    def _refresh_windows(self):
        try:
            wins = [w.title for w in gw.getAllWindows()
                    if w.title.strip() and w.visible]
            wins.sort()
            self._win_combo["values"] = wins
            if wins:
                self._win_combo.current(0)
        except Exception as e:
            self._log(f"ウィンドウ一覧取得エラー: {e}", "error")

    def _select_region(self):
        """半透明オーバーレイを表示し、ドラッグで領域を選択"""
        self.withdraw()  # メインウィンドウを隠す
        time.sleep(0.3)

        overlay = tk.Toplevel()
        overlay.attributes("-fullscreen", True)
        overlay.attributes("-topmost", True)
        overlay.attributes("-alpha", 0.3)
        overlay.configure(bg="black", cursor="crosshair")
        overlay.overrideredirect(True)

        canvas = tk.Canvas(overlay, bg="black", highlightthickness=0,
                           cursor="crosshair")
        canvas.pack(fill="both", expand=True)

        state = {"start_x": 0, "start_y": 0, "rect": None}

        def on_press(event):
            state["start_x"] = event.x_root
            state["start_y"] = event.y_root
            state["rect"] = canvas.create_rectangle(
                event.x, event.y, event.x, event.y,
                outline="#4f8ef7", width=2, dash=(6, 4))

        def on_drag(event):
            if state["rect"]:
                sx = overlay.winfo_rootx()
                sy = overlay.winfo_rooty()
                canvas.coords(state["rect"],
                              state["start_x"] - sx, state["start_y"] - sy,
                              event.x, event.y)

        def on_release(event):
            x1 = min(state["start_x"], event.x_root)
            y1 = min(state["start_y"], event.y_root)
            x2 = max(state["start_x"], event.x_root)
            y2 = max(state["start_y"], event.y_root)
            w = x2 - x1
            h = y2 - y1
            overlay.destroy()
            self.deiconify()  # メインウィンドウを再表示
            if w > 10 and h > 10:
                self._custom_region = (x1, y1, w, h)
                self._region_lbl.configure(
                    text=f"領域: ({x1}, {y1}) {w}×{h}px", fg=ACCENT)
                self._log(f"キャプチャ領域を設定: ({x1}, {y1}) {w}×{h}px",
                          "success")
            else:
                self._log("領域が小さすぎます（10px以上ドラッグしてください）", "warn")

        def on_escape(event):
            overlay.destroy()
            self.deiconify()

        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_drag)
        canvas.bind("<ButtonRelease-1>", on_release)
        overlay.bind("<Escape>", on_escape)

    def _reset_region(self):
        self._custom_region = None
        self._region_lbl.configure(text="領域: ウィンドウ全体", fg=SUBTEXT)
        self._log("キャプチャ領域をリセット（ウィンドウ全体）", "info")

    def _choose_output(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF ファイル", "*.pdf")],
            initialfile="output.pdf",
            initialdir=os.path.expanduser("~"))
        if path:
            self._output_var.set(path)

    def _log(self, msg, tag="info"):
        ts = time.strftime("%H:%M:%S")
        self._log_text.configure(state="normal")
        self._log_text.insert("end", f"[{ts}] {msg}\n", tag)
        self._log_text.see("end")
        self._log_text.configure(state="disabled")

    def _set_status(self, text, color=SUBTEXT):
        self._status_lbl.configure(text=text, fg=color)

    def _start(self):
        if not DEPS_OK:
            return
        win_title = self._win_var.get()
        if not win_title:
            messagebox.showwarning("選択エラー", "ウィンドウを選択してください")
            return
        output_path = self._output_var.get()
        if not output_path:
            messagebox.showwarning("出力エラー", "出力ファイルパスを入力してください")
            return
        try:
            start_p = int(self._start_page_var.get())
            end_p = int(self._end_page_var.get())
            split_n = int(self._split_var.get())
            countdown = int(self._countdown_var.get())
        except ValueError:
            messagebox.showwarning("入力エラー", "数値は整数で入力してください")
            return
        if start_p < 1 or end_p < start_p:
            messagebox.showwarning("入力エラー", "ページ範囲が不正です")
            return
        if split_n < 1:
            messagebox.showwarning("入力エラー", "分割数は1以上にしてください")
            return

        self._running   = True
        self._stop_flag = False
        self._frames    = []
        self._start_btn.configure(state="disabled")
        self._stop_btn.configure(state="normal")
        self._progress["value"] = 0

        t = threading.Thread(
            target=self._capture_loop,
            args=(win_title, output_path, start_p, end_p, split_n, countdown),
            daemon=True)
        t.start()

    def _stop(self):
        self._stop_flag = True
        self._log("停止リクエストを受け付けました…", "warn")

    def _capture_loop(self, win_title, output_path,
                      start_page, end_page, split_n, countdown):
        try:
            # カウントダウン
            for i in range(countdown, 0, -1):
                if self._stop_flag:
                    break
                self._set_status(f"⏳ {i}秒後に開始…", "#f5c842")
                self._log(f"カウントダウン: {i}", "accent")
                time.sleep(1)

            if self._stop_flag:
                self._finish(aborted=True)
                return

            # ターゲットウィンドウをアクティブに
            try:
                wins = gw.getWindowsWithTitle(win_title)
                if wins:
                    wins[0].activate()
                    time.sleep(0.5)
            except Exception as e:
                self._log(f"ウィンドウアクティブ化エラー（無視して続行）: {e}", "warn")

            direction = self._dir_var.get()  # "left" or "right"
            delay     = self._delay_var.get()
            total_pages = end_page - start_page + 1

            self._log(f"キャプチャ開始: '{win_title}'", "success")
            self._log(f"方向: {direction} / 間隔: {delay}s / "
                      f"範囲: {start_page}〜{end_page}ページ / 分割: {split_n}")

            # 開始ページまでスキップ
            if start_page > 1:
                self._log(f"開始ページ({start_page})までスキップ中…", "accent")
                for skip in range(1, start_page):
                    if self._stop_flag:
                        break
                    self._set_status(
                        f"⏩ スキップ中 {skip}/{start_page - 1}…", SUBTEXT)
                    pyautogui.press(direction)
                    time.sleep(max(delay * 0.5, 0.3))

            if self._stop_flag:
                self._finish(aborted=True)
                return

            for page_num in range(1, total_pages + 1):
                if self._stop_flag:
                    break

                actual_page = start_page + page_num - 1
                self._set_status(
                    f"📸 {actual_page} / {end_page} ページをキャプチャ中…",
                    ACCENT)

                # スクリーンショット
                try:
                    if self._custom_region:
                        img = pyautogui.screenshot(region=self._custom_region)
                    else:
                        wins = gw.getWindowsWithTitle(win_title)
                        if wins and wins[0].width > 0:
                            w = wins[0]
                            region = (max(w.left, 0), max(w.top, 0),
                                      w.width, w.height)
                            img = pyautogui.screenshot(region=region)
                        else:
                            img = pyautogui.screenshot()
                    self._frames.append(img.convert("RGB"))
                    self._log(f"  ページ {actual_page} キャプチャ完了 "
                              f"({img.width}×{img.height})")
                except Exception as e:
                    self._log(f"  ページ {actual_page} キャプチャ失敗: {e}",
                              "error")
                    break

                # プログレス更新
                pct = min(int(page_num / total_pages * 100), 100)
                self.after(0, lambda v=pct: self._progress.configure(value=v))

                # ページ送り
                pyautogui.press(direction)
                time.sleep(delay)

            # PDF 作成
            self._log("PDFを生成中…", "accent")
            self._set_status("📄 PDF生成中…", ACCENT2)
            self._save_pdf(output_path, split_n)
            self._finish(aborted=False)

        except Exception as e:
            self._log(f"予期しないエラー: {e}", "error")
            self._finish(aborted=True)

    def _save_pdf(self, path, split_n=1):
        if not self._frames:
            self._log("キャプチャ画像がありません", "error")
            return

        split_n = min(split_n, len(self._frames))

        if split_n <= 1:
            # 分割なし：1つのPDF
            chunks = [(path, self._frames)]
        else:
            # N個に分割
            base, ext = os.path.splitext(path)
            chunk_size = len(self._frames) // split_n
            remainder = len(self._frames) % split_n
            chunks = []
            offset = 0
            for i in range(split_n):
                size = chunk_size + (1 if i < remainder else 0)
                chunk_path = f"{base}_{i + 1}{ext}"
                chunks.append((chunk_path, self._frames[offset:offset + size]))
                offset += size

        for chunk_path, frames in chunks:
            try:
                first = frames[0]
                rest  = frames[1:]
                first.save(
                    chunk_path,
                    save_all=True,
                    append_images=rest,
                    resolution=150
                )
                size_mb = os.path.getsize(chunk_path) / 1024 / 1024
                self._log(
                    f"PDF保存完了: {chunk_path}\n"
                    f"  → {len(frames)}ページ, {size_mb:.1f} MB",
                    "success")
            except Exception as e:
                self._log(f"PDF保存エラー ({chunk_path}): {e}", "error")

    def _finish(self, aborted):
        self._running = False
        self._start_btn.configure(state="normal")
        self._stop_btn.configure(state="disabled")
        self.after(0, lambda: self._progress.configure(
            value=0 if aborted else 100))
        if aborted:
            self._set_status("⛔ 中断しました", DANGER)
            self._log("キャプチャを中断しました", "warn")
        else:
            self._set_status("✅ 完了！", SUCCESS)
            self._log("すべての処理が完了しました ✨", "success")
            if messagebox.askyesno(
                    "完了", f"PDF化が完了しました！\n\nファイルを開きますか？\n{self._output_var.get()}"):
                os.startfile(self._output_var.get())


# ──────────────────────────────────────────────
if __name__ == "__main__":
    app = Page2PDF()
    app.mainloop()