#!/usr/bin/env python3
"""
PCK Repackaging Tool for Perfect World Client

Usage:
  python3 repkg_pck.py <input.pck> <output.pck> [stream_index] [replacement_file]
  
If no stream_index/replacement_file provided, just verifies the PCK can be parsed.
If provided, replaces the content of that stream with the file's contents.

PCK Format:
  [4-byte magic: 0x4DCA23EF] [4-byte total_size LE] [4-byte zero] [sequential zlib streams...]
  
First stream is a manifest (newline-separated filenames).
Subsequent streams are the file contents in order.
"""
import struct, zlib, sys, os

def parse_pck_streams(data):
    """Parse all sequential zlib streams from PCK data. Returns list of (offset, compressed_bytes, decompressed_bytes)."""
    offset = 12  # Skip header
    streams = []
    
    while offset < len(data):
        if data[offset] != 0x78:
            # Try to skip small gaps (up to 9 bytes)
            found = False
            for skip in range(1, 10):
                if offset + skip < len(data) and data[offset+skip] == 0x78:
                    offset += skip
                    found = True
                    break
            if not found:
                break
        
        d = zlib.decompressobj()
        input_data = data[offset:]
        try:
            content = d.decompress(input_data)
            bytes_consumed = len(input_data) - len(d.unused_data)
            streams.append({
                'offset': offset,
                'compressed': data[offset:offset+bytes_consumed],
                'decompressed': content
            })
            offset += bytes_consumed
        except Exception as e:
            print(f"  Warning: Failed to decompress stream at offset {offset}: {e}")
            break
    
    return streams

def repack_pck(input_path, output_path, replace_stream=None, replacement_content=None):
    """Repack a PCK file, optionally replacing one stream's content."""
    with open(input_path, 'rb') as f:
        data = f.read()
    
    # Verify header
    magic = struct.unpack('<I', data[0:4])[0]
    if magic != 0x4DCA23EF:
        print(f"ERROR: Invalid PCK magic: {magic:#x} (expected 0x4dca23ef)")
        return False
    
    # Parse all streams
    streams = parse_pck_streams(data)
    print(f"Parsed {len(streams)} streams from {input_path}")
    
    if not streams:
        print("ERROR: No streams found!")
        return False
    
    # Build new file
    new_data = bytearray()
    new_data += struct.pack('<I', 0x4DCA23EF)  # Magic
    # Size field will be patched at the end
    new_data += struct.pack('<I', 0)  # Placeholder for size
    new_data += struct.pack('<I', 0)  # Zero field
    
    for i, stream in enumerate(streams):
        if replace_stream is not None and i == replace_stream:
            if replacement_content is not None:
                # Replace with new content
                new_compressed = zlib.compress(replacement_content)
                new_data += new_compressed
                print(f"  Stream {i}: REPLACED ({len(stream['decompressed'])} -> {len(replacement_content)} bytes)")
            else:
                # Just re-compress existing
                new_compressed = zlib.compress(stream['decompressed'])
                new_data += new_compressed
        else:
            # Keep original compressed data
            new_data += stream['compressed']
    
    # Patch the size field
    struct.pack_into('<I', new_data, 4, len(new_data))
    
    with open(output_path, 'wb') as f:
        f.write(new_data)
    
    print(f"Written {output_path} ({len(new_data)} bytes)")
    return True

def verify_pck(path):
    """Verify a PCK file can be fully parsed."""
    with open(path, 'rb') as f:
        data = f.read()
    
    magic = struct.unpack('<I', data[0:4])[0]
    size_field = struct.unpack('<I', data[4:8])[0]
    
    if magic != 0x4DCA23EF:
        print(f"FAIL: Invalid magic {magic:#x}")
        return False
    
    if size_field != len(data):
        print(f"WARNING: Size field ({size_field}) != actual file size ({len(data)})")
    
    streams = parse_pck_streams(data)
    print(f"  {path}: {len(streams)} streams, {len(data)} bytes - OK")
    return True

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    
    input_path = sys.argv[1]
    
    if len(sys.argv) >= 5:
        # Replace mode
        output_path = sys.argv[2]
        stream_idx = int(sys.argv[3])
        replacement_file = sys.argv[4]
        
        with open(replacement_file, 'rb') as f:
            replacement_content = f.read()
        
        repack_pck(input_path, output_path, stream_idx, replacement_content)
    elif len(sys.argv) == 2:
        # Verify mode
        verify_pck(input_path)
    else:
        print("Usage:")
        print(f"  {sys.argv[0]} <input.pck>                    # Verify")
        print(f"  {sys.argv[0]} <in.pck> <out.pck> <idx> <file>  # Replace stream")
