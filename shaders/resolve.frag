#version 330
in vec2 uv;
uniform sampler2D source, glow, atmosphere, hud;
uniform float fade;
uniform vec2 meter;
out vec4 frag;
void main(){
    vec3 c=texture(source,uv).rgb;
    vec3 halo=.45*texture(glow,uv).rgb+.54*texture(atmosphere,uv).rgb;
    c+=halo*(vec3(1.)-.96*c);
    vec4 ui=texture(hud,vec2(uv.x,1.-uv.y));
    c=ui.rgb+(1.-ui.a)*c;
    // The meter changes every frame. Keep the 1080p text texture on the GPU.
    if(meter.x>0.){
        vec2 p=vec2(uv.x,1.-uv.y)*vec2(1280.,720.)-vec2(736.,565.);
        float bar=floor(p.x/6.);
        if(bar>=0. && bar<18. && abs(p.y)<15.){
            float dist=length(vec2(mod(p.x,6.)-3.,max(0.,abs(p.y)-2.4-.48*bar)));
            float fill=clamp(meter.y*18.-bar,0.,1.);
            vec3 tint=bar>=16.?vec3(1.,.72,.28):mix(vec3(.41,.94,.96),vec3(.85,.89,1.),bar/18.);
            c=mix(c,mix(vec3(.72,.83,1.),tint,fill),
                  meter.x*(.23+.77*fill)*(1.-smoothstep(1.05,2.38,dist)));
        }
    }
    frag=vec4(c*(1.-fade),1.);
}
