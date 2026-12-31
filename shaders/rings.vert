#version 330
// World-space ribbons. The near and far halves share the controller's depth buffer.
uniform mat3 rotation;
uniform vec3 camera, velocity;
uniform vec2 pulse;
uniform float time, spin, intro, rotor, airflow;
uniform int kind;
out float across, fade;
out vec3 dye;
const float TAU=6.28318530718;
vec3 project(vec3 p){
    vec3 v=rotation*p;
    return vec3(v.xy*camera.z,-v.z*.175)/(1.-v.z/14.)+vec3(camera.xy,0.);
}
vec3 path(float angle, int n){
    vec2 d=vec2(cos(angle),sin(angle));
    float side=float(2*(n%2)-1);
    if(kind==0){
        float a=fract(time*1.14+float(n/2)*.25);
        float r=.57+1.05*a;
        return vec3(side*2.08,-.78,-.131)+r*vec3(d.x,.91*d.y,.491*d.y+.21*cos(angle*2.));
    }
    if(kind==1){
        if(n<2) return vec3(side*2.42,0.,0.)+vec3(side*.32*d.x,1.96*d.y,1.61*d.x);
        if(n<4) return vec3(2.94*d.x,side*1.18,d.y*1.27+.25*d.x*side);
        return vec3(2.71*d.x,2.13*d.y,.71*side*d.x+.52*d.y);
    }
    float age=fract(airflow+float(n)*.5);
    float r=n<2 ? .345+.197*age : .362+.018*float(n-2);
    return vec3(0.,-.36,.609)+r*vec3(d.x,.69*d.y,.724*d.y);
}
void main(){
    int n=gl_InstanceID;
    float u=float(gl_VertexID/2)/152.;
    float angle=u*TAU;
    across=float((gl_VertexID&1)*2-1);
    vec3 pos=project(path(angle,n));
    vec2 tangent=project(path(angle+.015,n)).xy-pos.xy;
    vec2 normal=normalize(vec2(-tangent.y,tangent.x));
    float width=7.;
    float side=float(2*(n%2)-1);
    float phase=.5+.5*cos(angle-side*time*2.63+float(n)*2.169);
    float spot=pow(phase,12.);
    dye=mix(vec3(.12,.43,1.),vec3(.69,.94,1.),spot);
    if(kind==0){
        float t=fract(time*1.14+float(n/2)*.25);
        fade=pulse[n%2]*smoothstep(0.,.09,t)*(1.-smoothstep(.21,1.,t))*(.52+.99*phase);
        width=9.+spot*5.;
    }else if(kind==1){
        float energy=max(.73*intro,velocity[n/2]);
        fade=energy*(.44+.45*phase+1.77*spot);
        width=7.+spot*7.;
        dye+=vec3(.22,.15,0.)*float(n>=4);
    }else{
        float t=fract(airflow+float(n)*.5);
        float swirl=.5+.5*cos(3.*angle-rotor*2.+n*1.4);
        dye=mix(vec3(1.,.51,.092),vec3(1.,.895,.58),swirl);
        if(n<2){
            fade=(1.-smoothstep(.0,1.,t))*(.69+.66*spin);
            width=7.;
        }else{
            fade=(n==2?.91:.21)+swirl*.38;
            width=n==2?8.:4.;
        }
    }
    fade*=1.-.91*smoothstep(174.,224.,pos.y)*(1.-smoothstep(133.,273.,abs(pos.x)));
    gl_Position=vec4((pos.xy+normal*width*across)/vec2(640.,360.),pos.z,1.);
}
