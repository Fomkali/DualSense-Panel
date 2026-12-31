#version 330
in float across, fade;
in vec3 dye;
out vec4 frag;
void main(){
    float u=across*across;
    float a=fade*(.85*exp(-u*112.)+.31*exp(-u*5.));
    frag=vec4(dye*a,a);
}
