#version 330
in vec3 N,eye,face;
flat in int kind;
flat in float power;
out vec4 frag;
void main(){
    vec3 colors[5]=vec3[](vec3(.14,.72,1.),vec3(.98,.99,1.),vec3(.46,.29,1.),
                         vec3(1.,.67,.17),vec3(.13,1.,.78));
    vec3 n=normalize(N), v=normalize(eye),l=normalize(vec3(-.57,.79,.71));
    vec3 r=reflect(-v,n);
    float f=1.-max(0.,dot(n,v));
    vec3 tint=colors[kind];
    vec3 base=mix(tint,vec3(.86,.95,1.),.24);
    float band=1.-smoothstep(.07,.17,abs(face.y+.24*face.x));
    vec3 color=base*(.43+.64*max(0.,dot(n,l)))+.55*tint*band;
    color+=vec3(.46,.78,1.)*pow(f,2.5);
    color+=1.2*pow(max(0.,dot(r,normalize(vec3(-.31,.65,.82)))),14.);
    color+=.42*pow(max(0.,dot(r,normalize(vec3(.12,-.55,.56)))),7.);
    frag=vec4(color+power*.29,.14+power*.62+band*.18);
}
