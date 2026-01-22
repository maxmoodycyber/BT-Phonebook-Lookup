#!/usr/bin/env python3
import re
import subprocess
import os
import sys
from PyPDF2 import PdfReader

# Configuration: Define the directory containing PDFs and the name of the index file.
PDF_DIR = "pdfs"
INDEX_FILE = "records_index.txt"

def extract_text_using_pdftotext(pdf_path):
    """
    Attempt to extract text from a PDF using the external 'pdftotext' command.
    This method is generally faster than a Python-only approach.
    Returns the extracted text if successful; otherwise, returns None.
    """
    try:
        # Execute pdftotext with '-' to output text to stdout.
        result = subprocess.run(
            ["pdftotext", pdf_path, "-"],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout
    except Exception as e:
        # Print an error message if pdftotext fails.
        print(f"pdftotext failed for {pdf_path}: {e}")
        return None

def extract_text_from_pdfs(pdf_directory):
    """Extract text from PDFs using pdftotext."""
    extracted_text = ""

    if not os.path.exists(pdf_directory):
        print(f"PDF directory not found: {pdf_directory}")
        return extracted_text

    pdf_files = sorted([f for f in os.listdir(pdf_directory) if f.endswith('.pdf')])

    if not pdf_files:
        print("No PDFs found. Running scraper...")
        subprocess.run([sys.executable, 'scraper.py'])
        pdf_files = sorted([f for f in os.listdir(pdf_directory) if f.endswith('.pdf')])

    for pdf_file in pdf_files:
        pdf_path = os.path.join(pdf_directory, pdf_file)
        try:
            print(f"Extracting text from {pdf_file}...")
            result = subprocess.run(['pdftotext', pdf_path, '-'],
                                    capture_output=True, text=True, check=True)
            extracted_text += result.stdout
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"Error extracting {pdf_file}: {e}")

    return extracted_text

def extract_text(pdf_path):
    """
    Extract text from a PDF file.
    First, try using the external pdftotext command for speed.
    If that fails, fall back to using PyPDF2 to extract text from each page.
    """
    text = extract_text_using_pdftotext(pdf_path)
    if text is None:
        # Fallback: Use PyPDF2 to extract text if pdftotext is unavailable.
        text = ""
        try:
            reader = PdfReader(pdf_path)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        except Exception as e:
            print(f"Error reading {pdf_path} with PyPDF2: {e}")
    return text

def parse_records(text):
    """
    Parse residential listings with surname tracking.

    Handles the BT phonebook abbreviation pattern where:
    - Full surname appears once: SURNAME, initials, address ... phone
    - Subsequent entries with the same surname: S, initials, address ... phone
    - Where 'S' is just the first letter of the tracked surname
    """
    records = []
    current_record = ""
    current_surname = None
    # Define a regex pattern to identify a phone number: (digits) optional-space digits.
    phone_pattern = re.compile(r'\(\d+\)\s*\d+')
    
    # Process the text line by line.
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.find(",") > -1:
            elements = line.split(",", 1) # we're only interested in surname
            surname = elements[0].strip()
            rest_of_record = elements[1].strip()
            if len(surname) == 1 and current_surname:
                surname = current_surname
            else:
                current_surname = surname
            line = surname + ", " + rest_of_record
        # Append the current line to the accumulating record.
        if current_record:
            current_record += " " + line
        else:
            current_record = line
        
        # If the line contains a phone number, assume the record is complete.
        if phone_pattern.search(line):
            records.append(current_record)
            current_record = ""
    
    # If there is any leftover text that didn't end with a phone number, add it as a record.
    if current_record:
        records.append(current_record)
    return records

def index_pdfs():
    """
    Traverse all PDF files in the PDF_DIR directory.
    For each PDF, extract its text, parse it into records, and write each record
    to the INDEX_FILE with the source PDF filename prefixed.
    """
    with open(INDEX_FILE, "w", encoding="utf-8") as index_file:
        for filename in os.listdir(PDF_DIR):
            if filename.lower().endswith(".pdf"):
                pdf_path = os.path.join(PDF_DIR, filename)
                print(f"Indexing {pdf_path}...")
                text = extract_text(pdf_path)
                if not text:
                    continue
                records = parse_records(text)
                for record in records:
                    # Write the record to the index file, prefixed by the PDF filename.
                    index_file.write(f"{filename}: {record}\n")
    print(f"\nIndexing complete. {INDEX_FILE} has been created.")

