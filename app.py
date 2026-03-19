#!/usr/bin/env python3
"""
Bulk Background Remover — AI-powered background removal.
Uses rembg with IS-Net Anime model.

Usage:
    GUI:  python app.py
    CLI:  python app.py cli --input ./photos --output ./results
"""

import argparse
import sys
import threading
import time
from pathlib import Path

from PIL import Image
from rembg import remove, new_session

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SUPPORTED_FORMATS = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tiff', '.tif')
MODEL = 'isnet-anime'

# ---------------------------------------------------------------------------
# Core Processing Engine
# ---------------------------------------------------------------------------

class BgRemover:
    def __init__(self, progress_callback=None):
        if progress_callback:
            progress_callback(-1, 0, "Loading AI model...")
        self.session = new_session(MODEL)

    def process_image(self, input_path, output_path, bg_color=None, output_format='png'):
        img = Image.open(input_path).convert('RGBA')
        result = remove(img, session=self.session, post_process_mask=True)

        if bg_color is not None:
            background = Image.new('RGBA', result.size, (*bg_color, 255))
            result = Image.alpha_composite(background, result)

        if output_format in ('jpg', 'jpeg'):
            if bg_color is None:
                background = Image.new('RGBA', result.size, (255, 255, 255, 255))
                result = Image.alpha_composite(background, result)
            result = result.convert('RGB')
            result.save(output_path, 'JPEG', quality=95)
        elif output_format == 'webp':
            result.save(output_path, 'WEBP', quality=95)
        else:
            result.save(output_path, 'PNG', optimize=True)

    def process_folder(self, input_dir, output_dir, bg_color=None,
                       output_format='png', progress_callback=None,
                       cancel_event=None):
        input_dir = Path(input_dir)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        files = sorted(
            f for f in input_dir.iterdir()
            if f.is_file() and f.suffix.lower() in SUPPORTED_FORMATS
        )

        total = len(files)
        success = failed = 0
        errors = []

        for i, filepath in enumerate(files):
            if cancel_event and cancel_event.is_set():
                return {'success': success, 'failed': failed,
                        'errors': errors, 'cancelled': True}

            ext = output_format if output_format != 'jpg' else 'jpg'
            out_path = output_dir / f"{filepath.stem}.{ext}"

            if progress_callback:
                progress_callback(i, total, filepath.name)

            try:
                self.process_image(str(filepath), str(out_path),
                                   bg_color=bg_color, output_format=output_format)
                success += 1
            except Exception as e:
                failed += 1
                errors.append((filepath.name, str(e)))

        if progress_callback:
            progress_callback(total, total, "Done!")

        return {'success': success, 'failed': failed,
                'errors': errors, 'cancelled': False}


# ---------------------------------------------------------------------------
# CLI Interface
# ---------------------------------------------------------------------------

def run_cli(args=None):
    parser = argparse.ArgumentParser(
        description='Bulk Background Remover')
    parser.add_argument('--input', '-i', required=True,
                        help='Input folder containing images')
    parser.add_argument('--output', '-o', required=True,
                        help='Output folder for processed images')
    parser.add_argument('--format', '-f', default='png',
                        choices=['png', 'webp', 'jpg'],
                        help='Output format (default: png)')
    parser.add_argument('--bg-color', default=None,
                        help='Background color as R,G,B (e.g. 255,255,255)')

    opts = parser.parse_args(args)

    bg_color = None
    if opts.bg_color:
        try:
            bg_color = tuple(int(c.strip()) for c in opts.bg_color.split(','))
            if len(bg_color) != 3 or not all(0 <= c <= 255 for c in bg_color):
                raise ValueError
        except ValueError:
            parser.error('--bg-color must be R,G,B with values 0-255')

    input_dir = Path(opts.input)
    if not input_dir.is_dir():
        parser.error(f'Input directory does not exist: {opts.input}')

    start_time = time.time()

    def cli_progress(current, total, filename):
        if current == -1:
            print(f"\n  {filename}")
            return
        if total == 0:
            return
        bar_len = 30
        filled = int(bar_len * current / total) if total else 0
        bar = '\u2588' * filled + '\u2591' * (bar_len - filled)
        pct = int(100 * current / total) if total else 0
        print(f'\r  {bar} {pct:3d}%  [{current}/{total}]  {filename:<40s}',
              end='', flush=True)

    remover = BgRemover(progress_callback=cli_progress)
    result = remover.process_folder(
        opts.input, opts.output,
        bg_color=bg_color,
        output_format=opts.format,
        progress_callback=cli_progress,
    )

    elapsed = time.time() - start_time
    print(f'\n\n  Completed in {elapsed:.1f}s')
    print(f'  Success: {result["success"]}  |  Failed: {result["failed"]}')
    if result['errors']:
        print('\n  Errors:')
        for name, err in result['errors']:
            print(f'    - {name}: {err}')
    print()


