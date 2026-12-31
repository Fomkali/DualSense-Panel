#version 330
in vec2 pos;
flat in vec2 A, B;
flat in vec3 decay;
out float field;
void main(){
    vec2 ab=B-A;
    float t=clamp(dot(pos-A,ab)/max(.001,dot(ab,ab)),0.,1.);
    vec2 dp=pos-A-ab*t;
    float q=dot(dp,dp)/(decay.x*decay.x);
    field=decay.y*(.67*exp(-q*1.12)+.33*exp(-q*.24));
}
