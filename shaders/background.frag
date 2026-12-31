#version 330
in vec2 uv;
uniform float time, cinema;
uniform vec2 energy;
out vec4 frag;
void main(){
    vec2 p=uv-.5;
    vec2 a=p+vec2(.13*sin(time*.27),.19);
    vec2 b=p-vec2(.32,.08*cos(time*.18));
    float cloud=exp(-dot(a,a)*5.5);
    float sky=exp(-dot(b,b)*12.);
    float vignette=1.-.83*dot(p,p);
    vec3 col=vec3(.023,.026,.076)+vec3(.025,.037,.106)*cloud+vec3(.003,.026,.066)*sky;
    col+=vec3(.022,.005,.033)*smoothstep(.0,.48,p.y);
    vec3 night=vec3(.003,.004,.193)+vec3(.004,.012,.18)*cloud+vec3(.022,.053,.135)*sky;
    night+=vec3(.026,.06,.142)*smoothstep(.23,.54,p.y);
    col=mix(col,night,cinema);
    vec2 l=uv-vec2(.26,.65),r=uv-vec2(.74,.65);
    col+=vec3(.035,.07,.29)*(energy.x*exp(-dot(l,l)*24.)+energy.y*exp(-dot(r,r)*24.));
    float dither=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))));
    frag=vec4(col*vignette+(dither-.5)*.004,0.);
}
