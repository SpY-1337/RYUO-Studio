"""Reversible exact-image delta. It contains changed bytes, never a vendor image."""
import hashlib
import struct

MAGIC=b'RYUOP01\0'
HEADER=struct.Struct('<8sQ32s32sI')
RANGE=struct.Struct('<QI')
MAX_IMAGE=32*1024*1024
MAX_PATCH=2*1024*1024

def digest(data):return hashlib.sha256(data).digest()

def make_patch(stock,custom):
    if not 0<len(stock)==len(custom)<=MAX_IMAGE:raise ValueError('Images must have the same reviewed size')
    changes=[];offset=0
    while offset<len(stock):
        if stock[offset]==custom[offset]:offset+=1;continue
        start=offset
        while offset<len(stock) and stock[offset]!=custom[offset]:offset+=1
        changes.append(RANGE.pack(start,offset-start)+stock[start:offset]+custom[start:offset])
    result=HEADER.pack(MAGIC,len(stock),digest(stock),digest(custom),len(changes))+b''.join(changes)
    if len(result)>MAX_PATCH:raise ValueError('Changed data exceeds the patch limit')
    return result

def apply_patch(image,patch):
    if not HEADER.size<=len(patch)<=MAX_PATCH:raise ValueError('Invalid patch size')
    magic,size,stock_hash,custom_hash,count=HEADER.unpack_from(patch)
    if magic!=MAGIC or not 0<size<=MAX_IMAGE or len(image)!=size or count>MAX_PATCH//14:raise ValueError('Invalid patch image or header')
    actual=digest(image)
    if actual not in (stock_hash,custom_hash):raise ValueError('Unknown base image hash; the exact reviewed product is required')
    forward=actual==stock_hash;result=bytearray(image);cursor=HEADER.size;end=0
    for _ in range(count):
        if cursor+RANGE.size>len(patch):raise ValueError('Truncated patch range')
        offset,length=RANGE.unpack_from(patch,cursor);cursor+=RANGE.size
        if not 0<length<=size or offset<end or offset+length>size:raise ValueError('Overlapping or out-of-order patch range')
        if cursor+2*length>len(patch):raise ValueError('Truncated patch data')
        before=patch[cursor:cursor+length];after=patch[cursor+length:cursor+2*length];cursor+=2*length
        if image[offset:offset+length]!=(before if forward else after):raise ValueError('Base image range differs')
        result[offset:offset+length]=after if forward else before;end=offset+length
    if cursor!=len(patch):raise ValueError('Trailing patch data')
    if digest(result)!=(custom_hash if forward else stock_hash):raise ValueError('Patched image hash differs')
    return bytes(result)
