// table_ocr.go — Go версия

package main

import (
	"encoding/csv"
	"encoding/json"
	"flag"
	"fmt"
	"image"
	"image/color"
	_ "image/gif"
	_ "image/jpeg"
	_ "image/png"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/otiai10/gosseract/v2"
	"gocv.io/x/gocv"
)

type TableOCR struct {
	imagePath string
	lang      string
	preprocess bool
	headers   []string
	data      [][]string
}

func NewTableOCR(imagePath, lang string, preprocess bool) *TableOCR {
	return &TableOCR{
		imagePath:  imagePath,
		lang:       lang,
		preprocess: preprocess,
	}
}

func (t *TableOCR) detectLines(img gocv.Mat) ([]int, []int) {
	gray := gocv.NewMat()
	defer gray.Close()
	gocv.CvtColor(img, &gray, gocv.ColorBGRToGray)

	edges := gocv.NewMat()
	defer edges.Close()
	gocv.Canny(gray, &edges, 50, 150)

	// Горизонтальные линии
	horizontalKernel := gocv.GetStructuringElement(gocv.MorphRect, image.Pt(40, 1))
	horizontal := gocv.NewMat()
	defer horizontal.Close()
	gocv.MorphologyEx(edges, &horizontal, gocv.MorphOpen, horizontalKernel)

	// Вертикальные линии
	verticalKernel := gocv.GetStructuringElement(gocv.MorphRect, image.Pt(1, 40))
	vertical := gocv.NewMat()
	defer vertical.Close()
	gocv.MorphologyEx(edges, &vertical, gocv.MorphOpen, verticalKernel)

	hLines := []int{}
	vLines := []int{}

	// Находим горизонтальные линии
	contours := gocv.FindContours(horizontal, gocv.RetrievalExternal, gocv.ChainApproxSimple)
	for i := 0; i < contours.Size(); i++ {
		cnt := contours.At(i)
		rect := gocv.BoundingRect(cnt)
		if rect.Width > 50 {
			hLines = append(hLines, rect.Y+rect.Height/2)
		}
	}
	contours.Close()

	// Находим вертикальные линии
	contours = gocv.FindContours(vertical, gocv.RetrievalExternal, gocv.ChainApproxSimple)
	for i := 0; i < contours.Size(); i++ {
		cnt := contours.At(i)
		rect := gocv.BoundingRect(cnt)
		if rect.Height > 50 {
			vLines = append(vLines, rect.X+rect.Width/2)
		}
	}
	contours.Close()

	return hLines, vLines
}

func (t *TableOCR) extractCells(img gocv.Mat, hLines, vLines []int) [][]string {
	cells := [][]string{}
	for i := 0; i < len(hLines)-1; i++ {
		row := []string{}
		for j := 0; j < len(vLines)-1; j++ {
			x1 := vLines[j] + 2
			x2 := vLines[j+1] - 2
			y1 := hLines[i] + 2
			y2 := hLines[i+1] - 2
			if x2 <= x1 || y2 <= y1 {
				row = append(row, "")
				continue
			}
			roi := img.Region(image.Rect(x1, y1, x2, y2))
			defer roi.Close()
			// Сохраняем ROI во временный файл для OCR
			tmpFile := filepath.Join(os.TempDir(), "roi.png")
			gocv.IMWrite(tmpFile, roi)

			client := gosseract.NewClient()
			defer client.Close()
			client.SetLanguage(t.lang)
			client.SetImage(tmpFile)
			text, _ := client.Text()
			os.Remove(tmpFile)
			row = append(row, strings.TrimSpace(text))
		}
		cells = append(cells, row)
	}
	return cells
}

