import sys
import os
import re
import math
import fitz
import pytesseract
import pandas as pd
import customtkinter as ctk
from PIL import Image
import io
from datetime import datetime

# Настройка Tesseract
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

class VentCombine(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VENT-COMBINE AI PRO v4.0")
        self.geometry("900x700")

        # --- ИНЖЕНЕРНЫЕ КОНСТАНТЫ ---
        self.STEEL_DENSITY = 7.85  # кг/м2 при толщине 1мм
        self.PRICE_PER_M2 = 950    # Средняя цена за м2 оцинковки с работой

        # UI
        self.setup_ui()

    def setup_ui(self):
        self.header = ctk.CTkLabel(self, text="ИНЖЕНЕРНЫЙ КОМБАЙН ВЕНТИЛЯЦИИ", font=("Arial", 26, "bold"))
        self.header.pack(pady=20)

        # Панель кнопок
        self.btn_frame = ctk.CTkFrame(self)
        self.btn_frame.pack(pady=10, fill="x", padx=20)

        self.btn_folder = ctk.CTkButton(self.btn_frame, text="📁 ВЫБРАТЬ ПАПКУ С PDF", command=self.process_batch, fg_color="#27ae60")
        self.btn_folder.pack(side="left", padx=20, pady=10)

        self.btn_file = ctk.CTkButton(self.btn_frame, text="📄 ВЫБРАТЬ ОДИН ФАЙЛ", command=self.process_single)
        self.btn_file.pack(side="left", padx=20, pady=10)

        # Консоль
        self.console = ctk.CTkTextbox(self, width=850, height=400, font=("Consolas", 12))
        self.console.pack(pady=10)

        self.status = ctk.CTkLabel(self, text="Система готова к пакетной обработке", text_color="gray")
        self.status.pack()

    def log(self, msg):
        self.console.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        self.console.see("end")
        self.update()

    def get_steel_thickness(self, size_val):
        """Автоматическое определение толщины стали по ГОСТ на основе размера"""
        if size_val <= 450: return 0.5
        if size_val <= 800: return 0.6
        return 0.7

    def parse_logic(self, text):
        """Глубокий анализ инженерных данных"""
        clean = " ".join(text.split())
        rect = re.search(r'(\d{2,4})\s*[хx*X]\s*(\d{2,4})', clean)
        circ = re.search(r'[фdдD=]\s*(\d{2,4})', clean, re.IGNORECASE)

        if rect:
            a, b = map(int, rect.groups())
            w, h = (a, b) if a >= b else (b, a)
            area_pm = ((w + h) * 2 / 1000)
            thick = self.get_steel_thickness(w)
            weight = area_pm * thick * self.STEEL_DENSITY
            return "Прямоугольный", f"{w}x{h}", round(area_pm, 3), round(weight, 2), thick, w
            
        if circ:
            d = int(circ.group(1))
            area_pm = (math.pi * d / 1000)
            thick = self.get_steel_thickness(d)
            weight = area_pm * thick * self.STEEL_DENSITY
            return "Круглый", f"ф{d}", round(area_pm, 3), round(weight, 2), thick, d
            
        return None, None, 0, 0, 0, 0

    def process_engine(self, file_path):
        self.log(f"Обработка: {os.path.basename(file_path)}")
        doc = fitz.open(file_path)
        data = []

        for i, page in enumerate(doc):
            text = page.get_text().strip()
            if len(text) < 40:
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                img = Image.open(io.BytesIO(pix.tobytes()))
                text = pytesseract.image_to_string(img, lang='rus+eng')

            for line in text.split('\n'):
                v_type, v_size, v_area, v_weight, v_thick, v_key = self.parse_logic(line)
                if v_type:
                    data.append({
                        "Файл": os.path.basename(file_path),
                        "Тип": v_type,
                        "Размер": v_size,
                        "Толщина (мм)": v_thick,
                        "Площадь (м2/п.м.)": v_area,
                        "Вес (кг/п.м.)": v_weight,
                        "Цена за п.м. (руб)": round(v_area * self.PRICE_PER_M2, 2),
                        "sort": v_key
                    })
        return data

    def save_report(self, all_data):
        if not all_data:
            self.log("❌ Данные не найдены!")
            return

        df = pd.DataFrame(all_data)
        df = df.drop_duplicates(subset=['Размер', 'Файл'])
        df = df.sort_values(by=['Файл', 'Тип', 'sort'], ascending=[True, False, True])
        df = df.drop(columns=['sort'])

        # Считаем итоги
        total_area = df['Площадь (м2/п.м.)'].sum()
        total_price = df['Цена за п.м. (руб)'].sum()

        output = "ENGINEERING_TOTAL_REPORT.xlsx"
        df.to_excel(output, index=False)
        
        self.log(f"\n🏆 ОТЧЕТ ГОТОВ: {output}")
        self.log(f"Общая площадь: {round(total_area, 2)} м2")
        self.log(f"Предварительный бюджет: {round(total_price, 2)} руб.")
        os.startfile(output)

    def process_single(self):
        path = ctk.filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if path:
            data = self.process_engine(path)
            self.save_report(data)

    def process_batch(self):
        folder = ctk.filedialog.askdirectory()
        if folder:
            all_results = []
            files = [os.path.join(folder, f) for f in os.listdir(folder) if f.endswith('.pdf')]
            self.log(f"Найдено файлов: {len(files)}")
            
            for f in files:
                all_results.extend(self.process_engine(f))
            
            self.save_report(all_results)

if __name__ == "__main__":
    app = VentCombine()
    app.mainloop()
