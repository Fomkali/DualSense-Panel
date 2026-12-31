"""Geometry loader for the locally bundled, pre-split Taohid Animation GLB."""
from pathlib import Path
import json
import struct
import numpy as np

HERE = Path(__file__).resolve().parent


def read_mesh():
    raw = (HERE / 'dualsense.glb').read_bytes()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size])
    def data(i):
        a = doc['accessors'][i]
        buf = doc['bufferViews'][a['bufferView']]
        addr = 28+size+buf['byteOffset']
        if a['type']=='SCALAR':
            return np.frombuffer(raw,'<u2',a['count'],addr).astype('i4')
        return np.frombuffer(raw,'<f4',a['count']*3,addr).reshape(-1,3)
    vertex, index, base = [], [], 0
    for part, mesh in enumerate(doc['meshes'], 1):
        if part in {49,50,51,52,53,54,55,56,57,63,64,81}:
            continue  # Replace alpha decals with procedural markings in the shader.
        p = mesh['primitives'][0]
        x = data(p['attributes']['POSITION'])
        n = data(p['attributes']['NORMAL'])
        index.append(base+data(p['indices']))
        vertex.append(np.column_stack((x, n, np.full(len(x), part, 'f4'))))
        base += len(x)
    return np.concatenate(vertex), np.concatenate(index)
