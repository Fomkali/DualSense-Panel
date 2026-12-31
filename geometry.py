"""Small 3D meshes used by the instruments. Generated once on the CPU."""
import numpy as np


def surface_particles(vertices, indices, count=13500):
    """Sample by area so tessellated screw heads don't outshine the handles."""
    rng = np.random.default_rng(744)
    triangles = vertices[indices.reshape(-1, 3), :3].astype('f8')
    areas = np.linalg.norm(np.cross(triangles[:, 1]-triangles[:, 0],
                                    triangles[:, 2]-triangles[:, 0]), axis=1)
    a, b, c = np.moveaxis(triangles[rng.choice(len(areas), count, p=areas/areas.sum())], 1, 0)
    s, t = rng.uniform(size=(2, count, 1))
    s = np.sqrt(s)
    xyz = a*(1-s) + s*(b*t+c*(1-t))
    drift = rng.normal(0., .9, (count, 3)) + xyz*.62
    return np.column_stack((xyz, rng.random(count), drift)).astype('f4')


def _grid_indices(rows, cols):
    j = np.arange(rows*cols).reshape(rows, cols)[:-1, :-1].ravel()
    return (j[:, None] + np.array([0, cols, 1, 1, cols, cols+1])).ravel().astype('i4')


def sphere(rows=15, cols=23):
    theta, ph = np.meshgrid(np.linspace(0, 2*np.pi, cols), np.linspace(0, np.pi, rows))
    xyz = np.stack((np.sin(ph)*np.cos(theta), np.sin(ph)*np.sin(theta), np.cos(ph)), axis=2)
    return xyz.astype('f4'), _grid_indices(rows, cols)


def turbine():
    """Lathed outer casing, recessed vanes, nine swept blades and a spindle.

    The third coordinate is normal to the grille. Each surface has an
    independent material and angle, so the casing stays fixed when it spins.
    """
    parts, indices = [], []
    offset = 0

    def append(xyz, normals, slot, u, v):
        nonlocal offset
        h, w = xyz.shape[:2]
        n = normals / np.maximum(1e-10, np.linalg.norm(normals, axis=2, keepdims=True))
        data = np.concatenate((xyz, n, np.stack((np.full_like(u, slot), u, v), axis=2)), axis=2)
        parts.append(data.reshape(-1, 9))
        indices.append(_grid_indices(h, w)+offset)
        offset += h*w

    def lathe(profile, material):
        a, t = np.meshgrid(np.linspace(0, 2*np.pi, 101), np.arange(len(profile)))
        u, v = np.cos(a), np.sin(a)
        r, z = np.asarray(profile).T[:, :, None]
        dr, dz = np.gradient(r, axis=0), np.gradient(z, axis=0)
        append(np.stack((r*u, r*v, z+0*u), axis=2),
               np.stack((-dz*u, -dz*v, dr+0*u), axis=2), material, a, r+0*u)

    lathe([(.002, .008), (.29, .008), (.31, .035), (.31, .068)], 0)
    lathe([(.283, .035), (.283, .069), (.29, .085), (.3, .089),
           (.329, .083), (.347, .064), (.352, .023), (.337, -.07)], 1)
    lathe([(.291, .084), (.295, .092), (.302, .092), (.307, .088)], 2)
    lathe([(.343, .073), (.348, .070), (.351, .064), (.354, .047)], 2)
    for i in range(9):
        r, v = np.meshgrid(np.linspace(.05, .278, 18), np.linspace(-1., 1., 10))
        t = (r-.05)/.228
        a = i*np.pi*2/9 + .66*t**1.5 + v*(.375-.125*t)
        z = .057 - .024*v + .014*(1-v*v) - .009*t
        xyz = np.stack((np.cos(a)*r, np.sin(a)*r, z), axis=2)
        normals = np.cross(np.gradient(xyz, axis=1), np.gradient(xyz, axis=0))
        append(xyz, normals, 3, v, t)
    lathe([(.001, .137), (.034, .131), (.071, .108), (.087, .069), (.087, .04)], 4)
    lathe([(.018, .137), (.027, .137), (.032, .134)], 5)
    lathe([(.062, .117), (.067, .115), (.071, .111)], 5)
    return np.concatenate(parts).astype('f4'), np.concatenate(indices)


def silhouette(v, directions=160):
    """Keep shell extrema in many directions to frame a freely rotating model."""
    i = np.arange(directions, dtype='f4')+.5
    z = 1.-2*i/directions
    r = np.sqrt(1-z*z)
    sample = np.stack((r*np.cos(i*2.399963), r*np.sin(i*2.399963), z), axis=1)
    xyz = v[:, :3].copy(order='C')
    idx = np.concatenate([np.argmax(np.einsum('ij,kj->ik', a, xyz), axis=1)
                          for a in np.array_split(sample, 10)])
    return xyz[np.unique(idx)]


def frame_motion(shell, matrix, camera, mix):
    """Fit the controller below the title, even when the grips point upwards."""
    x, y, k = camera
    projected = shell @ matrix.T
    yp = projected[:, 1]/(1.-projected[:, 2]/14.)
    lo, hi = yp.min(), yp.max()
    size = min(k, 504./(hi-lo))
    center = max(-321.-size*lo, min(y, 183.-size*hi))
    return x, float(y+mix*(center-y)), float(k+mix*(size-k))
