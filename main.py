import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageDraw
import math
from collections import deque


import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Rectangle

class ObjectAnalyzer:
    def __init__(self, binary_matrix):
        self.binary = binary_matrix
        self.h = len(binary_matrix)
        self.w = len(binary_matrix[0]) if self.h > 0 else 0
        self.labels = None
        self.objects = []

    def connected_components(self):
        h, w = self.h, self.w
        labels = [[0] * w for _ in range(h)]
        current_label = 0
        for y in range(h):
            for x in range(w):
                if self.binary[y][x] == 1 and labels[y][x] == 0:
                    current_label += 1
                    queue = deque()
                    queue.append((x, y))
                    labels[y][x] = current_label
                    while queue:
                        cx, cy = queue.popleft()
                        for ny in range(cy - 1, cy + 2):
                            for nx in range(cx - 1, cx + 2):
                                if 0 <= nx < w and 0 <= ny < h:
                                    if self.binary[ny][nx] == 1 and labels[ny][nx] == 0:
                                        labels[ny][nx] = current_label
                                        queue.append((nx, ny))
        self.labels = labels
        return current_label

    def compute_characteristics(self):
        if self.labels is None:
            return
        num_objects = max(max(row) for row in self.labels) if self.h > 0 else 0
        self.objects = []
        for lbl in range(1, num_objects + 1):
            pixels = [(x, y) for y in range(self.h) for x in range(self.w) if self.labels[y][x] == lbl]
            if not pixels:
                continue
            xs = [p[0] for p in pixels]
            ys = [p[1] for p in pixels]
            S = len(pixels)

            xmin, xmax = min(xs), max(xs)
            ymin, ymax = min(ys), max(ys)
            Cx_fast = (xmin + xmax) / 2.0
            Cy_fast = (ymin + ymax) / 2.0

            sum_x = sum(xs)
            sum_y = sum(ys)
            Cx_exact = sum_x / S if S != 0 else 0
            Cy_exact = sum_y / S if S != 0 else 0

            b = 0
            d = 0
            for (x, y) in pixels:
                top_boundary = (y == 0 or self.binary[y - 1][x] == 0)
                bottom_boundary = (y == self.h - 1 or self.binary[y + 1][x] == 0)
                left_boundary = (x == 0 or self.binary[y][x - 1] == 0)
                right_boundary = (x == self.w - 1 or self.binary[y][x + 1] == 0)

                if top_boundary: b += 1
                if bottom_boundary: b += 1
                if left_boundary: b += 1
                if right_boundary: b += 1

                if top_boundary and left_boundary: d += 1
                if top_boundary and right_boundary: d += 1
                if bottom_boundary and left_boundary: d += 1
                if bottom_boundary and right_boundary: d += 1

            sqrt2 = math.sqrt(2)
            P_fast = b
            P_exact = b - 2 * d + d * sqrt2
            round_fast = (P_fast ** 2) / S if S != 0 else 0
            round_exact = (P_exact ** 2) / S if S != 0 else 0

            self.objects.append({
                'id': lbl,
                'pixels': pixels,
                'area': S,
                'xmin': xmin, 'xmax': xmax, 'ymin': ymin, 'ymax': ymax,
                'sum_x': sum_x, 'sum_y': sum_y,
                'centroid_fast': (Cx_fast, Cy_fast),
                'centroid_exact': (Cx_exact, Cy_exact),
                'perimeter_fast': P_fast,
                'perimeter_exact': P_exact,
                'b': b, 'd': d,
                'roundness_fast': round_fast,
                'roundness_exact': round_exact
            })


