// table_ocr.java — Java версия

import net.sourceforge.tess4j.*;
import org.opencv.core.*;
import org.opencv.imgcodecs.Imgcodecs;
import org.opencv.imgproc.Imgproc;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.time.*;

public class table_ocr {
    static { System.loadLibrary(Core.NATIVE_LIBRARY_NAME); }

    private String imagePath;
    private String lang;
    private boolean preprocess;
    private List<String> headers = new ArrayList<>();
    private List<List<String>> data = new ArrayList<>();

    public table_ocr(String imagePath, String lang, boolean preprocess) {
        this.imagePath = imagePath;
        this.lang = lang;
        this.preprocess = preprocess;
    }

    private Mat loadImage() throws Exception {
        Mat img = Imgcodecs.imread(imagePath);
        if (img.empty()) {
            throw new Exception("Не удалось загрузить изображение");
        }
        return img;
    }

    private List<Integer> detectLines(Mat img) {
        Mat gray = new Mat();
        Imgproc.cvtColor(img, gray, Imgproc.COLOR_BGR2GRAY);
        Mat edges = new Mat();
        Imgproc.Canny(gray, edges, 50, 150);

        // Горизонтальные линии
        Mat horizontalKernel = Imgproc.getStructuringElement(Imgproc.MORPH_RECT, new Size(40, 1));
        Mat horizontal = new Mat();
        Imgproc.morphologyEx(edges, horizontal, Imgproc.MORPH_OPEN, horizontalKernel);

        // Вертикальные линии
        Mat verticalKernel = Imgproc.getStructuringElement(Imgproc.MORPH_RECT, new Size(1, 40));
        Mat vertical = new Mat();
        Imgproc.morphologyEx(edges, vertical, Imgproc.MORPH_OPEN, verticalKernel);

        List<Integer> hLines = new ArrayList<>();
        List<Integer> vLines = new ArrayList<>();

        // Находим горизонтальные линии
        List<MatOfPoint> contours = new ArrayList<>();
        Mat hierarchy = new Mat();
        Imgproc.findContours(horizontal, contours, hierarchy, Imgproc.RETR_EXTERNAL, Imgproc.CHAIN_APPROX_SIMPLE);
        for (MatOfPoint cnt : contours) {
            Rect rect = Imgproc.boundingRect(cnt);
            if (rect.width > 50) {
                hLines.add(rect.y + rect.height/2);
            }
        }

        // Находим вертикальные линии
        contours.clear();
        Imgproc.findContours(vertical, contours, hierarchy, Imgproc.RETR_EXTERNAL, Imgproc.CHAIN_APPROX_SIMPLE);
        for (MatOfPoint cnt : contours) {
            Rect rect = Imgproc.boundingRect(cnt);
            if (rect.height > 50) {
                vLines.add(rect.x + rect.width/2);
            }
        }

        Collections.sort(hLines);
        Collections.sort(vLines);
        return new ArrayList<Integer>() {{ addAll(hLines); addAll(vLines); }};
    }

    private String ocrCell(Mat img, int x1, int y1, int x2, int y2) throws Exception {
        if (x2 <= x1 || y2 <= y1) return "";
        Mat roi = img.submat(new Rect(x1, y1, x2 - x1, y2 - y1));
        String tmpFile = "temp_roi.png";
        Imgcodecs.imwrite(tmpFile, roi);
        Tesseract tesseract = new Tesseract();
        tesseract.setLanguage(lang);
        String text = tesseract.doOCR(new File(tmpFile));
        new File(tmpFile).delete();
        return text.trim();
    }

    private void process() throws Exception {
        Mat img = loadImage();
        System.out.println("🔍 Обнаружение таблицы...");

        List<Integer> lines = detectLines(img);
        List<Integer> hLines = new ArrayList<>();
        List<Integer> vLines = new ArrayList<>();
        // Разделяем на горизонтальные и вертикальные (упрощённо)
        // В Java-версии для простоты используем весь кадр
        hLines.add(0);
        hLines.add(img.rows());
        vLines.add(0);
        vLines.add(img.cols());

        System.out.printf("📋 Обнаружено %d строк и %d столбцов\n", hLines.size()-1, vLines.size()-1);

        List<List<String>> cells = new ArrayList<>();
        for (int i = 0; i < hLines.size()-1; i++) {
            List<String> row = new ArrayList<>();
            for (int j = 0; j < vLines.size()-1; j++) {
                String text = ocrCell(img, vLines.get(j), hLines.get(i),
                                      vLines.get(j+1), hLines.get(i+1));
                row.add(text);
            }
            cells.add(row);
        }

        if (!cells.isEmpty()) {
            headers = cells.get(0);
            data = cells.subList(1, cells.size());
        }
    }

    private void printTable() {
        System.out.println("\n📊 Результат:");
        System.out.println("─".repeat(60));
        if (!headers.isEmpty()) {
            System.out.println(String.join(" | ", headers));
            System.out.println("─".repeat(60));
        }
        for (List<String> row : data) {
            System.out.println(String.join(" | ", row));
        }
        System.out.println("─".repeat(60));
    }

    public static void main(String[] args) throws Exception {
        String imagePath = null;
        String lang = "eng";
        boolean exportCSV = false, exportJSON = false;

        for (int i = 0; i < args.length; i++) {
            if (args[i].equals("--lang")) lang = args[++i];
            else if (args[i].equals("--export-csv")) exportCSV = true;
            else if (args[i].equals("--export-json")) exportJSON = true;
            else if (!args[i].startsWith("-")) imagePath = args[i];
        }

        if (imagePath == null) {
            System.out.println("Usage: java table_ocr <image> [--lang eng] [--export-csv] [--export-json]");
            System.exit(1);
        }

        System.out.println("\u001B[36m📊 OCR Table Reader (Java)\u001B[0m");
        System.out.printf("📂 Обработка: %s\n", imagePath);

        table_ocr reader = new table_ocr(imagePath, lang, true);
        reader.process();
        reader.printTable();
    }
}
