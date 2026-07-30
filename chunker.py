import json
import math
import os

def chunk_dictionary(input_file, prefix, chunk_size=60000):
    print(f"Loading {input_file}...")
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: Could not find {input_file}")
        return

    # Extract words and text, handling both nested and flat structures
    words_data = data.get("data", {}).get("words", data.get("words", {}))
    text_data = data.get("data", {}).get("text", data.get("text", {}))
    
    output_dir = 'dictionaries'
    os.makedirs(output_dir, exist_ok=True)

    # 1. Create the router file (prefix-0.json) containing ONLY the words mapping
    router_filename = os.path.join(output_dir, f"{prefix}-0.json")
    router_data = {
        "data": {
            "words": words_data
        }
    }
    with open(router_filename, 'w', encoding='utf-8') as f:
        json.dump(router_data, f, ensure_ascii=False)
    print(f"Created {router_filename} with {len(words_data)} headwords.")

    # 2. Chunk the text definitions
    chunks = {}
    print(f"Chunking text definitions for {prefix}...")
    
    for key, value in text_data.items():
        try:
            numeric_id = int(key)
            chunk_index = math.ceil(numeric_id / chunk_size)
            
            if chunk_index not in chunks:
                chunks[chunk_index] = {}
                
            chunks[chunk_index][key] = value
        except ValueError:
            continue 
            
    # 3. Write text chunks to disk (prefix-1.json, prefix-2.json, etc.)
    for chunk_index, chunk_content in chunks.items():
        output_filename = os.path.join(output_dir, f"{prefix}-{chunk_index}.json")
        
        output_data = {
            "data": {
                "text": chunk_content
            }
        }
        
        with open(output_filename, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, ensure_ascii=False)
            
        print(f"Created {output_filename} with {len(chunk_content)} entries.")

if __name__ == "__main__":
    chunk_dictionary('dictionaries/mw72.json', 'mw72', chunk_size=30000)
    chunk_dictionary('dictionaries/pw.json', 'pw', chunk_size=30000)
    chunk_dictionary('dictionaries/pwg.json', 'pwg', chunk_size=30000)