# ---------------------------------------------------------------------------
# GUI Interface
# ---------------------------------------------------------------------------

def run_gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, colorchooser, messagebox

    # -- Color palette --
    BG       = '#0f0f13'
    SURFACE  = '#1a1a24'
    CARD     = '#22222e'
    BORDER   = '#2e2e3e'
    TEXT     = '#e2e2ea'
    TEXT_DIM = '#6e6e82'
    ACCENT   = '#7c5cfc'
    ACCENT_H = '#9b80ff'
    GREEN    = '#34d399'
    RED      = '#f87171'
    ORANGE   = '#fbbf24'
    BLUE_DIM = '#3b3b5c'

    class StyledButton(tk.Button):
        def __init__(self, parent, text, command=None, width=14,
                     bg_color=ACCENT, hover_color=ACCENT_H, fg='#ffffff',
                     font=('SF Pro Display', 13, 'bold'), **kw):
            super().__init__(parent, text=text, command=command,
                             bg=bg_color, fg=fg, activebackground=hover_color,
                             activeforeground=fg, font=font, width=width,
                             relief='flat', bd=0, pady=8, padx=16,
                             cursor='hand2', highlightthickness=0, **kw)
            self._bg = bg_color
            self._hover = hover_color
            self._fg = fg
            self.bind('<Enter>', lambda e: self.configure(bg=self._hover))
            self.bind('<Leave>', lambda e: self.configure(bg=self._bg))

        def set_state(self, enabled):
            if enabled:
                self.configure(state='normal', bg=self._bg, fg=self._fg)
            else:
                self.configure(state='disabled', bg='#2a2a3a', fg='#555566')

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title('BG Remover')
            self.geometry('900x680')
            self.minsize(780, 600)
            self.configure(bg=BG)

            self.cancel_event = threading.Event()
            self.worker_thread = None
            self.custom_bg_color = None
            self.file_items = {}

            self._setup_styles()
            self._build_ui()

        def _setup_styles(self):
            s = ttk.Style(self)
            s.theme_use('clam')
            s.configure('.', background=BG, foreground=TEXT, borderwidth=0)
            s.configure('TFrame', background=BG)
            s.configure('Card.TFrame', background=CARD)
            s.configure('TLabel', background=BG, foreground=TEXT,
                        font=('SF Pro Display', 12))
            s.configure('Dim.TLabel', background=BG, foreground=TEXT_DIM,
                        font=('SF Pro Display', 11))
            s.configure('Card.TLabel', background=CARD, foreground=TEXT,
                        font=('SF Pro Display', 12))
            s.configure('CardDim.TLabel', background=CARD, foreground=TEXT_DIM,
                        font=('SF Pro Display', 11))
            s.configure('Title.TLabel', background=BG, foreground=TEXT,
                        font=('SF Pro Display', 22, 'bold'))
            s.configure('Sub.TLabel', background=BG, foreground=TEXT_DIM,
                        font=('SF Pro Display', 12))
            s.configure('Count.TLabel', background=CARD, foreground=ACCENT,
                        font=('SF Pro Display', 13, 'bold'))
            s.configure('Status.TLabel', background=BG, foreground=TEXT_DIM,
                        font=('SF Pro Display', 11))
            s.configure('TCombobox', padding=6, fieldbackground=CARD,
                        background=CARD, foreground=TEXT, arrowcolor=TEXT_DIM,
                        selectbackground=CARD, selectforeground=TEXT)
            s.map('TCombobox', fieldbackground=[('readonly', CARD)],
                  selectbackground=[('readonly', CARD)],
                  selectforeground=[('readonly', TEXT)])
            s.configure('TEntry', fieldbackground=CARD, foreground=TEXT,
                        insertcolor=TEXT, padding=8)

        def _build_ui(self):
            # Main container with padding
            main = tk.Frame(self, bg=BG)
            main.pack(fill='both', expand=True, padx=32, pady=24)

            # -- Header --
            header = tk.Frame(main, bg=BG)
            header.pack(fill='x', pady=(0, 20))
            ttk.Label(header, text='Background Remover',
                      style='Title.TLabel').pack(side='left')
            ttk.Label(header, text='AI-Powered Bulk Processing',
                      style='Sub.TLabel').pack(side='left', padx=(12, 0), pady=(6, 0))

            # -- Folder selection cards --
            folders = tk.Frame(main, bg=BG)
            folders.pack(fill='x', pady=(0, 16))

            self.input_var = tk.StringVar()
            self.output_var = tk.StringVar()
            self._make_folder_card(folders, 'INPUT FOLDER',
                                   'Select folder with images',
                                   self.input_var, self._browse_input, side='left')
            tk.Frame(folders, bg=BG, width=12).pack(side='left')
            self._make_folder_card(folders, 'OUTPUT FOLDER',
                                   'Where results will be saved',
                                   self.output_var, self._browse_output, side='left')

            # -- Options row --
            opts_frame = tk.Frame(main, bg=CARD, highlightbackground=BORDER,
                                  highlightthickness=1)
            opts_frame.pack(fill='x', pady=(0, 16), ipady=12)

            opts_inner = tk.Frame(opts_frame, bg=CARD)
            opts_inner.pack(fill='x', padx=20)

            # Format
            fl = tk.Frame(opts_inner, bg=CARD)
            fl.pack(side='left', padx=(0, 32))
            ttk.Label(fl, text='FORMAT', style='CardDim.TLabel',
                      font=('SF Pro Display', 9, 'bold')).pack(anchor='w')
            self.format_var = tk.StringVar(value='PNG')
            cb_fmt = ttk.Combobox(fl, textvariable=self.format_var,
                                  values=['PNG', 'WEBP', 'JPEG'],
                                  state='readonly', width=10)
            cb_fmt.pack(anchor='w', pady=(4, 0))

            # Background
            bl = tk.Frame(opts_inner, bg=CARD)
            bl.pack(side='left', padx=(0, 32))
            ttk.Label(bl, text='BACKGROUND', style='CardDim.TLabel',
                      font=('SF Pro Display', 9, 'bold')).pack(anchor='w')
            self.bg_var = tk.StringVar(value='Transparent')
            cb_bg = ttk.Combobox(bl, textvariable=self.bg_var,
                                 values=['Transparent', 'White', 'Black', 'Custom...'],
                                 state='readonly', width=14)
            cb_bg.pack(anchor='w', pady=(4, 0))
            cb_bg.bind('<<ComboboxSelected>>', self._on_bg_change)

            # Color preview
            self.color_preview = tk.Canvas(opts_inner, width=28, height=28,
                                           bg=CARD, highlightthickness=0)
            self.color_preview.pack(side='left', pady=(14, 0))
            self._draw_checker(self.color_preview)

            # Image count badge
            self.count_frame = tk.Frame(opts_inner, bg=CARD)
            self.count_frame.pack(side='right')
            self.count_var = tk.StringVar(value='0 images')
            ttk.Label(self.count_frame, textvariable=self.count_var,
                      style='Count.TLabel').pack()

            # -- File list --
            list_label = tk.Frame(main, bg=BG)
            list_label.pack(fill='x', pady=(0, 6))
            ttk.Label(list_label, text='FILES', style='Dim.TLabel',
                      font=('SF Pro Display', 9, 'bold')).pack(side='left')

            list_frame = tk.Frame(main, bg=CARD, highlightbackground=BORDER,
                                  highlightthickness=1)
            list_frame.pack(fill='both', expand=True, pady=(0, 16))

            # Canvas + scrollbar for custom file list
            self.list_canvas = tk.Canvas(list_frame, bg=CARD, highlightthickness=0)
            self.list_scrollbar = tk.Scrollbar(list_frame, orient='vertical',
                                                command=self.list_canvas.yview,
                                                bg=CARD, troughcolor=CARD,
                                                highlightthickness=0)
            self.list_inner = tk.Frame(self.list_canvas, bg=CARD)
            self.list_inner.bind('<Configure>',
                                 lambda e: self.list_canvas.configure(
                                     scrollregion=self.list_canvas.bbox('all')))
            self.list_canvas.create_window((0, 0), window=self.list_inner,
                                            anchor='nw')
            self.list_canvas.configure(yscrollcommand=self.list_scrollbar.set)

            self.list_canvas.pack(side='left', fill='both', expand=True)
            self.list_scrollbar.pack(side='right', fill='y')

            # Placeholder
            self.placeholder = ttk.Label(self.list_inner,
                                          text='No images loaded. Select an input folder to begin.',
                                          style='CardDim.TLabel')
            self.placeholder.pack(pady=40)

            # -- Bottom bar: progress + buttons --
            bottom = tk.Frame(main, bg=BG)
            bottom.pack(fill='x', pady=(0, 0))

            # Progress bar (custom drawn)
            prog_frame = tk.Frame(bottom, bg=BG)
            prog_frame.pack(fill='x', pady=(0, 12))

            self.progress_canvas = tk.Canvas(prog_frame, height=6, bg=SURFACE,
                                              highlightthickness=0)
            self.progress_canvas.pack(fill='x')

            self.status_var = tk.StringVar(value='Ready')
            ttk.Label(bottom, textvariable=self.status_var,
                      style='Status.TLabel').pack(side='left')

            # Buttons
            btn_frame = tk.Frame(bottom, bg=BG)
            btn_frame.pack(side='right')

            self.cancel_btn = StyledButton(btn_frame, 'Cancel',
                                            command=self._cancel,
                                            width=10,
                                            bg_color='#2a2a3a',
                                            hover_color='#3a3a4a',
                                            fg=TEXT_DIM)
            self.cancel_btn.pack(side='left', padx=(0, 8))
            self.cancel_btn.set_state(False)

            self.start_btn = StyledButton(btn_frame, 'Start',
                                           command=self._start,
                                           width=14)
            self.start_btn.pack(side='left')

        def _make_folder_card(self, parent, label, hint, var, command, side='left'):
            card = tk.Frame(parent, bg=CARD, highlightbackground=BORDER,
                            highlightthickness=1, cursor='hand2')
            card.pack(side=side, fill='x', expand=True)
            inner = tk.Frame(card, bg=CARD)
            inner.pack(fill='x', padx=16, pady=14)

            ttk.Label(inner, text=label, style='CardDim.TLabel',
                      font=('SF Pro Display', 9, 'bold')).pack(anchor='w')

            path_label = ttk.Label(inner, textvariable=var, style='Card.TLabel',
                                    font=('SF Pro Display', 12))
            path_label.pack(anchor='w', pady=(4, 0))
            var.set(hint)

            # Click anywhere on card to browse
            for widget in (card, inner, path_label):
                widget.bind('<Button-1>', lambda e, c=command: c())
                widget.configure(cursor='hand2')

        def _draw_checker(self, canvas):
            """Draw a checkerboard pattern to represent transparency."""
            canvas.delete('all')
            size = 7
            for r in range(4):
                for c in range(4):
                    color = '#ffffff' if (r + c) % 2 == 0 else '#cccccc'
                    canvas.create_rectangle(c*size, r*size, (c+1)*size, (r+1)*size,
                                             fill=color, outline=color)

        def _draw_color_swatch(self, canvas, color):
            canvas.delete('all')
            canvas.create_rectangle(0, 0, 28, 28, fill=color, outline=color)

        def _update_progress_bar(self, fraction):
            self.progress_canvas.delete('all')
            w = self.progress_canvas.winfo_width()
            if w < 2:
                w = 800
            h = 6
            # Background
            self.progress_canvas.create_rectangle(0, 0, w, h, fill=SURFACE, outline=SURFACE)
            if fraction > 0:
                # Gradient-like fill
                fill_w = int(w * fraction)
                self.progress_canvas.create_rectangle(0, 0, fill_w, h,
                                                       fill=ACCENT, outline=ACCENT)

        # -- File list management --

        def _populate_file_list(self, files):
            for widget in self.list_inner.winfo_children():
                widget.destroy()
            self.file_items = {}

            if not files:
                self.placeholder = ttk.Label(self.list_inner,
                                              text='No supported images found in this folder.',
                                              style='CardDim.TLabel')
                self.placeholder.pack(pady=40)
                return

            for i, name in enumerate(files):
                row_bg = CARD if i % 2 == 0 else '#1e1e2a'
                row = tk.Frame(self.list_inner, bg=row_bg)
                row.pack(fill='x', padx=2, pady=0)

                name_label = tk.Label(row, text=name, bg=row_bg, fg=TEXT,
                                       font=('SF Pro Display', 11), anchor='w')
                name_label.pack(side='left', padx=(16, 0), pady=6)

                status_label = tk.Label(row, text='Waiting', bg=row_bg,
                                         fg=TEXT_DIM,
                                         font=('SF Pro Display', 10), anchor='e')
                status_label.pack(side='right', padx=(0, 16), pady=6)

                self.file_items[name] = {'row': row, 'name': name_label,
                                          'status': status_label, 'row_bg': row_bg}

        def _set_file_status(self, filename, status, color=None):
            if filename in self.file_items:
                item = self.file_items[filename]
                item['status'].configure(text=status,
                                          fg=color or TEXT_DIM)

        # -- Callbacks --

        def _browse_input(self):
            d = filedialog.askdirectory(title='Select Input Folder')
            if d:
                self.input_var.set(d)
                p = Path(d)
                files = sorted(
                    f.name for f in p.iterdir()
                    if f.is_file() and f.suffix.lower() in SUPPORTED_FORMATS
                )
                self._populate_file_list(files)
                self.count_var.set(f'{len(files)} image{"s" if len(files) != 1 else ""}')
                self.status_var.set(f'{len(files)} images ready')

        def _browse_output(self):
            d = filedialog.askdirectory(title='Select Output Folder')
            if d:
                self.output_var.set(d)

        def _on_bg_change(self, event=None):
            val = self.bg_var.get()
            if val == 'Custom...':
                color = colorchooser.askcolor(title='Choose Background Color')
                if color and color[0]:
                    self.custom_bg_color = tuple(int(c) for c in color[0])
                    hex_c = '#{:02x}{:02x}{:02x}'.format(*self.custom_bg_color)
                    self.bg_var.set(f'Custom')
                    self._draw_color_swatch(self.color_preview, hex_c)
                else:
                    self.bg_var.set('Transparent')
                    self._draw_checker(self.color_preview)
            elif val == 'White':
                self._draw_color_swatch(self.color_preview, '#ffffff')
            elif val == 'Black':
                self._draw_color_swatch(self.color_preview, '#000000')
            else:
                self._draw_checker(self.color_preview)

        def _get_bg_color(self):
            val = self.bg_var.get()
            if val == 'Transparent':
                return None
            elif val == 'White':
                return (255, 255, 255)
            elif val == 'Black':
                return (0, 0, 0)
            elif self.custom_bg_color:
                return self.custom_bg_color
            return None

        def _get_format(self):
            val = self.format_var.get()
            if val == 'WEBP':
                return 'webp'
            elif val == 'JPEG':
                return 'jpg'
            return 'png'

        def _start(self):
            input_dir = self.input_var.get()
            output_dir = self.output_var.get()

            if not input_dir or not Path(input_dir).is_dir():
                messagebox.showerror('Error', 'Select a valid input folder.')
                return
            if not output_dir or output_dir == 'Where results will be saved':
                messagebox.showerror('Error', 'Select an output folder.')
                return

            self.cancel_event.clear()
            self.start_btn.set_state(False)
            self.cancel_btn.set_state(True)
            self._update_progress_bar(0)

            # Reset all statuses
            for name in self.file_items:
                self._set_file_status(name, 'Waiting', TEXT_DIM)

            self.worker_thread = threading.Thread(
                target=self._process_thread,
                args=(input_dir, output_dir), daemon=True)
            self.worker_thread.start()

        def _cancel(self):
            self.cancel_event.set()
            self.status_var.set('Cancelling...')
            self.cancel_btn.set_state(False)

        def _process_thread(self, input_dir, output_dir):
            bg_color = self._get_bg_color()
            fmt = self._get_format()

            def progress(current, total, filename):
                self.after(0, self._update_progress, current, total, filename)

            try:
                remover = BgRemover(progress_callback=progress)
                result = remover.process_folder(
                    input_dir, output_dir,
                    bg_color=bg_color, output_format=fmt,
                    progress_callback=progress,
                    cancel_event=self.cancel_event)
                self.after(0, self._on_complete, result)
            except Exception as e:
                self.after(0, self._on_error, str(e))

        def _update_progress(self, current, total, filename):
            if current == -1:
                self.status_var.set(filename)
                return
            if total == 0:
                return

            frac = current / total
            self._update_progress_bar(frac)
            self.status_var.set(f'Processing {current + 1}/{total}: {filename}')

            # Update file statuses
            self._set_file_status(filename, 'Processing...', ORANGE)

            # Mark previous files as done
            items = list(self.file_items.keys())
            for i, name in enumerate(items):
                if i < current:
                    self._set_file_status(name, 'Done', GREEN)

        def _on_complete(self, result):
            self.start_btn.set_state(True)
            self.cancel_btn.set_state(False)
            self._update_progress_bar(1.0)

            # Mark all as done
            for name in self.file_items:
                status = self.file_items[name]['status'].cget('text')
                if status != 'Done':
                    self._set_file_status(name, 'Done', GREEN)

            # Mark errors
            for err_name, _ in result.get('errors', []):
                self._set_file_status(err_name, 'Failed', RED)

            if result.get('cancelled'):
                self.status_var.set(
                    f'Cancelled  |  {result["success"]} done, {result["failed"]} failed')
            else:
                self.status_var.set(
                    f'Complete  |  {result["success"]} done, {result["failed"]} failed')

            if result['errors']:
                err_msg = '\n'.join(f'  {n}: {e}' for n, e in result['errors'])
                messagebox.showwarning('Some images failed',
                                       f'{result["failed"]} error(s):\n\n{err_msg}')

        def _on_error(self, message):
            self.start_btn.set_state(True)
            self.cancel_btn.set_state(False)
            self.status_var.set(f'Error: {message}')
            messagebox.showerror('Error', message)

    app = App()
    app.mainloop()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'cli':
        sys.argv.pop(1)
        run_cli()
    else:
        run_gui()


if __name__ == '__main__':
    main()
