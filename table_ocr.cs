// table_ocr.cs — C# версия

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using OpenCvSharp;
using Tesseract;

class TableOCR {
    private string imagePath;
    private string lang;
    private bool preprocess;
    private List<string> headers = new List<string>();
    private List<List<string>> data = new List<List<string>>();

    public TableOCR(string imagePath, string lang, bool preprocess) {
        this.imagePath = imagePath;
        this.lang = lang;
        this.preprocess = preprocess;
    }

    private Mat LoadImage() {
        var img = Cv2.ImRead(imagePath);
        if (img.Empty()) {
            throw new Exception("Не удалось загрузить изображение");
        }
        return img;
    }

    private (List<int>, List<int>) DetectLines(Mat img) {
        var gray = new Mat();
        Cv2.CvtColor(img, gray, ColorConversionCodes.BGR2GRAY);
        var edges = new Mat();
        Cv2.Canny(gray, edges, 50, 150);

        var hLines = new List<int>();
        var vLines = new List<int>();

        // Горизонтальные линии
        var hKernel = Cv2.GetStructuringElement(MorphShapes.Rect, new Size(40, 1));
        var horizontal = new Mat();
        Cv2.MorphologyEx(edges, horizontal, MorphTypes.Open, hKernel);

        // Вертикальные линии
        var vKernel = Cv2.GetStructuringElement(MorphShapes.Rect, new Size(1, 40));
        var vertical = new Mat();
        Cv2.MorphologyEx(edges, vertical, MorphTypes.Open, vKernel);

        Cv2.FindContours(horizontal, out var hContours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);
        foreach (var cnt in hContours) {
            var rect = Cv2.BoundingRect(cnt);
            if (rect.Width > 50) {
                hLines.Add(rect.Y + rect.Height / 2);
            }
        }

        Cv2.FindContours(vertical, out var vContours, out _, RetrievalModes.External, ContourApproximationModes.ApproxSimple);
        foreach (var cnt in vContours) {
            var rect = Cv2.BoundingRect(cnt);
            if (rect.Height > 50) {
                vLines.Add(rect.X + rect.Width / 2);
            }
        }

        return (hLines.OrderBy(x => x).ToList(), vLines.OrderBy(x => x).ToList());
    }

    private string OcrCell(Mat img, int x1, int y1, int x2, int y2) {
        if (x2 <= x1 || y2 <= y1) return "";
        var roi = new Mat(img, new Rect(x1, y1, x2 - x1, y2 - y1));
        string tmpFile = Path.GetTempFileName() + ".png";
        Cv2.ImWrite(tmpFile, roi);
        using (var engine = new TesseractEngine("./tessdata", lang, EngineMode.Default)) {
            using (var tImg = Pix.LoadFromFile(tmpFile)) {
                using (var page = engine.Process(tImg)) {
                    File.Delete(tmpFile);
                    return page.GetText().Trim();
                }
            }
        }
    }

    public void Process() {
        var img = LoadImage();
        Console.WriteLine("🔍 Обнаружение таблицы...");

        var (hLines, vLines) = DetectLines(img);

        if (hLines.Count < 2 || vLines.Count < 2) {
            Console.WriteLine("⚠️ Не удалось обнаружить линии таблицы. Используем весь кадр.");
            hLines = new List<int> { 0, img.Rows };
            vLines = new List<int> { 0, img.Cols };
        }

        Console.WriteLine($"📋 Обнаружено {hLines.Count-1} строк и {vLines.Count-1} столбцов");

        var cells = new List<List<string>>();
        for (int i = 0; i < hLines.Count - 1; i++) {
            var row = new List<string>();
            for (int j = 0; j < vLines.Count - 1; j++) {
                string text = OcrCell(img, vLines[j], hLines[i], vLines[j+1], hLines[i+1]);
                row.Add(text);
            }
            cells.Add(row);
        }

        if (cells.Count > 0) {
            headers = cells[0];
            data = cells.Skip(1).ToList();
        }
    }

    public void PrintTable() {
        Console.WriteLine("\n📊 Результат:");
        Console.WriteLine(new string('─', 60));
        if (headers.Count > 0) {
            Console.WriteLine(string.Join(" | ", headers));
            Console.WriteLine(new string('─', 60));
        }
        foreach (var row in data) {
            Console.WriteLine(string.Join(" | ", row));
        }
        Console.WriteLine(new string('─', 60));
    }

    public static void Main(string[] args) {
        string imagePath = null;
        string lang = "eng";
        bool exportCSV = false, exportJSON = false;

        for (int i = 0; i < args.Length; i++) {
            if (args[i] == "--lang") lang = args[++i];
            else if (args[i] == "--export-csv") exportCSV = true;
            else if (args[i] == "--export-json") exportJSON = true;
            else if (!args[i].StartsWith("-")) imagePath = args[i];
        }

        if (imagePath == null) {
            Console.WriteLine("Usage: dotnet run <image> [--lang eng] [--export-csv] [--export-json]");
            return;
        }

        Console.WriteLine("\u001B[36m📊 OCR Table Reader (C#)\u001B[0m");
        Console.WriteLine($"📂 Обработка: {imagePath}");

        var reader = new TableOCR(imagePath, lang, true);
        reader.Process();
        reader.PrintTable();
    }
}
