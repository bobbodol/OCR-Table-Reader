

### 1. `table_ocr.py` (Python)

```python
# table_ocr.py — Python версия

import cv2
import numpy as np
import pytesseract
from PIL import Image
import csv
import json
import sys
import os
import argparse
from datetime import datetime
from colorama import init, Fore, Style

init(autoreset=True)

class TableOCR:
    def __init__(self, image_path, lang='eng', preprocess=True):
        self.image_path = image_path
        self.lang = lang
        self.preprocess = preprocess
        self.image = None
        self.table_cells = []
        self.headers = []
        self.data = []

    def load_image(self):
        self.image = cv2.imread(self.image_path)
        if self.image is None:
            raise ValueError("Не удалось загрузить изображение")
        return self.image

    def preprocess_image(self):
        """Предобработка изображения для улучшения OCR."""
        gray = cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)
        # Бинаризация
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # Удаление шума
        denoised = cv2.fastNlMeansDenoising(thresh, None, 10, 7, 21)
        return denoised

    def detect_table(self):
        """Обнаружение таблицы на изображении."""
        gray = cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Находим самый большой контур (предположительно таблица)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(largest)
            return x, y, w, h
        return 0, 0, self.image.shape[1], self.image.shape[0]

    def detect_lines(self):
        """Обнаружение линий таблицы (горизонтальных и вертикальных)."""
        gray = cv2.cvtColor(self.image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)

        # Горизонтальные линии
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
        horizontal = cv2.morphologyEx(edges, cv2.MORPH_OPEN, horizontal_kernel, iterations=2)

        # Вертикальные линии
        vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
        vertical = cv2.morphologyEx(edges, cv2.MORPH_OPEN, vertical_kernel, iterations=2)

        # Объединяем линии
        lines = cv2.addWeighted(horizontal, 0.5, vertical, 0.5, 0)

        # Находим координаты линий
        h_lines = []
        v_lines = []

        # Горизонтальные линии
        contours, _ = cv2.findContours(horizontal, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if w > 50:  # Минимальная длина
                h_lines.append(y + h // 2)

        # Вертикальные линии
        contours, _ = cv2.findContours(vertical, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if h > 50:  # Минимальная высота
                v_lines.append(x + w // 2)

        # Сортируем линии
        h_lines = sorted(set(h_lines))
        v_lines = sorted(set(v_lines))

        return h_lines, v_lines

    def extract_cells(self, h_lines, v_lines):
        """Извлечение ячеек таблицы по линиям."""
        cells = []
        for i in range(len(h_lines) - 1):
            row = []
            for j in range(len(v_lines) - 1):
                x1 = v_lines[j]
                x2 = v_lines[j + 1]
                y1 = h_lines[i]
                y2 = h_lines[i + 1]
                # Добавляем отступы для более точного захвата текста
                padding = 2
                x1 = max(0, x1 + padding)
                x2 = min(self.image.shape[1], x2 - padding)
                y1 = max(0, y1 + padding)
                y2 = min(self.image.shape[0], y2 - padding)
                if x2 > x1 and y2 > y1:
                    row.append((x1, y1, x2, y2))
                else:
                    row.append(None)
            cells.append(row)
        return cells

    def ocr_cell(self, cell):
        """Распознаёт текст в ячейке."""
        if cell is None:
            return ""
        x1, y1, x2, y2 = cell
        roi = self.image[y1:y2, x1:x2]
        if roi.size == 0:
            return ""
        # Преобразуем в PIL Image для Tesseract
        pil_img = Image.fromarray(cv2.cvtColor(roi, cv2.COLOR_BGR2RGB))
        text = pytesseract.image_to_string(pil_img, lang=self.lang).strip()
        return text

    def process(self):
        """Основная обработка таблицы."""
        self.load_image()

        if self.preprocess:
            processed = self.preprocess_image()
            self.image = cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR)

        print(Fore.CYAN + "🔍 Обнаружение таблицы...")
        h_lines, v_lines = self.detect_lines()

        if len(h_lines) < 2 or len(v_lines) < 2:
            print(Fore.YELLOW + "⚠️ Не удалось обнаружить линии таблицы. Используем контуры...")
            x, y, w, h = self.detect_table()
            h_lines = [y, y + h]
            v_lines = [x, x + w]

        print(f"📋 Обнаружено {len(h_lines)-1} строк и {len(v_lines)-1} столбцов")

        cells = self.extract_cells(h_lines, v_lines)

        # Распознаём текст в каждой ячейке
        print(Fore.CYAN + "📖 Распознавание текста в ячейках...")
        self.table_cells = []
        for row in cells:
            row_texts = [self.ocr_cell(cell) for cell in row]
            self.table_cells.append(row_texts)

        # Определяем заголовки (первая строка)
        if self.table_cells:
            self.headers = self.table_cells[0]
            self.data = self.table_cells[1:]

        return self.table_cells

    def export_csv(self, filename=None):
        if not self.table_cells:
            print(Fore.YELLOW + "Нет данных для экспорта.")
            return
        if filename is None:
            base = os.path.splitext(self.image_path)[0]
            filename = f"{base}.csv"

        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            for row in self.table_cells:
                writer.writerow(row)

        print(Fore.GREEN + f"💾 Экспорт CSV: {filename}")

    def export_json(self, filename=None):
        if not self.table_cells:
            print(Fore.YELLOW + "Нет данных для экспорта.")
            return
        if filename is None:
            base = os.path.splitext(self.image_path)[0]
            filename = f"{base}.json"

        # Структурируем данные
        if self.headers:
            data = []
            for row in self.data:
                entry = {}
                for i, header in enumerate(self.headers):
                    if i < len(row):
                        entry[header] = row[i]
                data.append(entry)
        else:
            data = self.table_cells

        result = {
            "source": self.image_path,
            "timestamp": datetime.now().isoformat(),
            "headers": self.headers,
            "data": data
        }

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        print(Fore.GREEN + f"💾 Экспорт JSON: {filename}")

    def print_table(self):
        if not self.table_cells:
            print(Fore.YELLOW + "Нет данных для отображения.")
            return

        print(Fore.CYAN + "\n📊 Результат:")
        print("─" * 60)
        if self.headers:
            print(" | ".join(self.headers))
            print("─" * 60)
            for row in self.data:
                print(" | ".join(row))
        else:
            for row in self.table_cells:
                print(" | ".join(row))
        print("─" * 60)

def main():
    parser = argparse.ArgumentParser(description='OCR Table Reader')
    parser.add_argument('image', help='Путь к изображению')
    parser.add_argument('--lang', default='eng', help='Язык OCR (по умолчанию eng)')
    parser.add_argument('--export-csv', action='store_true', help='Экспорт в CSV')
    parser.add_argument('--export-json', action='store_true', help='Экспорт в JSON')
    parser.add_argument('--no-preprocess', action='store_true', help='Отключить предобработку')
    args = parser.parse_args()

    if not os.path.exists(args.image):
        print(Fore.RED + f"❌ Файл не найден: {args.image}")
        sys.exit(1)

    print(Fore.CYAN + "📊 OCR Table Reader (Python)")
    print(f"📂 Обработка: {args.image}")

    reader = TableOCR(args.image, args.lang, not args.no_preprocess)
    reader.process()
    reader.print_table()

    if args.export_csv:
        reader.export_csv()
    if args.export_json:
        reader.export_json()

if __name__ == "__main__":
    main()
