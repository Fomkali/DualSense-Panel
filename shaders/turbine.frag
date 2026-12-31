#version 330
in vec3 N,eye;
in vec2 uv;
flat in int slot;
uniform float spin, time, level;
out vec4 frag;
const vec3 amber=vec3(1.,.51,.091);
const vec3 cyan=vec3(.18,.79,1.);
void main(){
    vec3 n=normalize(N), v=normalize(eye);
    vec3 l=normalize(vec3(-.5,.75,.9));
    vec3 r=reflect(-v,n);
    float lit=dot(n,l)*.5+.5;
    float rim=1.-max(0.,dot(n,v));
    float spec=pow(max(0.,dot(r,l)),16.)+.42*pow(abs(r.x),9.);
    float edgeLight=pow(abs(r.y),7.);
    float glow=0.;
    vec3 tint=mix(amber,vec3(.57,.34,1.),smoothstep(.2,.82,spin));
    vec3 color=vec3(.016,.023,.058)+spin*vec3(.024,.068,.24);
    if(slot==1){
        float grooves=smoothstep(.72,.93,cos(uv.x*64.));
        color=vec3(.28,.29,.36)*lit+spec*.65+(.2+.42*edgeLight)*tint;
        color*=1.-.65*grooves;
        color+=tint*spin*.42;
        glow=.1+.44*spin;
    }else if(slot==2){
        float power=uv.y<.33 ? 1. : .45+.45*step(.0,cos(uv.x*32.));
        color=power*(tint+vec3(.29,.156,.064)+.2*level);
        glow=power*.91;
    }else if(slot==3){
        float radial=uv.y;
        vec3 blade=mix(vec3(.259,.235,.425),vec3(.49,.59,.79),radial);
        float edge=smoothstep(.70,1.,uv.x);
        color=blade*(lit*lit+.25)*(.81+.29*uv.x)+.39*spec+vec3(.079,.067,.25)*rim;
        color+=edge*mix(amber,cyan,spin)*(.51+.57*spin);
        color+=mix(vec3(.26,.108,.41),vec3(.052,.37,.69),radial)*spin;
        color+=vec3(.31,.27,.15)*pow(max(0.,1.-radial),4.);
        glow=.07+.42*edge+.25*spin;
    }else if(slot==4){
        color=vec3(.057,.081,.21)+.16*spec+.25*rim*tint;
        color+=cyan*(level*.42+.075)*(1.5-rim);
        glow=.2+level*.38;
    }else if(slot==5){
        color=cyan+vec3(.43,.2,0.)*(.54+level);
        glow=.84;
    }
    frag=vec4(color,glow);
}
