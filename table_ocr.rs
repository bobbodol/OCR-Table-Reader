// table_ocr.rs — Rust версия

use std::env;
use std::fs;
use std::path::Path;
use std::time::Instant;
use image::{GenericImageView, ImageFormat};
use rusty_tesseract::{Image, Args};
use std::collections::HashMap;

struct TableOCR {
    image_path: String,
    lang: String,
    preprocess: bool,
    headers: Vec<String>,
    data: Vec<Vec<String>>,
}

impl TableOCR {
    fn new(image_path: &str, lang: &str, preprocess: bool) -> Self {
        TableOCR {
            image_path: image_path.to_string(),
            lang: lang.to_string(),
            preprocess,
            headers: Vec::new(),
            data: Vec::new(),
        }
    }

    fn detect_lines(&self, img: &image::DynamicImage) -> (Vec<i32>, Vec<i32>) {
        // Упрощённая версия: используем размеры изображения
        let (w, h) = img.dimensions();
        let h_lines = vec![0, h as i32];
        let v_lines = vec![0, w as i32];
        (h_lines, v_lines)
    }

    fn ocr_cell(&self, img: &image::DynamicImage, x1: i32, y1: i32, x2: i32, y2: i32) -> String {
        if x2 <= x1 || y2 <= y1 {
            return String::new();
        }
        // Обрезаем ячейку
        let cell_img = img.crop(x1 as u32, y1 as u32, (x2 - x1) as u32, (y2 - y1) as u32);
        let tmp_file = "temp_roi.png";
        cell_img.save(tmp_file).unwrap();
        let img = Image::from_path(tmp_file).unwrap();
        let args = Args::default().lang(&self.lang);
        let text = rusty_tesseract::image_to_string(&img, &args).unwrap();
        fs::remove_file(tmp_file).unwrap();
        text.trim().to_string()
    }

    fn process(&mut self) -> Result<(), Box<dyn std::error::Error>> {
        println!("🔍 Обнаружение таблицы...");
        let img = image::open(&self.image_path)?;
        let (h_lines, v_lines) = self.detect_lines(&img);

        if h_lines.len() < 2 || v_lines.len() < 2 {
            println!("⚠️ Не удалось обнаружить линии таблицы. Используем весь кадр.");
        }

        println!("📋 Обнаружено {} строк и {} столбцов", h_lines.len()-1, v_lines.len()-1);
        println!("📖 Распознавание текста в ячейках...");

        let mut cells = Vec::new();
        for i in 0..h_lines.len()-1 {
            let mut row = Vec::new();
            for j in 0..v_lines.len()-1 {
                let text = self.ocr_cell(&img, v_lines[j], h_lines[i], v_lines[j+1], h_lines[i+1]);
                row.push(text);
            }
            cells.push(row);
        }

        if !cells.is_empty() {
            self.headers = cells[0].clone();
            self.data = cells[1..].to_vec();
        }

        Ok(())
    }

    fn print_table(&self) {
        println!("\n📊 Результат:");
        println!("{}", "─".repeat(60));
        if !self.headers.is_empty() {
            println!("{}", self.headers.join(" | "));
            println!("{}", "─".repeat(60));
        }
        for row in &self.data {
            println!("{}", row.join(" | "));
        }
        println!("{}", "─".repeat(60));
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();
    let mut image_path = None;
    let mut lang = "eng".to_string();
    let mut export_csv = false;
    let mut export_json = false;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--lang" => { lang = args[i+1].clone(); i += 2; }
            "--export-csv" => { export_csv = true; i += 1; }
            "--export-json" => { export_json = true; i += 1; }
            _ => { if image_path.is_none() { image_path = Some(args[i].clone()); } i += 1; }
        }
    }

    if image_path.is_none() {
        println!("Usage: cargo run -- <image> [--lang eng] [--export-csv] [--export-json]");
        return Ok(());
    }

    println!("\x1b[36m📊 OCR Table Reader (Rust)\x1b[0m");
    println!("📂 Обработка: {}", image_path.as_ref().unwrap());

    let mut reader = TableOCR::new(&image_path.unwrap(), &lang, true);
    reader.process()?;
    reader.print_table();

    Ok(())
}
