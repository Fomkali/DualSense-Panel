"""One-off ambient occlusion bake for the controller, sampled from 192 directions."""
import numpy as np
import moderngl as gl
from model import read_mesh, HERE

def bake():
    ctx = gl.create_standalone_context(backend='egl')
    v, indices = read_mesh()
    pos = v[:,:3].copy()
    norm = v[:,3:6].copy()
    program = ctx.program(vertex_shader="""#version 330
        uniform mat3 view;
        in vec3 point;
        void main() { gl_Position=vec4((view*point)/3.35,1.0); }
    """,fragment_shader="""#version 330
        out float z;
        void main() { z=gl_FragCoord.z; }
    """)
    N = 1024
    frame = ctx.framebuffer(ctx.texture((N,N),1,dtype='f4'), ctx.depth_renderbuffer((N,N)))
    frame.use()
    ctx.enable(gl.DEPTH_TEST)
    vao = ctx.simple_vertex_array(program,ctx.buffer(pos),'point',index_buffer=ctx.buffer(indices))
    total = np.zeros(len(pos))
    ao = total.copy()
    for i in range(192):
        z=(i+.5)/96-1
        a=i*2.39996323
        r=(1-z*z)**.5
        d=np.array([r*np.cos(a),r*np.sin(a),z])
        u=np.array([np.sin(a),-np.cos(a),0])
        m=np.array([u,np.cross(d,u),-d],'f4')
        program['view'].write(m.T.tobytes())
        frame.clear(1)
        vao.render()
        depth=np.frombuffer(frame.read(components=1,dtype='f4'),'f4').reshape(N,N)
        x,y,h=(((pos+norm*.009) @ m.T)/6.7+.5).T
        cover=depth[(N*y).astype(int),(N*x).astype(int)]
        k=np.maximum(0,norm@d)
        ao+=k*(h<cover+.001)
        total+=k
    (HERE/'occlusion.bin').write_bytes((255*ao/total.clip(.01)).astype('u1').tobytes())

if __name__=='__main__':
    bake()
