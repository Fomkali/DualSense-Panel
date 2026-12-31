#version 330
uniform mat3 rotation;
uniform vec3 camera;
uniform vec2 thrust, ignition;
out vec2 uv;
flat out float power, seed, flash;
vec2 project(vec3 p){
    vec3 v=rotation*p;
    return v.xy*camera.z/(1.-v.z/14.)+camera.xy;
}
void main(){
    int n=gl_InstanceID;
    float side=float(2*n-1);
    power=thrust[n];
    flash=ignition[n];
    seed=float(n)*29.;
    vec3 attach=vec3(2.115*side,-1.395,-.29);
    vec2 origin=project(attach);
    vec2 dir=normalize(project(attach+vec3(.11*side,-1.,-.12))-origin+vec2(0.,-27.));
    vec2 axis=vec2(-dir.y,dir.x);
    uv=vec2((gl_VertexID&1)*2-1,float(gl_VertexID>>1)*1.13-.13);
    vec2 offset=axis*uv.x*(.61+.47*power+.1*flash)+dir*uv.y*(.67+1.66*power+.4*flash);
    gl_Position=vec4((origin+offset*camera.z)/vec2(640.,360.),.92,1.);
}
