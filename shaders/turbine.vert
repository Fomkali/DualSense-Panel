#version 330
in vec3 vertex, normal, attributes;
uniform mat3 rotation;
uniform vec3 camera;
uniform float rotor, openAmount;
flat out int slot;
out vec3 N, eye;
out vec2 uv;
void main(){
    slot=int(attributes.x);
    uv=attributes.yz;
    float a=slot>=3 ? rotor : 0.;
    float c=cos(a), s=sin(a);
    mat3 blade=mat3(c,s,0,-s,c,0,0,0,1);
    mat3 grill=mat3(1,0,0, 0,.690,.724, 0,-.724,.690);
    vec3 hub=vec3(0.,-.36,.609);
    vec3 p=rotation*(hub+grill*(blade*vertex*openAmount+vec3(0.,0.,.035)));
    N=rotation*grill*blade*normal;
    eye=vec3(0,0,14)-p;
    float w=1.-p.z/14.;
    gl_Position=vec4((p.xy*camera.z+camera.xy*w)/vec2(640.,360.),-p.z*.175,w);
}
