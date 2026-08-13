<?php
// table_ocr.php — PHP версия

require_once 'vendor/autoload.php';

use thiagoalessio\TesseractOCR\TesseractOCR;

class TableOCR {
    private $imagePath;
    private $lang;
    private $headers = [];
    private $data = [];

    public function __construct($imagePath, $lang = 'eng') {
        $this->imagePath = $imagePath;
        $this->lang = $lang;
    }

    private function loadImage() {
        $img = new Imagick($this->imagePath);
        return $img;
    }

    private function detectLines($img) {
        // Упрощённая версия: используем размеры
        $hLines = [0, $img->getImageHeight()];
        $vLines = [0, $img->getImageWidth()];
        return [$hLines, $vLines];
    }

    private function ocrCell($img, $x1, $y1, $x2, $y2) {
        if ($x2 <= $x1 || $y2 <= $y1) return "";
        $roi = clone $img;
        $roi->cropImage($x2 - $x1, $y2 - $y1, $x1, $y1);
        $tmpFile = tempnam(sys_get_temp_dir(), 'ocr_') . '.png';
        $roi->writeImage($tmpFile);
        $text = (new TesseractOCR($tmpFile))->lang($this->lang)->run();
        unlink($tmpFile);
        return trim($text);
    }

    public function process() {
        echo "🔍 Обнаружение таблицы...\n";
        $img = $this->loadImage();
        list($hLines, $vLines) = $this->detectLines($img);

        if (count($hLines) < 2 || count($vLines) < 2) {
            echo "⚠️ Не удалось обнаружить линии таблицы. Используем весь кадр.\n";
        }

        echo "📋 Обнаружено " . (count($hLines)-1) . " строк и " . (count($vLines)-1) . " столбцов\n";
        echo "📖 Распознавание текста в ячейках...\n";

        $cells = [];
        for ($i = 0; $i < count($hLines)-1; $i++) {
            $row = [];
            for ($j = 0; $j < count($vLines)-1; $j++) {
                $text = $this->ocrCell($img, $vLines[$j], $hLines[$i], $vLines[$j+1], $hLines[$i+1]);
                $row[] = $text;
            }
            $cells[] = $row;
        }

        if (!empty($cells)) {
            $this->headers = $cells[0];
            $this->data = array_slice($cells, 1);
        }
        $img->clear();
    }

    public function printTable() {
        echo "\n📊 Результат:\n";
        echo str_repeat("─", 60) . "\n";
        if (!empty($this->headers)) {
            echo implode(" | ", $this->headers) . "\n";
            echo str_repeat("─", 60) . "\n";
        }
        foreach ($this->data as $row) {
            echo implode(" | ", $row) . "\n";
        }
        echo str_repeat("─", 60) . "\n";
    }

    public function exportCSV($filename = null) {
        if (!$filename) {
            $filename = pathinfo($this->imagePath, PATHINFO_FILENAME) . '.csv';
        }
        $fp = fopen($filename, 'w');
        if (!empty($this->headers)) {
            fputcsv($fp, $this->headers);
        }
        foreach ($this->data as $row) {
            fputcsv($fp, $row);
        }
        fclose($fp);
        echo "💾 Экспорт CSV: $filename\n";
    }

    public function exportJSON($filename = null) {
        if (!$filename) {
            $filename = pathinfo($this->imagePath, PATHINFO_FILENAME) . '.json';
        }
        $data = [
            'source' => $this->imagePath,
            'timestamp' => date('c'),
            'headers' => $this->headers,
            'data' => $this->data
        ];
        file_put_contents($filename, json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE));
        echo "💾 Экспорт JSON: $filename\n";
    }
}

function main($argv) {
    $imagePath = null;
    $lang = 'eng';
    $exportCSV = false;
    $exportJSON = false;

    for ($i = 1; $i < count($argv); $i++) {
        if ($argv[$i] == '--lang') { $lang = $argv[++$i]; }
        else if ($argv[$i] == '--export-csv') { $exportCSV = true; }
        else if ($argv[$i] == '--export-json') { $exportJSON = true; }
        else if (!str_starts_with($argv[$i], '-')) { $imagePath = $argv[$i]; }
    }

    if (!$imagePath) {
        echo "Usage: php table_ocr.php <image> [--lang eng] [--export-csv] [--export-json]\n";
        exit(1);
    }

    echo "\033[36m📊 OCR Table Reader (PHP)\033[0m\n";
    echo "📂 Обработка: $imagePath\n";

    $reader = new TableOCR($imagePath, $lang);
    $reader->process();
    $reader->printTable();

    if ($exportCSV) $reader->exportCSV();
    if ($exportJSON) $reader->exportJSON();
}

$argc = $_SERVER['argc'] ?? 0;
$argv = $_SERVER['argv'] ?? [];
main($argv);
?>
