import sys
import argparse
from pathlib import Path
from backend.converter.epub_converter import EpubConverter

def main():
    parser = argparse.ArgumentParser(description="Convert EPUB to Markdown")
    parser.add_argument("input", help="Input EPUB file or directory of EPUB files")
    parser.add_argument("-o", "--output", help="Output directory (default: same as input or 'output')")
    args = parser.parse_args()

    input_path = Path(args.input)
    
    if input_path.is_file():
        files = [input_path]
    elif input_path.is_dir():
        files = list(input_path.glob("*.epub"))
    else:
        print(f"Error: {args.input} is not a valid file or directory")
        sys.exit(1)

    if not files:
        print(f"No EPUB files found in {args.input}")
        return

    output_base = Path(args.output) if args.output else Path("output")
    output_base.mkdir(parents=True, exist_ok=True)

    for epub_file in files:
        print(f"Converting: {epub_file.name}...")
        try:
            converter = EpubConverter(epub_file)
            result = converter.convert()
            
            # Use original filename for output
            out_filename = epub_file.stem + ".md"
            out_path = output_base / out_filename
            
            out_path.write_text(result.markdown, encoding="utf-8")
            print(f"Success! Saved to: {out_path}")
        except Exception as e:
            print(f"Failed to convert {epub_file.name}: {e}")

if __name__ == "__main__":
    main()
