// table_ocr.js — JavaScript версия

const Tesseract = require('tesseract.js');
const cv = require('opencv4nodejs');
const fs = require('fs');
const path = require('path');

class TableOCR {
    constructor(imagePath, lang = 'eng', preprocess = true) {
        this.imagePath = imagePath;
        this.lang = lang;
        this.preprocess = preprocess;
        this.headers = [];
        this.data = [];
    }

    async loadImage() {
        const src = cv.imread(this.imagePath);
        if (src.empty) {
            throw new Error('Не удалось загрузить изображение');
        }
        return src;
    }

    detectLines(img) {
        const gray = img.cvtColor(cv.COLOR_BGR2GRAY);
        const edges = gray.canny(50, 150);

        // Горизонтальные линии
        const horizontalKernel = cv.getStructuringElement(cv.MORPH_RECT, new cv.Size(40, 1));
        const horizontal = edges.morphologyEx(horizontalKernel, cv.MORPH_OPEN);

        // Вертикальные линии
        const verticalKernel = cv.getStructuringElement(cv.MORPH_RECT, new cv.Size(1, 40));
        const vertical = edges.morphologyEx(verticalKernel, cv.MORPH_OPEN);

        const hLines = [];
        const vLines = [];

        // Находим горизонтальные линии
        const hContours = horizontal.findContours(cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE);
        for (const cnt of hContours) {
            const rect = cnt.boundingRect();
            if (rect.width > 50) {
                hLines.push(rect.y + Math.floor(rect.height / 2));
            }
        }

        // Находим вертикальные линии
        const vContours = vertical.findContours(cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE);
        for (const cnt of vContours) {
            const rect = cnt.boundingRect();
            if (rect.height > 50) {
                vLines.push(rect.x + Math.floor(rect.width / 2));
            }
        }

        return [hLines, vLines];
    }

    async extractCells(img, hLines, vLines) {
        const cells = [];
        for (let i = 0; i < hLines.length - 1; i++) {
            const row = [];
            for (let j = 0; j < vLines.length - 1; j++) {
                const x1 = vLines[j] + 2;
                const x2 = vLines[j + 1] - 2;
                const y1 = hLines[i] + 2;
                const y2 = hLines[i + 1] - 2;
                if (x2 <= x1 || y2 <= y1) {
                    row.push('');
                    continue;
                }
                const roi = img.getRegion(new cv.Rect(x1, y1, x2 - x1, y2 - y1));
                const tmpFile = path.join(__dirname, 'temp_roi.png');
                cv.imwrite(tmpFile, roi);
                const result = await Tesseract.recognize(tmpFile, this.lang);
                fs.unlinkSync(tmpFile);
                row.push(result.data.text.trim());
            }
            cells.push(row);
        }
        return cells;
    }

    async process() {
        console.log('🔍 Обнаружение таблицы...');
        const img = await this.loadImage();
        const [hLines, vLines] = this.detectLines(img);

        if (hLines.length < 2 || vLines.length < 2) {
            console.log('⚠️ Не удалось обнаружить линии таблицы. Используем весь кадр.');
            hLines.push(0, img.rows);
            vLines.push(0, img.cols);
        }

        console.log(`📋 Обнаружено ${hLines.length-1} строк и ${vLines.length-1} столбцов`);
        console.log('📖 Распознавание текста в ячейках...');

        const cells = await this.extractCells(img, hLines, vLines);

        if (cells.length > 0) {
            this.headers = cells[0];
            this.data = cells.slice(1);
        }

        return cells;
    }

    exportCSV(filename) {
        if (!filename) {
            const base = path.basename(this.imagePath, path.extname(this.imagePath));
            filename = `${base}.csv`;
        }
        let csv = '';
        if (this.headers.length > 0) {
            csv += this.headers.join(',') + '\n';
        }
        for (const row of this.data) {
            csv += row.join(',') + '\n';
        }
        fs.writeFileSync(filename, csv);
        console.log(`💾 Экспорт CSV: ${filename}`);
    }

    exportJSON(filename) {
        if (!filename) {
            const base = path.basename(this.imagePath, path.extname(this.imagePath));
            filename = `${base}.json`;
        }
        const data = {
            source: this.imagePath,
            timestamp: new Date().toISOString(),
            headers: this.headers,
            data: this.data
        };
        fs.writeFileSync(filename, JSON.stringify(data, null, 2));
        console.log(`💾 Экспорт JSON: ${filename}`);
    }

    printTable() {
        if (this.headers.length === 0 && this.data.length === 0) {
            console.log('Нет данных для отображения.');
            return;
        }
        console.log('\n📊 Результат:');
        console.log('─'.repeat(60));
        if (this.headers.length > 0) {
            console.log(this.headers.join(' | '));
            console.log('─'.repeat(60));
        }
        for (const row of this.data) {
            console.log(row.join(' | '));
        }
        console.log('─'.repeat(60));
    }
}

async function main() {
    const args = process.argv.slice(2);
    let imagePath = null;
    let lang = 'eng';
    let exportCSV = false;
    let exportJSON = false;
    let noPreprocess = false;

    for (let i = 0; i < args.length; i++) {
        if (args[i] === '--lang') lang = args[++i];
        else if (args[i] === '--export-csv') exportCSV = true;
        else if (args[i] === '--export-json') exportJSON = true;
        else if (args[i] === '--no-preprocess') noPreprocess = true;
        else if (!imagePath) imagePath = args[i];
    }

    if (!imagePath) {
        console.log('Usage: node table_ocr.js <image> [--lang eng] [--export-csv] [--export-json]');
        process.exit(1);
    }

    console.log('\x1b[36m📊 OCR Table Reader (JavaScript)\x1b[0m');
    console.log(`📂 Обработка: ${imagePath}`);

    const reader = new TableOCR(imagePath, lang, !noPreprocess);
    const cells = await reader.process();

    if (cells.length === 0) {
        console.log('❌ Не удалось распознать таблицу.');
        process.exit(1);
    }

    reader.printTable();

    if (exportCSV) reader.exportCSV();
    if (exportJSON) reader.exportJSON();
}

main().catch(console.error);
