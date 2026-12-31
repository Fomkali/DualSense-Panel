#version 330
in vec3 sphere, center;
in vec2 charge;
uniform mat3 rotation;
uniform vec3 camera;
out vec3 N, eye, face;
flat out int kind;
flat out float power;
void main(){
    N=rotation*sphere;
    face=sphere;
    power=charge.x;
    kind=gl_InstanceID%5;
    vec3 p=rotation*(center+sphere*.059);
    eye=vec3(0,0,14)-p;
    float w=1.-p.z/14.;
    gl_Position=vec4((p.xy*camera.z+camera.xy*w)/vec2(640.,360.),-p.z*.175,w);
}
