#version 330
in vec3 position, normal;
in float part, ao;
uniform mat3 rotation;
uniform vec3 camera;
uniform vec4 sticks;
uniform vec2 pulls;
uniform int buttons,hat;
out vec3 localPos, world, N;
out float shade, pressed;
flat out int id;
mat3 rx(float a){ float c=cos(a), s=sin(a); return mat3(1,0,0,0,c,s,0,-s,c); }
mat3 ry(float a){ float c=cos(a), s=sin(a); return mat3(c,0,-s,0,1,0,s,0,c); }
bool down(int i){return (buttons & (1<<i))!=0;}
void main(){
    id=int(part);
    shade=ao;
    localPos=position;
    vec3 p=position, origin=vec3(0);
    mat3 m=mat3(1);
    bool activeKey=false;
    if(id==26 || id==27){
        vec2 thumb=id==26 ? sticks.xy : sticks.zw;
        origin=vec3(id==26?-.835:.835,0,.50);
        m=ry(thumb.x*.33)*rx(thumb.y*.33);
        activeKey=down(id==26?14:15);
    }
    if(id==58 || id==59){
        origin=vec3(0,1.45,.02);
        m=rx(-pulls[id-58]*.38);
        p.y-=.034*pulls[id-58];
    }
    if(id>=65 && id<=68){
        int key[4]=int[4](7,4,5,6);
        activeKey=down(key[id-65]);
    }
    if(id>=69 && id<=80){
        int j=(id-69)/3*2;
        activeKey=hat<8 && (abs(hat-j)<=1 || abs(hat-j)==7);
    }
    if(id==60 || id==61){ activeKey=down(id-52); if(activeKey)p.y-=.045; }
    if(id==47 || id==48)activeKey=down(id==47?13:12);
    if(id==9)activeKey=down(17);
    pressed=float(activeKey);
    p.z-=pressed*(id==9?.016:.031);
    world=rotation*(m*(p-origin)+origin);
    N=rotation*m*normal;
    float w=1.-world.z/14.;
    gl_Position=vec4((world.xy*camera.z+camera.xy*w)/vec2(640.,360.),-world.z*.175,w);
}
