# table_ocr.rb — Ruby версия

require 'rtesseract'
require 'rmagick'
require 'json'
require 'csv'
require 'optparse'
require 'time'

class TableOCR
  attr_reader :headers, :data

  def initialize(image_path, lang = 'eng', preprocess = true)
    @image_path = image_path
    @lang = lang
    @preprocess = preprocess
    @headers = []
    @data = []
  end

  def load_image
    Magick::Image.read(@image_path).first
  end

  def detect_lines(img)
    # Упрощённая версия: используем размеры изображения
    h_lines = [0, img.rows]
    v_lines = [0, img.columns]
    [h_lines, v_lines]
  end

  def ocr_cell(img, x1, y1, x2, y2)
    return "" if x2 <= x1 || y2 <= y1
    roi = img.crop(x1, y1, x2 - x1, y2 - y1)
    tmp_file = "temp_roi.png"
    roi.write(tmp_file)
    text = RTesseract.new(tmp_file, lang: @lang).to_s.strip
    File.delete(tmp_file)
    text
  end

  def process
    puts "🔍 Обнаружение таблицы..."
    img = load_image
    h_lines, v_lines = detect_lines(img)

    if h_lines.size < 2 || v_lines.size < 2
      puts "⚠️ Не удалось обнаружить линии таблицы. Используем весь кадр."
    end

    puts "📋 Обнаружено #{h_lines.size-1} строк и #{v_lines.size-1} столбцов"
    puts "📖 Распознавание текста в ячейках..."

    cells = []
    (0...h_lines.size-1).each do |i|
      row = []
      (0...v_lines.size-1).each do |j|
        text = ocr_cell(img, v_lines[j], h_lines[i], v_lines[j+1], h_lines[i+1])
        row << text
      end
      cells << row
    end

    if cells.any?
      @headers = cells.first
      @data = cells[1..-1] || []
    end
    cells
  end

  def print_table
    puts "\n📊 Результат:"
    puts "─" * 60
    if @headers.any?
      puts @headers.join(" | ")
      puts "─" * 60
    end
    @data.each { |row| puts row.join(" | ") }
    puts "─" * 60
  end

  def export_csv(filename = nil)
    if filename.nil?
      base = File.basename(@image_path, '.*')
      filename = "#{base}.csv"
    end
    CSV.open(filename, 'w') do |csv|
      csv << @headers if @headers.any?
      @data.each { |row| csv << row }
    end
    puts "💾 Экспорт CSV: #{filename}"
  end

  def export_json(filename = nil)
    if filename.nil?
      base = File.basename(@image_path, '.*')
      filename = "#{base}.json"
    end
    data = {
      source: @image_path,
      timestamp: Time.now.iso8601,
      headers: @headers,
      data: @data
    }
    File.write(filename, JSON.pretty_generate(data))
    puts "💾 Экспорт JSON: #{filename}"
  end
end

def main
  options = { lang: 'eng', export_csv: false, export_json: false }
  image_path = nil

  OptionParser.new do |opts|
    opts.banner = "Usage: ruby table_ocr.rb <image> [--lang eng] [--export-csv] [--export-json]"
    opts.on("--lang LANG", "Язык OCR") { |v| options[:lang] = v }
    opts.on("--export-csv", "Экспорт в CSV") { options[:export_csv] = true }
    opts.on("--export-json", "Экспорт в JSON") { options[:export_json] = true }
  end.parse!

  image_path = ARGV[0]
  unless image_path
    puts "Usage: ruby table_ocr.rb <image> [--lang eng] [--export-csv] [--export-json]"
    exit 1
  end

  puts "\e[36m📊 OCR Table Reader (Ruby)\e[0m"
  puts "📂 Обработка: #{image_path}"

  reader = TableOCR.new(image_path, options[:lang], true)
  reader.process
  reader.print_table

  reader.export_csv if options[:export_csv]
  reader.export_json if options[:export_json]
end

main if __FILE__ == $0