class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Анализ бинарных объектов")
        self.geometry("1100x700")
        self.resizable(True, True)

        self.image_path = None
        self.original_image = None
        self.binary_matrix = None
        self.analyzer = None

        self.create_widgets()

    def create_widgets(self):
        control_frame = ttk.Frame(self)
        control_frame.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)

        self.btn_load = ttk.Button(control_frame, text="Загрузить изображение", command=self.load_image)
        self.btn_load.pack(side=tk.LEFT, padx=5)

        self.lbl_file = ttk.Label(control_frame, text="Файл не выбран", anchor=tk.W)
        self.lbl_file.pack(side=tk.LEFT, padx=10)

        img_frame = ttk.Frame(self)
        img_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        left_frame = ttk.Frame(img_frame)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        ttk.Label(left_frame, text="Исходное изображение", anchor=tk.CENTER).pack()
        self.canvas_orig = tk.Canvas(left_frame, bg='gray90', width=400, height=400)
        self.canvas_orig.pack(fill=tk.BOTH, expand=True)

        right_frame = ttk.Frame(img_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)
        ttk.Label(right_frame, text="Бинарное (Ч/Б) изображение", anchor=tk.CENTER).pack()
        self.canvas_bin = tk.Canvas(right_frame, bg='gray90', width=400, height=400)
        self.canvas_bin.pack(fill=tk.BOTH, expand=True)

        table_frame = ttk.Frame(self)
        table_frame.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True, padx=5, pady=5)

        columns = ('obj', 'area', 'cx_fast', 'cy_fast', 'cx_exact', 'cy_exact',
                   'perim_fast', 'perim_exact', 'round_fast', 'round_exact')
        self.tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=8)

        self.tree.heading('obj', text='Объект №')
        self.tree.heading('area', text='Площадь')
        self.tree.heading('cx_fast', text='Cx быстрый')
        self.tree.heading('cy_fast', text='Cy быстрый')
        self.tree.heading('cx_exact', text='Cx точный')
        self.tree.heading('cy_exact', text='Cy точный')
        self.tree.heading('perim_fast', text='Периметр быстрый')
        self.tree.heading('perim_exact', text='Периметр точный')
        self.tree.heading('round_fast', text='Округлость (fast)')
        self.tree.heading('round_exact', text='Округлость (exact)')

        self.tree.column('obj', width=70, anchor='center')
        for col in columns[1:]:
            self.tree.column(col, width=100, anchor='center')

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind('<Double-1>', self.on_tree_double_click)

    def load_image(self):
        filetypes = [
            ('Изображения', '*.png *.jpg *.jpeg *.bmp *.gif'),
            ('Все файлы', '*.*')
        ]
        filename = filedialog.askopenfilename(title="Выберите изображение", filetypes=filetypes)
        if not filename:
            return
        self.image_path = filename
        self.lbl_file.config(text=filename.split('/')[-1])
        try:
            self.original_image = Image.open(filename).convert('RGB')
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть файл:\n{e}")
            return
        self.process_image()

    def process_image(self):
        if self.original_image is None:
            return

        w, h = self.original_image.size
        gray_img = self.original_image.convert('L')
        self.binary_matrix = [[0] * w for _ in range(h)]
        pixels_gray = gray_img.load()

        for y in range(h):
            for x in range(w):
                if pixels_gray[x, y] < 124:
                    self.binary_matrix[y][x] = 1
                else:
                    self.binary_matrix[y][x] = 0

        self.analyzer = ObjectAnalyzer(self.binary_matrix)
        num = self.analyzer.connected_components()
        if num == 0:
            messagebox.showinfo("Результат", "На изображении не обнаружено объектов.")
            self.clear_results()
            return
        self.analyzer.compute_characteristics()
        self.update_table()
        self.draw_images()

    def update_table(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for obj in self.analyzer.objects:
            self.tree.insert('', tk.END, values=(
                obj['id'],
                obj['area'],
                f"{obj['centroid_fast'][0]:.1f}",
                f"{obj['centroid_fast'][1]:.1f}",
                f"{obj['centroid_exact'][0]:.1f}",
                f"{obj['centroid_exact'][1]:.1f}",
                obj['perimeter_fast'],
                f"{obj['perimeter_exact']:.3f}",
                f"{obj['roundness_fast']:.3f}",
                f"{obj['roundness_exact']:.3f}"
            ))

    def draw_images(self):
        if self.original_image is None:
            return
        orig_w, orig_h = self.original_image.size

        def resize_to_canvas(img, canvas):
            cw = canvas.winfo_width()
            ch = canvas.winfo_height()
            if cw <= 1: cw = 400
            if ch <= 1: ch = 400
            iw, ih = img.size
            scale = min(cw / iw, ch / ih)
            new_size = (int(iw * scale), int(ih * scale))
            return img.resize(new_size, Image.Resampling.LANCZOS)

        orig_resized = resize_to_canvas(self.original_image, self.canvas_orig)
        self.tk_orig = ImageTk.PhotoImage(orig_resized)
        self.canvas_orig.delete("all")
        cw, ch = self.canvas_orig.winfo_width(), self.canvas_orig.winfo_height()
        if cw <= 1: cw = 400
        if ch <= 1: ch = 400
        self.canvas_orig.create_image(cw // 2, ch // 2, image=self.tk_orig, anchor=tk.CENTER)

        bin_img = Image.new('RGB', (self.analyzer.w, self.analyzer.h), color=(255, 255, 255))
        draw = ImageDraw.Draw(bin_img)
        for y in range(self.analyzer.h):
            for x in range(self.analyzer.w):
                if self.binary_matrix[y][x] == 1:
                    draw.point((x, y), fill=(0, 0, 0))
        bin_resized = resize_to_canvas(bin_img, self.canvas_bin)
        self.tk_bin = ImageTk.PhotoImage(bin_resized)
        self.canvas_bin.delete("all")
        cw, ch = self.canvas_bin.winfo_width(), self.canvas_bin.winfo_height()
        if cw <= 1: cw = 400
        if ch <= 1: ch = 400
        self.canvas_bin.create_image(cw // 2, ch // 2, image=self.tk_bin, anchor=tk.CENTER)

    def clear_results(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.canvas_orig.delete("all")
        self.canvas_bin.delete("all")

    def on_tree_double_click(self, event):
        """Открывает окно с детальным расчётом и кнопкой для графика."""
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], 'values')
        obj_id = int(values[0])
        obj = next((o for o in self.analyzer.objects if o['id'] == obj_id), None)
        if obj is None:
            return

        sqrt2 = math.sqrt(2)
        details = (
            f"Объект №{obj['id']}\n"
            f"{'─' * 40}\n"
            f"Площадь (S) = {obj['area']} пикселей\n"
            f"Число единичных пикселей, образующих объект.\n\n"
            f"Центр масс (быстрый) — середина bounding box:\n"
            f"  Xmin = {obj['xmin']}, Xmax = {obj['xmax']}\n"
            f"  Ymin = {obj['ymin']}, Ymax = {obj['ymax']}\n"
            f"  Cx_fast = ({obj['xmin']} + {obj['xmax']}) / 2 = {obj['centroid_fast'][0]:.2f}\n"
            f"  Cy_fast = ({obj['ymin']} + {obj['ymax']}) / 2 = {obj['centroid_fast'][1]:.2f}\n\n"
            f"Центр масс (точный) — среднее арифметическое координат:\n"
            f"  Σx = {obj['sum_x']}, Σy = {obj['sum_y']}\n"
            f"  Cx_exact = {obj['sum_x']} / {obj['area']} = {obj['centroid_exact'][0]:.2f}\n"
            f"  Cy_exact = {obj['sum_y']} / {obj['area']} = {obj['centroid_exact'][1]:.2f}\n\n"
            f"Периметр (быстрый) — сумма граничных сторон:\n"
            f"  b = {obj['b']}\n\n"
            f"Периметр (точный) — с коррекцией диагональных переходов:\n"
            f"  b = {obj['b']}\n"
            f"  d = {obj['d']} (углы с двумя граничными сторонами)\n"
            f"  P_exact = b - 2·d + d·√2 = {obj['b']} - 2·{obj['d']} + {obj['d']}·{sqrt2:.4f} ≈ {obj['perimeter_exact']:.3f}\n\n"
            f"Коэффициент округлости O = P² / S:\n"
            f"  O_fast = ({obj['perimeter_fast']})² / {obj['area']} ≈ {obj['roundness_fast']:.3f}\n"
            f"  O_exact = ({obj['perimeter_exact']:.3f})² / {obj['area']} ≈ {obj['roundness_exact']:.3f}\n"
            f"  (Для идеального круга O ≈ 12.57)\n"
        )

        # Окно деталей
        win = tk.Toplevel(self)
        win.title(f"Детали объекта №{obj_id}")
        win.geometry("600x500")

        # Текстовая область (readonly)
        txt = tk.Text(win, wrap=tk.WORD, font=("Consolas", 10))
        txt.insert("1.0", details)
        txt.config(state=tk.DISABLED)

        # Кнопка для открытия графика
        btn_plot = ttk.Button(win, text="Показать объект на графике",
                              command=lambda: self.show_object_plot(obj))

        txt.pack(fill=tk.BOTH, expand=True, padx=5, pady=(5, 0))
        btn_plot.pack(pady=10)

    def show_object_plot(self, obj):
        """Открывает новое окно с matplotlib-графиком объекта."""
        # Создаём окно
        plot_win = tk.Toplevel(self)
        plot_win.title(f"График объекта №{obj['id']}")
        plot_win.geometry("600x600")

        # Создаём фигуру matplotlib
        fig, ax = plt.subplots(figsize=(6, 6))

        # Пиксели объекта: рисуем квадратики со стороной 1, начало в (x, y)
        for (x, y) in obj['pixels']:
            rect = Rectangle((x - 0.5, y - 0.5), 1, 1,       # чтобы квадратик был центрирован по координате
                             edgecolor='black', facecolor='cyan', alpha=0.7, linewidth=0.5)
            ax.add_patch(rect)

        # Центры масс
        ax.plot(obj['centroid_fast'][0], obj['centroid_fast'][1], 'ro', markersize=8, label='Центр масс (быстрый)')
        ax.plot(obj['centroid_exact'][0], obj['centroid_exact'][1], 'b*', markersize=12, label='Центр масс (точный)')

        # Настройка осей
        ax.set_xlim(obj['xmin'] - 2, obj['xmax'] + 2)
        ax.set_ylim(obj['ymin'] - 2, obj['ymax'] + 2)
        ax.set_xlabel('X')
        ax.set_ylabel('Y')
        ax.set_title(f'Объект №{obj["id"]} (площадь = {obj["area"]} пикселей)')
        ax.legend()
        ax.set_aspect('equal')
        ax.invert_yaxis()  # чтобы ось Y шла вниз, как на изображении
        ax.grid(True, linestyle='--', alpha=0.5)

        # Встраиваем в Tkinter
        canvas = FigureCanvasTkAgg(fig, master=plot_win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # Добавим кнопку закрытия (не обязательно, окно можно просто закрыть)
        ttk.Button(plot_win, text="Закрыть", command=plot_win.destroy).pack(pady=5)


if __name__ == "__main__":
    app = Application()
    app.mainloop()