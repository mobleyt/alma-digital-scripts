#!/usr/bin/env python3
"""
Script to convert DSpace export directory structure to CSV format

Usage:
    python generate_csv.py input_dir1 [input_dir2 ...] -o output.csv
    python generate_csv.py /path/to/theses /path/to/proquest -o combined.csv
"""
import os
import csv
import xml.etree.ElementTree as ET
from pathlib import Path
import html
import argparse


def parse_dublin_core(xml_path):
    """Parse dublin_core.xml and extract metadata"""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    metadata = {}

    for dcvalue in root.findall('dcvalue'):
        element = dcvalue.get('element', '')
        qualifier = dcvalue.get('qualifier', '')
        value = dcvalue.text or ''

        # Unescape HTML entities
        value = html.unescape(value)

        # Build key from element and qualifier
        # Treat qualifier="none" the same as no qualifier
        if qualifier and qualifier != 'none':
            key = f"{element}.{qualifier}"
        else:
            key = element

        # Store multiple values for same key as list
        if key in metadata:
            if isinstance(metadata[key], list):
                metadata[key].append(value)
            else:
                metadata[key] = [metadata[key], value]
        else:
            metadata[key] = value

    return metadata


def find_pdf_file(folder_path):
    """Find the PDF file in the folder (excluding .jpg files)"""
    for filename in os.listdir(folder_path):
        if filename.endswith('.pdf') and not filename.endswith('.pdf.jpg'):
            return filename
    return ''


def process_folders(base_dirs, output_csv):
    """Process all folders in the base directories and generate CSV"""

    # CSV columns matching values.csv format
    columns = [
        'group_id', 'mms_id', 'collection_name', 'collection_id',
        'collection_external', 'originating_system_id', 'contributor',
        'coverage', 'creator', 'date', 'description', 'format', 'identifier',
        'isbn', 'issn', 'Language', 'publisher', 'relation', 'rights',
        'source', 'subject', 'title', 'type', 'bib custom field',
        'rep_label', 'rep_public_note', 'rep_access_rights', 'rep_usage_type',
        'rep_library', 'rep_note', 'rep_custom field', 'file_name_1',
        'file_label_1', 'file_name_2', 'file_label_2'
    ]

    rows = []
    seen_essays = set()  # Track seen (title, creator) pairs to detect duplicates
    duplicates_skipped = 0

    for base_dir in base_dirs:
        if not os.path.exists(base_dir):
            print(f"Warning: Directory {base_dir} does not exist, skipping...")
            continue

        print(f"Processing {base_dir}...")

        # Get all subdirectories
        subdirs = [d for d in os.listdir(base_dir)
                   if os.path.isdir(os.path.join(base_dir, d))]

        for subdir in sorted(subdirs, key=lambda x: int(x) if x.isdigit() else float('inf')):
            folder_path = os.path.join(base_dir, subdir)
            xml_path = os.path.join(folder_path, 'dublin_core.xml')

            if not os.path.exists(xml_path):
                print(f"Warning: No dublin_core.xml found in {folder_path}, skipping...")
                continue

            try:
                # Parse metadata
                metadata = parse_dublin_core(xml_path)

                # Find PDF file
                pdf_filename = find_pdf_file(folder_path)

                # Create row with mapped values
                row = {col: '' for col in columns}  # Initialize all columns as empty

                # Map metadata to CSV columns
                # Contributor/Creator
                if 'contributor.author' in metadata:
                    author = metadata['contributor.author']
                    if isinstance(author, list):
                        author = '; '.join(author)
                    row['contributor'] = author
                    row['creator'] = author
                elif 'creator' in metadata:
                    creator = metadata['creator']
                    if isinstance(creator, list):
                        creator = '; '.join(creator)
                    row['creator'] = creator
                    row['contributor'] = creator

                # Date
                if 'date.accessioned' in metadata:
                    row['date'] = metadata['date.accessioned']
                elif 'date.issued' in metadata:
                    row['date'] = metadata['date.issued']

                # Description
                if 'description.abstract' in metadata:
                    row['description'] = metadata['description.abstract']

                # Identifier
                if 'identifier.uri' in metadata:
                    row['identifier'] = metadata['identifier.uri']

                # Language
                if 'language.rfc3066' in metadata:
                    row['Language'] = metadata['language.rfc3066']
                elif 'language' in metadata:
                    row['Language'] = metadata['language']

                # Title
                if 'title.none' in metadata:
                    row['title'] = metadata['title.none']
                elif 'title' in metadata:
                    row['title'] = metadata['title']

                # Subject
                if 'subject' in metadata:
                    subject = metadata['subject']
                    if isinstance(subject, list):
                        subject = '; '.join(subject)
                    row['subject'] = subject

                # Publisher
                if 'publisher' in metadata:
                    row['publisher'] = metadata['publisher']

                # Type
                if 'type' in metadata:
                    row['type'] = metadata['type']

                # Rights
                if 'rights' in metadata:
                    row['rights'] = metadata['rights']

                # File name
                row['file_name_1'] = pdf_filename

                # Check for duplicates based on title + creator
                essay_key = (row['title'], row['creator'])
                if essay_key in seen_essays:
                    duplicates_skipped += 1
                    print(f"  Skipping duplicate: {row['title'][:60]}... by {row['creator']}")
                    continue

                seen_essays.add(essay_key)
                rows.append(row)

            except Exception as e:
                print(f"Error processing {folder_path}: {e}")
                continue

    # Write to CSV
    print(f"\nWriting {len(rows)} rows to {output_csv}...")
    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Done! Created {output_csv} with {len(rows)} unique records.")
    if duplicates_skipped > 0:
        print(f"Skipped {duplicates_skipped} duplicate entries.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Convert DSpace export directories to CSV format',
        epilog='Example: python generate_csv.py /path/to/theses /path/to/proquest -o output.csv'
    )
    parser.add_argument(
        'input_dirs',
        nargs='+',
        help='One or more DSpace export directories to process'
    )
    parser.add_argument(
        '-o', '--output',
        required=True,
        help='Output CSV file path'
    )

    args = parser.parse_args()

    process_folders(args.input_dirs, args.output)
