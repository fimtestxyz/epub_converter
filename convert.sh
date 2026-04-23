#!/bin/bash

# Simple wrapper for the EPUB to Markdown converter

if [ -z "$1" ]; then
    echo "Usage: ./convert.sh <input_file_or_directory> [output_directory]"
    exit 1
fi

INPUT=$1
OUTPUT=${2:-"output"}

echo "--- EPUB to Markdown Converter ---"
uv run python cli_converter.py "$INPUT" -o "$OUTPUT"
