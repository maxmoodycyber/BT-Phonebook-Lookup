#!/usr/bin/env python3
import os
import requests
import time
import random
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

# Create pdfs directory if it doesn't exist
if not os.path.exists('pdfs'):
    os.makedirs('pdfs')

# Browser-like User-Agent to bypass BT's checks
headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Accept': 'application/pdf',
    'Referer': 'https://www.bt.com/help/the-phone-book/a-z-directory-finder',
    'Accept-Language': 'en-US,en;q=0.9',
}

def download_pdfs_from_file(filename='pdfs.txt'):
    """
    Read PDF URLs from pdfs.txt and download them.
    Expected format: one URL per line
    """
    if not os.path.exists(filename):
        print(f"Error: {filename} not found in project root")
        return

    with open(filename, 'r') as f:
        urls = [line.strip() for line in f if line.strip()]

    if not urls:
        print(f"No URLs found in {filename}")
        return

    print(f"Found {len(urls)} URLs to download from {filename}")

    successful = 0
    failed = 0

    for url in urls:
        try:
            delay = random.uniform(1, 3)  # Random 1-3 second delay
            time.sleep(delay)
            # Extract filename from URL
            parsed_url = urlparse(url)
            filename_from_url = parsed_url.path.split('/')[-1]

            # If no filename in path, use the full URL hash as filename
            if not filename_from_url or '.' not in filename_from_url:
                filename_from_url = f"phonebook_{successful + failed + 1}.pdf"

            filepath = os.path.join('pdfs', filename_from_url)

            # Skip if already downloaded
            if os.path.exists(filepath):
                print(f"✓ Already exists: {filename_from_url}")
                successful += 1
                continue

            print(f"⬇ Downloading: {filename_from_url}...", end=' ', flush=True)

            # Download with timeout and stream for large files
            response = requests.get(url, headers=headers, timeout=30, stream=True)
            response.raise_for_status()

            # Write to file in chunks
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

            file_size_mb = os.path.getsize(filepath) / (1024 * 1024)
            print(f"✓ ({file_size_mb:.1f} MB)")
            successful += 1

        except requests.exceptions.RequestException as e:
            print(f"✗ Failed: {str(e)}")
            failed += 1
        except Exception as e:
            print(f"✗ Error: {str(e)}")
            failed += 1

    print(f"\n=== Summary ===")
    print(f"Downloaded: {successful}/{len(urls)}")
    print(f"Failed: {failed}/{len(urls)}")

def download_pdf(pdf_url, folder='pdfs'):
    """
    Download a single PDF file from the given URL (pdf_url) and save it in the specified folder.
    """
    # Ensure the download folder exists; if not, create it.
    if not os.path.exists(folder):
        os.makedirs(folder)
    
    # Extract the filename from the URL (ignoring any URL parameters)
    filename = os.path.basename(pdf_url.split('?')[0])
    # Create the complete file path by joining the folder and filename
    filepath = os.path.join(folder, filename)
    
    print(f"Downloading: {pdf_url}")
    try:
        # Send a GET request to download the PDF with stream=True for efficient chunked download
        response = requests.get(pdf_url, stream=True)
        # Raise an exception if the HTTP request returned an unsuccessful status code
        response.raise_for_status()
        # Open the target file in binary write mode and write the content in chunks
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"Saved to: {filepath}")
    except requests.RequestException as e:
        # Print an error message if the download fails
        print(f"Failed to download {pdf_url}: {e}")

def extract_pdf_links(url):
    """
    Fetch the webpage at the given URL and extract all links that end with '.pdf'.
    Converts relative URLs to absolute URLs.
    Returns a list of PDF links.
    """
    try:
        # Send a GET request to fetch the webpage content.
        response = requests.get(url)
        # Raise an exception if the HTTP request returned an unsuccessful status code
        response.raise_for_status()
    except requests.RequestException as e:
        # Print an error message if fetching the page fails and return an empty list.
        print(f"Error fetching the page {url}: {e}")
        return []
    
    # Parse the page content with BeautifulSoup using the 'html.parser'
    soup = BeautifulSoup(response.content, 'html.parser')
    pdf_links = []
    # Loop through all anchor (<a>) tags that have an href attribute
    for a in soup.find_all('a', href=True):
        href = a['href']
        # Check if the link ends with '.pdf' (case-insensitive)
        if href.lower().endswith('.pdf'):
            # Convert a relative URL to an absolute URL using the base URL
            full_url = urljoin(url, href)
            pdf_links.append(full_url)
    return pdf_links

def main():
    # Define the base URL from which to scrape PDF links (modify if necessary)
    base_url = "https://www.bt.com/help/the-phone-book/a-z-directory-finder"
    
    print(f"Fetching PDF links from {base_url}...")
    # Extract all PDF links from the given base URL
    pdf_links = extract_pdf_links(base_url)
    print(f"Found {len(pdf_links)} PDF files.")

    # Loop through the list of PDF URLs and download each one
    for pdf_url in pdf_links:
        download_pdf(pdf_url)

# If the script is run directly (not imported), execute the main function.
if __name__ == "__main__":
    # main()
    download_pdfs_from_file('pdfs.txt')
