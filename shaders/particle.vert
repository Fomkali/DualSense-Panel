#version 330
// Instanced soft billboards with a constant apparent width or a short velocity streak.
in vec4 start;
in vec3 delta;
uniform mat3 rotation;
uniform vec3 camera;
uniform float time, spin, age, material, cinema;
uniform vec2 thrust, ignition, pulse;
uniform int kind;
out vec2 point;
flat out vec3 tint;
flat out float intensity, star;
float hash(float n){return fract(sin(n*43.157+8.64)*3845.315);}
const float TAU=6.2831853;
vec3 project(vec3 p){
    vec3 v=rotation*p;
    return vec3(v.xy*camera.z,-v.z*.175)/(1.-v.z/14.)+vec3(camera.xy,0.);
}
void main(){
    float n=float(gl_InstanceID);
    float a=hash(n+12.), b=hash(n+113.), c=hash(n+662.), f=hash(n+972.);
    point=vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.;
    vec3 pos=vec3(0.);
    tint=mix(vec3(.16,.29,1.),vec3(.46,.93,1.),a);
    intensity=0.;
    float size=1.+a*2.7;
    vec2 streak=vec2(0);
    star=0.;
    if(kind==0){ // foam and hot ejecta trailing the moving handles
        int i=gl_InstanceID%2;
        float side=float(i*2-1), power=thrust[i], flash=ignition[i];
        float life=fract(time*(1.9+b*1.65)+a);
        vec3 base=vec3(2.115*side,-1.395,-.29);
        vec2 origin=project(base).xy;
        vec2 dir=normalize(project(base+vec3(.11*side,-1.,-.12)).xy-origin+vec2(0.,-27.));
        vec2 axis=vec2(-dir.y,dir.x);
        float spread=c*2.-1.;
        float dist=life*(.56+power*(1.12+b*2.01)+.4*flash);
        float lateral=spread*(.24+.32*dist)+.03*sin(time*6.+n+dist*5.);
        pos=vec3(origin+(axis*lateral+dir*dist)*camera.z,.84);
        streak=(dir+axis*(spread*.36))*(.012+f*f*.152)*camera.z*(.5+.7*power);
        size=(.31+b*.61)*camera.z/139.;
        intensity=smoothstep(0.,.21,life)*(1.-smoothstep(.4,1.,life))*min(1.,power*3.)*(.46+f*.79);
        tint=mix(vec3(.34,.32,1.),vec3(.72,1.,1.),1.-life);
    }else if(kind==1){ // rising sparks, persisted in pad space after a lift
        float t=clamp(delta.x/.74,0.,1.);
        float seed=start.w;
        a=hash(seed*411.); b=hash(seed*713.); c=hash(seed*983.);
        vec3 p=start.xyz+vec3((a-.5)*t*.63-delta.y*t*.16,
                         (.18+b*.84)*t-.18*t*t+delta.z*t*.16,.028+t*(.07+c*.47));
        pos=project(p);
        size=(1.+3.*b)*(1.-.52*t)*camera.z/183.;
        star=step(.73,a);
        intensity=(1.-smoothstep(.04,.83,t))*(.32+b*.84)*(.7+.3*cos(t*17.+c*17.));
        tint=mix(vec3(.17,.22,1.),vec3(.53,.97,1.),c);
        tint=mix(tint,mix(vec3(.03,.055,1.),vec3(.33,.61,1.),c),cinema);
        size*=1.+.21*cinema;
        streak=vec2((a-.5)*2.,.9+b*1.7);
    }else if(kind==2){ // shards lifted by the microphone's airflow
        float t=fract(age+b), radius=pow(t,.7)*(.48+f*.66);
        float p=a*TAU+2.*t;
        vec3 origin=vec3((f-.5)*.37,.34,.776);
        vec3 d=vec3(radius*cos(p),t*(.45+c*.79)+sin(p)*radius*.26,t*(.18+.91*b));
        pos=project(origin+d*(.29+1.12*spin));
        star=step(.8,c);
        size=(1.1+b*b*4.4)*(1.-.48*t);
        intensity=spin*(1.-smoothstep(.06,1.,t))*(.42+.73*a);
        tint=mix(vec3(.22,.15,1.),vec3(.39,.92,1.),f);
        streak=vec2(cos(p)*t,1.)*(.36+3.*t*spin);
    }else if(kind==3){ // a scanned sample of the actual GLB surface
        float d=material*1.52-.26-(.5-.22*start.y+.058*sin(3.*start.x+time*5.));
        float scatter=max(0.,-d);
        vec3 p=start.xyz+delta*scatter*scatter*2.;
        pos=project(p);
        pos.z=clamp(pos.z-.012,-.99,.99);
        intensity=(1.-smoothstep(.0,.31,d))*(1.-smoothstep(.24,.87,scatter))*(.39+a*.68);
        size=(1.78+b*3.1)*(1.+scatter);
        star=step(.975,f);
        tint=mix(vec3(.23,.36,1.),vec3(.68,1.,1.),c);
    }else if(kind==4){ // mic intake
        float t=1.-fract(age*.6+b);
        float r=.36+t*t*(1.9+a*1.5);
        float p=a*TAU-t*t*3.2;
        vec3 o=vec3(0.,-.36,.589);
        vec3 q=vec3(r*cos(p),r*sin(p)*.69,r*sin(p)*.72+.05);
        pos=project(o+q);
        intensity=spin*(1.-smoothstep(.22,.89,t))*(.18+.51*c);
        streak=vec2(cos(p),sin(p))*(3.+7.*b);
        size=.82+1.6*c;
        tint=mix(vec3(1.,.51,.06),vec3(.42,.29,1.),a);
    }else if(kind==5){ // haptic arcs release polychromatic sparks
        int i=gl_InstanceID%2;
        float side=float(i*2-1);
        float t=fract(time*.9+a);
        float theta=b*TAU+time*.38;
        vec3 p=vec3(side*2.06,-.71,-.06)+vec3(cos(theta),sin(theta),c-.34)*(.51+1.01*t);
        pos=project(p);
        intensity=pulse[i]*(1.-smoothstep(.05,.94,t))*(.63+.59*c);
        size=(1.2+3.8*b)*(1.-.31*t);
        star=step(.56,f);
    }else if(kind==6){ // light gathered around an active fingertip
        pos=project(start.xyz+vec3(0.,0.,.044));
        intensity=.96-.29*cinema;
        tint=mix(vec3(.62,.85,1.),vec3(.23,.42,1.),cinema);
        size=(20.+9.*cinema+1.7*sin(time*13.))*camera.z/183.;
        star=.15;
    }else if(kind==7){ // motes in the surrounding light, behind every instrument
        pos=vec3(1390.*(fract(a+time*.003*(c-.5))-.5),
                 790.*(fract(f+time*(.008+.012*b))-.5),.97);
        float glint=pow(.5+.5*cos(time*(.67+c)+n),5.);
        intensity=(.022+.19*glint)*(.5+.9*c);
        tint=mix(vec3(.25,.32,1.),vec3(.36,.74,1.),b);
        star=step(.93,a);
        size=1.+1.5*b+1.5*glint;
    }
    if(kind!=3)intensity*=1.-.78*smoothstep(171.,232.,pos.y)*(1.-smoothstep(124.,264.,abs(pos.x)));
    vec2 axis=length(streak)>.001?normalize(streak):vec2(0,1);
    vec2 offset=point.x*size*vec2(axis.y,-axis.x)+point.y*(axis*size+streak);
    gl_Position=vec4((pos.xy+offset)/vec2(640.,360.),pos.z,1.);
}
