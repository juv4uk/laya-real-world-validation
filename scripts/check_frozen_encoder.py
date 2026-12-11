"""Prove --freeze-encoder held: encoder tensors are byte-identical to the base checkpoint,
while at least some decision-head tensors changed. Reads only the safetensors data
sections, so no model is built and no GPU memory is used.
"""
import json
import os
import struct

FT = os.path.abspath("artifacts/laya-multilingual-uk-tech-v1/model.safetensors")
BASE = (r"C:\Users\juv4u\.cache\huggingface\hub\models--convaiinnovations--laya"
        r"\snapshots\ed6524f5ce8961e6b8dbd25004fa9b8ac8e80ec5\multilingual\model.safetensors")


def read_header(path):
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        header = json.loads(f.read(n))
        return 8 + n, header


def slice_bytes(path, data_start, entry):
    a, b = entry["data_offsets"]
    with open(path, "rb") as f:
        f.seek(data_start + a)
        return f.read(b - a)


def main():
    fstart, fhead = read_header(FT)
    bstart, bhead = read_header(BASE)
    common = sorted((set(fhead) & set(bhead)) - {"__metadata__"})
    enc = [k for k in common if k.startswith("encoder.")]
    head = [k for k in common if not k.startswith("encoder.")]
    enc_same = enc_diff = 0
    for k in enc:
        if slice_bytes(FT, fstart, fhead[k]) == slice_bytes(BASE, bstart, bhead[k]):
            enc_same += 1
        else:
            enc_diff += 1
    head_same = head_diff = 0
    for k in head:
        if slice_bytes(FT, fstart, fhead[k]) == slice_bytes(BASE, bstart, bhead[k]):
            head_same += 1
        else:
            head_diff += 1
    print("tensors in both: %d (encoder %d, head/other %d)" % (len(common), len(enc), len(head)))
    print("encoder tensors identical: %d, differing: %d" % (enc_same, enc_diff))
    print("head/other tensors identical: %d, differing: %d" % (head_same, head_diff))
    if enc_diff:
        print("WARNING: encoder changed despite --freeze-encoder")
    if head_diff == 0:
        print("WARNING: no decision-head tensor changed")
    print("RESULT:", "OK" if enc_diff == 0 and head_diff > 0 else "FAIL")


if __name__ == "__main__":
    main()
