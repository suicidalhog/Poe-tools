"""Bounded JSON encoding for large catalog mappings; retain the exact compact format.

Each record is encoded by the stdlib encoder (including escaping and float rules).
Large individual records may still allocate memory proportional to that record.
"""
import json, hashlib


def chunks(obj, *, sort_keys=False, allow_nan=False, depth=2):
    encoder=json.JSONEncoder(ensure_ascii=False,sort_keys=sort_keys,separators=(',',':'),allow_nan=allow_nan)
    def walk(value, remaining):
        if remaining and isinstance(value,dict) and all(isinstance(k,str) for k in value):
            yield '{'
            for i,k in enumerate(sorted(value) if sort_keys else value):
                if i:yield ','
                yield encoder.encode(k);yield ':'
                yield from walk(value[k],remaining-1)
            yield '}'
        elif remaining and isinstance(value,list):
            yield '['
            for i,item in enumerate(value):
                if i:yield ','
                yield from walk(item,remaining-1)
            yield ']'
        else:yield encoder.encode(value)
    buf=bytearray()
    for part in walk(obj,depth):
        b=part.encode('utf-8')
        if len(buf)+len(b)>65536:
            if buf:yield bytes(buf);buf.clear()
            if len(b)>65536:yield b;continue
        buf.extend(b)
    if buf:yield bytes(buf)


def digest(obj, *, limit=None, allow_nan=False):
    h=hashlib.sha256();size=0
    for b in chunks(obj,sort_keys=True,allow_nan=allow_nan,depth=1):
        size+=len(b)
        if limit is not None and size>limit:raise ValueError('Exportação excessiva')
        h.update(b)
    return h.hexdigest(),size