func (t *TableOCR) process() ([][]string, error) {
	img := gocv.IMRead(t.imagePath, gocv.IMReadColor)
	if img.Empty() {
		return nil, fmt.Errorf("не удалось загрузить изображение")
	}
	defer img.Close()

	fmt.Println("🔍 Обнаружение таблицы...")
	hLines, vLines := t.detectLines(img)

	if len(hLines) < 2 || len(vLines) < 2 {
		fmt.Println("⚠️ Не удалось обнаружить линии таблицы. Используем весь кадр.")
		hLines = []int{0, img.Rows()}
		vLines = []int{0, img.Cols()}
	}

	fmt.Printf("📋 Обнаружено %d строк и %d столбцов\n", len(hLines)-1, len(vLines)-1)

	fmt.Println("📖 Распознавание текста в ячейках...")
	cells := t.extractCells(img, hLines, vLines)

	if len(cells) > 0 {
		t.headers = cells[0]
		t.data = cells[1:]
	}

	return cells, nil
}

func (t *TableOCR) exportCSV(filename string) error {
	if filename == "" {
		base := strings.TrimSuffix(t.imagePath, filepath.Ext(t.imagePath))
		filename = base + ".csv"
	}
	file, err := os.Create(filename)
	if err != nil {
		return err
	}
	defer file.Close()

	writer := csv.NewWriter(file)
	defer writer.Flush()

	rows := [][]string{}
	if len(t.headers) > 0 {
		rows = append(rows, t.headers)
	}
	rows = append(rows, t.data...)

	for _, row := range rows {
		writer.Write(row)
	}
	fmt.Printf("💾 Экспорт CSV: %s\n", filename)
	return nil
}

func (t *TableOCR) exportJSON(filename string) error {
	if filename == "" {
		base := strings.TrimSuffix(t.imagePath, filepath.Ext(t.imagePath))
		filename = base + ".json"
	}

	data := map[string]interface{}{
		"source":    t.imagePath,
		"timestamp": time.Now().Format(time.RFC3339),
		"headers":   t.headers,
		"data":      t.data,
	}

	jsonData, err := json.MarshalIndent(data, "", "  ")
	if err != nil {
		return err
	}
	os.WriteFile(filename, jsonData, 0644)
	fmt.Printf("💾 Экспорт JSON: %s\n", filename)
	return nil
}

func (t *TableOCR) printTable() {
	if len(t.headers) == 0 && len(t.data) == 0 {
		fmt.Println("Нет данных для отображения.")
		return
	}
	fmt.Println("\n📊 Результат:")
	fmt.Println(strings.Repeat("─", 60))
	if len(t.headers) > 0 {
		fmt.Println(strings.Join(t.headers, " | "))
		fmt.Println(strings.Repeat("─", 60))
	}
	for _, row := range t.data {
		fmt.Println(strings.Join(row, " | "))
	}
	fmt.Println(strings.Repeat("─", 60))
}

func main() {
	lang := flag.String("lang", "eng", "Язык OCR")
	exportCSV := flag.Bool("export-csv", false, "Экспорт в CSV")
	exportJSON := flag.Bool("export-json", false, "Экспорт в JSON")
	noPreprocess := flag.Bool("no-preprocess", false, "Отключить предобработку")
	flag.Parse()

	if flag.NArg() < 1 {
		fmt.Println("Usage: go run table_ocr.go <image> [--lang eng] [--export-csv] [--export-json]")
		os.Exit(1)
	}
	imagePath := flag.Arg(0)

	fmt.Println("\x1b[36m📊 OCR Table Reader (Go)\x1b[0m")
	fmt.Printf("📂 Обработка: %s\n", imagePath)

	reader := NewTableOCR(imagePath, *lang, !*noPreprocess)
	cells, err := reader.process()
	if err != nil {
		fmt.Printf("\x1b[31m❌ Ошибка: %v\x1b[0m\n", err)
		os.Exit(1)
	}

	if len(cells) == 0 {
		fmt.Println("❌ Не удалось распознать таблицу.")
		os.Exit(1)
	}

	reader.printTable()

	if *exportCSV {
		reader.exportCSV("")
	}
	if *exportJSON {
		reader.exportJSON("")
	}
}
