#version 330
in vec2 uv;
uniform sampler2D source;
uniform vec2 stepSize;
uniform int extract;
out vec4 frag;
vec3 powerAt(vec2 q){
    vec4 s=texture(source,q);
    return s.rgb*s.a;
}
void main(){
    if(extract!=0){
        vec2 s=stepSize, d=s*vec2(1,-1);
        vec3 a=powerAt(uv+s)+powerAt(uv-s)+powerAt(uv+d)+powerAt(uv-d);
        frag=vec4(a*.25,1.);
    }else{
        vec3 c=texture(source,uv).rgb*.227027;
        c+=(texture(source,uv+stepSize*1.384615).rgb+texture(source,uv-stepSize*1.384615).rgb)*.316216;
        c+=(texture(source,uv+stepSize*3.230769).rgb+texture(source,uv-stepSize*3.230769).rgb)*.070270;
        frag=vec4(c,1.);
    }
}
