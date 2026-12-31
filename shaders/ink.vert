#version 330
// All segments share an intensity field. MAX blending avoids seams at crossings.
in vec4 ends;
in float age;
uniform float cinema;
out vec2 pos;
flat out vec2 A, B;
flat out vec3 decay;
void main(){
    float t = max(0.,age);
    A=ends.xy; B=ends.zw;
    float hot=exp(-5.3*t);
    float radius=5.+12.*hot+4.0*(1.-smoothstep(.2,1.15,t));
    radius+=cinema*(1.3+6.*hot+1.25*(1.-smoothstep(.22,.96,t)));
    float glow=radius*3.5;
    decay=vec3(radius,(1.-smoothstep(.58,1.29,t))*(.77+.23*hot),hot);
    vec2 k=vec2(gl_VertexID&1,gl_VertexID>>1);
    pos=mix(min(A,B)-glow,max(A,B)+glow,k);
    gl_Position=vec4(pos/vec2(384.,192.)-1.,0.,1.);
}
