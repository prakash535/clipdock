import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core.config import DEFAULT_OUT_DIR, RESOLUTION_OPTIONS
from core.downloader import download_one
from core.ffmpeg import FFMPEG_MISSING_MSG, find_ffmpeg
from core.metadata import InspectError, inspect_url
from core.naming import clean_video_title

FFMPEG_DIR = find_ffmpeg()


class SelectionPopup(tk.Toplevel):
    def __init__(
        self,
        parent: tk.Tk,
        title: str,
        entries: list[dict],
        is_playlist: bool,
        available_res: list[str],
        default_res: str,
    ) -> None:
        super().__init__(parent)
        self.title("Select Videos & Resolution")
        self.geometry("760x620")
        self.minsize(620, 480)
        self.transient(parent)
        self.grab_set()

        self.result: dict | None = None
        self.entries = entries
        self.is_playlist = is_playlist
        self.choice_var = tk.StringVar(value="playlist" if is_playlist else "single")
        self.res_var = tk.StringVar(value=default_res)
        self.check_vars: list[tk.BooleanVar] = []

        self._build_ui(title, available_res)
        self._toggle_list()
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.wait_window(self)

    def _build_ui(self, title: str, available_res: list[str]) -> None:
        pad = {"padx": 12, "pady": 6}

        # Pack footer first with side="bottom" so Add to Queue is always visible
        foot = ttk.Frame(self)
        foot.pack(side="bottom", fill="x", padx=12, pady=(4, 12))
        ttk.Button(foot, text="Cancel", command=self._cancel).pack(side="right", padx=(6, 0))
        ttk.Button(foot, text="Add to Queue", command=self._confirm).pack(side="right")

        info_box = ttk.LabelFrame(self, text="Source & Available Resolutions")
        info_box.pack(fill="x", **pad)
        ttk.Label(info_box, text=title, wraplength=710, font=("Segoe UI", 10, "bold")).pack(
            anchor="w", padx=8, pady=(6, 2)
        )
        res_text = ", ".join(available_res) if available_res else "Auto-detected per video on download"
        ttk.Label(
            info_box,
            text=f"Items: {len(self.entries)}   |   Detected resolutions: {res_text}",
            wraplength=710,
            foreground="#444444",
        ).pack(anchor="w", padx=8, pady=(0, 6))

        top_opts = ttk.Frame(self)
        top_opts.pack(fill="x", **pad)

        scope_box = ttk.LabelFrame(top_opts, text="Download Option")
        scope_box.pack(side="left", fill="both", expand=True, padx=(0, 6))

        if not self.is_playlist:
            ttk.Radiobutton(
                scope_box,
                text="Single video",
                variable=self.choice_var,
                value="single",
                command=self._toggle_list,
            ).pack(anchor="w", padx=8, pady=(6, 2))

        ttk.Radiobutton(
            scope_box,
            text=f"Whole playlist ({len(self.entries)})",
            variable=self.choice_var,
            value="playlist",
            command=self._toggle_list,
        ).pack(anchor="w", padx=8, pady=2)

        ttk.Radiobutton(
            scope_box,
            text="Selected videos only",
            variable=self.choice_var,
            value="selected",
            command=self._toggle_list,
        ).pack(anchor="w", padx=8, pady=(2, 6))

        res_box = ttk.LabelFrame(top_opts, text="Resolution / Format")
        res_box.pack(side="right", fill="both", padx=(6, 0))
        ttk.Label(res_box, text="Choose quality:").pack(anchor="w", padx=8, pady=(6, 2))
        ttk.Combobox(
            res_box,
            textvariable=self.res_var,
            values=RESOLUTION_OPTIONS,
            state="readonly",
            width=24,
        ).pack(padx=8, pady=(0, 8))

        list_box = ttk.LabelFrame(self, text="Videos")
        list_box.pack(fill="both", expand=True, **pad)

        bar = ttk.Frame(list_box)
        bar.pack(fill="x", padx=8, pady=(6, 0))
        self.all_btn = ttk.Button(bar, text="Select All", command=self._select_all)
        self.all_btn.pack(side="left", padx=(0, 6))
        self.none_btn = ttk.Button(bar, text="Clear All", command=self._clear_all)
        self.none_btn.pack(side="left")

        wrap = ttk.Frame(list_box)
        wrap.pack(fill="both", expand=True, padx=8, pady=6)

        canvas = tk.Canvas(wrap, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.canvas = canvas

        # Toplevel is in every child's bindtags, so one binding covers the whole popup
        self.bind("<MouseWheel>", self._on_mousewheel)
        self.bind("<Button-4>", self._on_mousewheel)
        self.bind("<Button-5>", self._on_mousewheel)

        self.boxes: list[ttk.Checkbutton] = []
        for idx, entry in enumerate(self.entries, start=1):
            var = tk.BooleanVar(value=True)
            self.check_vars.append(var)
            clean_name = clean_video_title(entry.get("title") or "Untitled", idx, numbered=False)
            cb = ttk.Checkbutton(inner, text=f"{idx}. {clean_name}", variable=var)
            cb.pack(anchor="w", pady=2)
            self.boxes.append(cb)

    def _on_mousewheel(self, event: tk.Event) -> None:
        if self.canvas.yview() == (0.0, 1.0):
            return  # everything fits, nothing to scroll
        if getattr(event, "num", None) == 4:
            step = -1
        elif getattr(event, "num", None) == 5:
            step = 1
        else:
            step = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(step * 2, "units")

    def _toggle_list(self) -> None:
        st = "normal" if self.choice_var.get() == "selected" else "disabled"
        self.all_btn.configure(state=st)
        self.none_btn.configure(state=st)
        for cb in self.boxes:
            cb.configure(state=st)

    def _select_all(self) -> None:
        for v in self.check_vars:
            v.set(True)

    def _clear_all(self) -> None:
        for v in self.check_vars:
            v.set(False)

    def _confirm(self) -> None:
        mode = self.choice_var.get()
        if mode == "single":
            chosen = self.entries[:1]
        elif mode == "playlist":
            chosen = list(self.entries)
        else:
            chosen = [e for e, v in zip(self.entries, self.check_vars) if v.get()]
            if not chosen:
                messagebox.showwarning("None Selected", "Select at least one video.", parent=self)
                return

        self.result = {"mode": mode, "items": chosen, "resolution": self.res_var.get()}
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


class SimpleDownloaderApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Simple Video & Playlist Downloader")
        self.root.geometry("880x560")
        self.root.minsize(740, 460)

        self.url_var = tk.StringVar()
        self.res_var = tk.StringVar(value=RESOLUTION_OPTIONS[0])
        self.out_var = tk.StringVar(value=DEFAULT_OUT_DIR)
        self.res_info_var = tk.StringVar(value="Resolutions: 4K / 2K / 1080p / 720p / 480p / 360p / MP3")
        self.status_var = tk.StringVar(value="Ready")

        self.ui_queue: queue.Queue[tuple] = queue.Queue()
        self.jobs: dict[str, dict] = {}
        self.is_running = False
        self.stop_flag = False
        self.busy_inspect = False

        self._build_ui()
        self._poll()
        if FFMPEG_DIR is None:
            self.res_info_var.set(FFMPEG_MISSING_MSG)
            self.root.after(300, lambda: messagebox.showwarning("FFmpeg not found", FFMPEG_MISSING_MSG))

    def _build_ui(self) -> None:
        pad = {"padx": 12, "pady": 6}

        top =ttk.LabelFrame(self.root, text="URL & Quality")
        top.pack(fill="x", **pad)

        r1 = ttk.Frame(top)
        r1.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(r1, text="URL:").pack(side="left", padx=(0, 6))
        u_entry = ttk.Entry(r1, textvariable=self.url_var)
        u_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        u_entry.bind("<Return>", lambda _e: self.inspect())

        self.inspect_btn = ttk.Button(r1, text="Inspect & Pick...", command=self.inspect)
        self.inspect_btn.pack(side="left")

        r2 = ttk.Frame(top)
        r2.pack(fill="x", padx=8, pady=4)
        ttk.Label(r2, text="Resolution:").pack(side="left", padx=(0, 6))
        ttk.Combobox(
            r2,
            textvariable=self.res_var,
            values=RESOLUTION_OPTIONS,
            state="readonly",
            width=22,
        ).pack(side="left", padx=(0, 12))

        ttk.Label(r2, text="Folder:").pack(side="left", padx=(0, 6))
        ttk.Entry(r2, textvariable=self.out_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(r2, text="Browse", command=self.browse).pack(side="left")

        ttk.Label(top, textvariable=self.res_info_var, foreground="#444444").pack(
            anchor="w", padx=8, pady=(0, 8)
        )

        q_box = ttk.LabelFrame(self.root, text="Queue")
        q_box.pack(fill="both", expand=True, **pad)

        cols = ("name", "res", "pct", "state")
        self.tree = ttk.Treeview(q_box, columns=cols, show="headings", selectmode="extended")
        self.tree.heading("name", text="Video Name")
        self.tree.heading("res", text="Resolution")
        self.tree.heading("pct", text="Progress")
        self.tree.heading("state", text="Status")

        self.tree.column("name", width=450, anchor="w")
        self.tree.column("res", width=155, anchor="w")
        self.tree.column("pct", width=90, anchor="e")
        self.tree.column("state", width=140, anchor="w")

        sb = ttk.Scrollbar(q_box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        sb.pack(side="right", fill="y", padx=(0, 8), pady=8)

        bot = ttk.Frame(self.root)
        bot.pack(fill="x", padx=12, pady=(0, 10))

        self.start_btn = ttk.Button(bot, text="Start Download", command=self.start)
        self.start_btn.pack(side="left", padx=(0, 6))

        self.stop_btn = ttk.Button(bot, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=(0, 6))

        ttk.Button(bot, text="Remove Selected", command=self.remove_selected).pack(side="left", padx=(0, 6))
        ttk.Button(bot, text="Clear Done", command=self.clear_done).pack(side="left")

        ttk.Label(bot, textvariable=self.status_var).pack(side="right")

    def browse(self) -> None:
        path = filedialog.askdirectory(initialdir=self.out_var.get() or DEFAULT_OUT_DIR)
        if path:
            self.out_var.set(path)

    def inspect(self) -> None:
        if self.busy_inspect:
            return
        url = self.url_var.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showwarning("Invalid URL", "Paste a valid http:// or https:// URL.")
            return

        self.busy_inspect = True
        self.inspect_btn.configure(state="disabled")
        self.status_var.set("Checking link & resolutions...")
        threading.Thread(target=self._fetch_info, args=(url,), daemon=True).start()

    def _fetch_info(self, url: str) -> None:
        try:
            res = inspect_url(url)
        except InspectError as exc:
            self.ui_queue.put(("inspect_err", str(exc)))
            return
        self.ui_queue.put(("inspect_ok", res.title, res.entries, res.is_playlist, res.resolutions))

    def _open_popup(
        self, title: str, entries: list[dict], is_playlist: bool, avail_res: list[str]
    ) -> None:
        if avail_res:
            self.res_info_var.set("Available resolutions: " + ", ".join(avail_res))

        if not entries:
            messagebox.showinfo("Empty", "No videos found.")
            return

        dlg = SelectionPopup(self.root, title, entries, is_playlist, avail_res, self.res_var.get())
        if not dlg.result:
            return

        chosen_res = dlg.result["resolution"]
        self.res_var.set(chosen_res)
        subfolder = title if (is_playlist and dlg.result["mode"] in ("playlist", "selected")) else None

        for idx, item in enumerate(dlg.result["items"], start=1):
            clean_name = clean_video_title(item["title"], idx, numbered=bool(subfolder))
            iid = self.tree.insert("", "end", values=(clean_name, chosen_res, "0%", "Queued"))
            self.jobs[iid] = {
                "name": clean_name,
                "url": item["url"],
                "res": chosen_res,
                "subfolder": subfolder,
                "pct": "0%",
                "state": "Queued",
            }

        self.url_var.set("")
        self._update_status()

    def remove_selected(self) -> None:
        for iid in self.tree.selection():
            if self.jobs.get(iid, {}).get("state") == "Downloading":
                continue
            self.jobs.pop(iid, None)
            self.tree.delete(iid)
        self._update_status()

    def clear_done(self) -> None:
        for iid, job in list(self.jobs.items()):
            if job["state"] == "Done" or job["state"].startswith("Error"):
                self.jobs.pop(iid, None)
                self.tree.delete(iid)
        self._update_status()

    def start(self) -> None:
        if self.is_running:
            return
        if not any(j["state"] == "Queued" for j in self.jobs.values()):
            messagebox.showinfo("Nothing Queued", "Inspect a URL and add items first.")
            return

        out_dir = self.out_var.get().strip() or DEFAULT_OUT_DIR
        os.makedirs(out_dir, exist_ok=True)
        self.is_running = True
        self.stop_flag = False
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        threading.Thread(target=self._run_queue, args=(out_dir,), daemon=True).start()

    def stop(self) -> None:
        self.stop_flag = True
        self.status_var.set("Stopping after current video...")

    def _run_queue(self, out_dir: str) -> None:
        while not self.stop_flag:
            nxt = next((iid for iid, j in self.jobs.items() if j["state"] == "Queued"), None)
            if nxt is None:
                break

            # Update state here (not only via the UI poll) so a fast job is never picked twice
            job = self.jobs[nxt]
            job["state"] = "Downloading"
            self.ui_queue.put(("job", nxt, "Downloading", None))
            try:
                self._download_one(nxt, job, out_dir)
                job["state"] = "Done"
                self.ui_queue.put(("job", nxt, "Done", "100%"))
            except Exception as exc:
                job["state"] = f"Error: {str(exc)[:38]}"
                self.ui_queue.put(("job", nxt, job["state"], None))

        self.ui_queue.put(("done",))

    def _download_one(self, iid: str, job: dict, out_dir: str) -> None:
        download_one(
            job,
            out_dir,
            FFMPEG_DIR,
            on_progress=lambda pct: self.ui_queue.put(("job", iid, None, pct)),
        )

    def _poll(self) -> None:
        while not self.ui_queue.empty():
            msg = self.ui_queue.get_nowait()
            kind = msg[0]
            if kind == "inspect_ok":
                self.busy_inspect = False
                self.inspect_btn.configure(state="normal")
                self._update_status()
                self._open_popup(msg[1], msg[2], msg[3], msg[4])
            elif kind == "inspect_err":
                self.busy_inspect = False
                self.inspect_btn.configure(state="normal")
                self._update_status()
                messagebox.showerror("Inspect Error", msg[1])
            elif kind == "job":
                _, iid, state, pct = msg
                if iid in self.jobs and self.tree.exists(iid):
                    if state is not None:
                        self.jobs[iid]["state"] = state
                    if pct is not None:
                        self.jobs[iid]["pct"] = pct
                    self.tree.set(iid, "pct", self.jobs[iid]["pct"])
                    self.tree.set(iid, "state", self.jobs[iid]["state"])
                    self._update_status()
            elif kind == "done":
                self.is_running = False
                self.stop_flag = False
                self.start_btn.configure(state="normal")
                self.stop_btn.configure(state="disabled")
                self._update_status()

        self.root.after(100, self._poll)

    def _update_status(self) -> None:
        total = len(self.jobs)
        done = sum(1 for j in self.jobs.values() if j["state"] == "Done")
        queued = sum(1 for j in self.jobs.values() if j["state"] == "Queued")
        self.status_var.set(f"Total: {total} | Queued: {queued} | Done: {done}")


if __name__ == "__main__":
    root = tk.Tk()
    SimpleDownloaderApp(root)
    root.mainloop()
