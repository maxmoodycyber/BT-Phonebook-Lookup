#!/usr/bin/env python3

from flask import Flask, request, jsonify
import os
from parser import parse_search_query, search_index

app = Flask(__name__)

PDF_DIR = "pdfs"
INDEX_FILE = "records_index.txt"


def ensure_index():
    """Check if index exists."""
    if not os.path.exists(INDEX_FILE):
        return False, "Index not found. Run parser.py first."
    return True, "Index ready"


@app.route('/health', methods=['GET'])
def health():
    """Health check."""
    ok, msg = ensure_index()
    return jsonify({'status': 'ok' if ok else 'error', 'message': msg}), 200 if ok else 503


@app.route('/search', methods=['GET', 'POST'])
def search():
    """
    Search the phonebook.

    Query parameters:
    - q: search query (e.g., "brown", "avenue lawns", or "brown", "avenue lawns" for both)
    - surname: search by surname
    - address: search by address
    - phone: search by phone
    """

    ok, msg = ensure_index()
    if not ok:
        return jsonify({'error': msg}), 503

    # Get query parameter
    if request.method == 'POST':
        data = request.get_json() or {}
        query = data.get('q') or data.get('query', '')
    else:
        query = request.args.get('q', '')

    if not query:
        return jsonify({'error': 'No search query provided. Use ?q=value'}), 400

    # Parse the query using existing parser
    search_type, criteria = parse_search_query(query)

    # Perform the search using existing search function
    search_index(search_type, criteria)

    # Read the last search results from index
    try:
        with open(INDEX_FILE, 'r') as f:
            results = f.readlines()

        return jsonify({
            'search_type': search_type,
            'criteria': criteria,
            'count': len(results),
            'results': [line.strip() for line in results]
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/status', methods=['GET'])
def status():
    """Get status."""
    index_exists = os.path.exists(INDEX_FILE)
    pdf_count = len([f for f in os.listdir(PDF_DIR) if f.endswith('.pdf')]) if os.path.exists(PDF_DIR) else 0

    return jsonify({
        'index_exists': index_exists,
        'pdf_count': pdf_count
    }), 200


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)