def parse_search_query(query_string):
    """
    Parse the user's search query.
    Supports formats:
    - "surname", "address"  (both surname and address)
    - "surname"             (surname only)
    - "address"             (address only)
    - phone                 (phone number)

    Returns a tuple: (search_type, criteria_list)
    search_type: 'both', 'surname', 'address', 'phone'
    criteria_list: list of search terms
    """
    query_string = query_string.strip()

    # Check if query contains comma-separated quoted values
    # e.g., "brown", "avenue lawns"
    if query_string.startswith('"') and query_string.count('"') >= 4:
        # Extract quoted strings
        parts = re.findall(r'"([^"]+)"', query_string)
        if len(parts) >= 2:
            return ('both', [parts[0].strip(), parts[1].strip()])
        elif len(parts) == 1:
            return ('surname', [parts[0].strip()])

    # Single query (no quotes)
    # Check if it's a phone number (contains parentheses or multiple digits)
    if re.search(r'\(\d+\)|\d{3,}', query_string):
        return ('phone', [query_string])

    # Default: treat as surname
    return ('surname', [query_string])


def search_index(search_type, criteria_list):
    """
    Search the INDEX_FILE using ripgrep with multiple criteria.
    search_type: 'both', 'surname', 'address', 'phone'
    criteria_list: list of search terms
    """
    try:
        if search_type == 'both':
            # Both surname and address: search for surname first, then filter by address
            surname, address = criteria_list[0], criteria_list[1]

            # Search for surname (case-insensitive)
            result = subprocess.run(
                ["rg", "-i", f"^[^:]*: *{re.escape(surname)},", INDEX_FILE],
                capture_output=True,
                text=True,
                check=False
            )

            if result.returncode == 0 and result.stdout:
                # Filter results by address
                lines = result.stdout.strip().split('\n')
                filtered_lines = [line for line in lines if address.lower() in line.lower()]

                if filtered_lines:
                    print(f"\nSearch results for '{surname}' on '{address}':\n")
                    for line in filtered_lines:
                        print(line)
                else:
                    print(f"No records found for '{surname}' on '{address}'")
            else:
                print(f"No records found for surname '{surname}'")

        else:
            # Single criterion search (surname, address, or phone)
            query = criteria_list[0]
            result = subprocess.run(
                ["rg", "-iF", query, INDEX_FILE],
                capture_output=True,
                text=True,
                check=False
            )

            if result.returncode == 0 and result.stdout:
                print(f"\nSearch results for '{query}':\n")
                print(result.stdout)
            else:
                print(f"No matching records found for '{query}'.")

    except Exception as e:
        print(f"Error during search: {e}")


def main():
    """
    Main workflow:
    - Checks if the PDF_DIR exists and contains PDF files. If not, runs scraper.py to download them.
    - Ensures that the INDEX_FILE exists by indexing the PDFs if necessary.
    - Prompts the user for a search query and uses ripgrep to search through the index.
    """

    # Check if the PDFs directory exists and is not empty; if empty, run scraper.py to download PDFs.
    if (not os.path.exists(PDF_DIR) or
            not any(filename.lower().endswith(".pdf") for filename in os.listdir(PDF_DIR))):
        print("No PDF files found in the 'pdfs' directory. Running scraper.py to download PDFs...")
        subprocess.run([sys.executable, "scraper.py"])

    # Verify again that the PDF directory now contains PDF files.
    if not os.path.exists(PDF_DIR) or not any(filename.lower().endswith(".pdf") for filename in os.listdir(PDF_DIR)):
        print("No PDF files were downloaded. Exiting.")
        sys.exit(1)

    # If the index file does not exist, create it by indexing the PDFs.
    if not os.path.exists(INDEX_FILE):
        print("Index file not found. Indexing PDFs...")
        index_pdfs()
    else:
        print(f"Using existing index file: {INDEX_FILE}")

    # Interactive search loop
    print("\n" + "=" * 80)
    print("BT Phonebook Search")
    print("=" * 80)
    print("Search options:")
    print('  Surname only:        brown')
    print('  Address only:        avenue lawns')
    print('  Both:                "brown", "avenue lawns"')
    print('  Phone:               01224 123456')
    print('  (Type "quit" to exit)\n')

    while True:
        try:
            query_input = input("Enter search query: ").strip()

            if query_input.lower() == 'quit':
                print("Exiting...")
                break

            if not query_input:
                continue

            # Parse the query
            search_type, criteria = parse_search_query(query_input)

            # Perform the search
            search_index(search_type, criteria)

        except KeyboardInterrupt:
            print("\n\nExiting...")
            break
        except Exception as e:
            print(f"Error: {e}")


# Run the main function if this script is executed directly.
if __name__ == "__main__":
    main()