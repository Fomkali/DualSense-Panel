#version 330
in vec2 uv;
flat in float power, seed, flash;
uniform sampler2D turbulence;
uniform float time;
out vec4 frag;
float sample1(vec2 p){return texture(turbulence, p/256.).x;}
float smoke(vec2 p){
    return .53*sample1(p)+.275*sample1(p*2.15+.41)+.13*sample1(p*4.38+31.)+.065*sample1(p*9.71);
}
void main(){
    if(power<.004)discard;
    float y=uv.y, t=time*2.7+seed;
    vec2 p=vec2(uv.x*5.,y*4.-t*1.93);
    float eddy=smoke(p+vec2(seed,t*.41));
    float x=uv.x+(.10+.19*y)*(.5-eddy)+.026*sin(14.*y+t*3.)*y;
    float w=(.31+.063*power+.115*y)*(.70+.55*eddy);
    float turbulence1=smoke(vec2(x*19.+eddy*1.4,y*6.-t*6.));
    float u=abs(x)/w;
    float e=clamp(1.05-y*.96,0.,1.);
    float streak=smoke(vec2(x*48./(1.+.66*y)+eddy*3.,y*5.-t*4.1));
    float fil=sample1(vec2(x*77./(1.+.49*y)+eddy,y*4.-t*12.));
    float swirls=smoke(p*2.+vec2(eddy*2.,.7-t));
    float field=e+.85*(turbulence1-.5)+.43*(streak-.5)+.19*(fil-.5)-.55*u*u-.18*y;
    float jet=smoothstep(.02,.74,field);
    float bright=smoothstep(.59,1.15,field);
    float lobe=exp(-2.2*u*u-4.1*y*y);
    float cloud=smoothstep(.06,.68,swirls*eddy+.44*e-.114*u*u-.16);
    float mist=exp(-.4*u*u)*e;
    vec3 c=vec3(.248,.038,.64)*cloud+vec3(.099,.040,.297)*mist;
    c+=mix(vec3(.068,.13,.83),vec3(.014,.54,.93),smoothstep(.11,.88,field))*jet;
    c+=vec3(.45,.37,.45)*bright+vec3(.20,.39,.61)*lobe;
    c+=vec3(.33,.56,.81)*smoothstep(.61,.96,fil)*jet*(.25+.8*streak);
    c+=vec3(.23,.44,1.)*flash*exp(-2.*u*u);
    c*=smoothstep(-.116,.13,y)*(1.-smoothstep(.64,1.,y))*(1.-smoothstep(.75,1.,abs(x)));
    c*=min(1.1,pow(power,.45)*1.22);
    frag=vec4(c,clamp(c.b*.45,0.,.61));
}
