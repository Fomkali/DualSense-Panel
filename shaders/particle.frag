#version 330
in vec2 point;
flat in vec3 tint;
flat in float intensity, star;
out vec4 frag;
void main(){
    float r=dot(point,point);
    float ball=exp(-r*4.6)*(1.-smoothstep(.62,1.,r));
    float rays=.4*exp(-min(abs(point.x),abs(point.y))*14.)*(1.-smoothstep(.22,.98,r));
    float weight=(ball+rays*star)*intensity;
    frag=vec4(tint*weight,weight);
}
