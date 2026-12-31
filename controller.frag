#version 330
in vec3 localPos,world,N;
in float shade,pressed;
flat in int id;
uniform sampler2D panel;
uniform int stage;
uniform float cinema;
uniform float time, surfaceMix, material, spin;
uniform vec2 pulls, pulse, thrust;
out vec4 frag;
float stripe(float d,float w){
    float f=max(fwidth(d)*.62,.001);
    return 1.-smoothstep(w-f,w+f,abs(d));
}
float marking(int i,vec2 p){
    vec2 centers[4]=vec2[](vec2(1.639,1.115),vec2(1.256,.729),vec2(1.639,.342),vec2(2.025,.729));
    vec2 q=p-centers[i];
    q.x=abs(q.x);
    float d=max(.866*q.x+.50*q.y-.058,-q.y-.058);
    if(i==1)d=max(q.x,abs(q.y))-.078;
    if(i==2)d=abs(q.x-abs(q.y));
    if(i==3)d=length(q)-.098;
    return stripe(d,i==2?.012:.008)*float(i!=2 || max(q.x,abs(q.y))<.079);
}
float grain(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711,.005837))));}
float sat(float v){return clamp(v,0.,1.);}
float sq(float v){return v*v;}
vec3 satin(in vec3 n,in vec3 view, in vec3 p, out float strength){
    float ndv=sat(dot(n,view));
    vec3 r=reflect(-view,n);
    float f=pow(1.-ndv,3.);
    vec3 base=vec3(.118,.124,.159);
    float gloss=.27, focus=58.;
    bool white=id==1 || (id>=7&&id<=10) || id==47 || id==48;
    bool cap=id>=65&&id<=80;
    if(white){
        base=vec3(.784,.782,.806);
        gloss=.12; focus=35.;
    }
    if(id==1)base*=.94;
    if(id==23 || (id>=58&&id<=61)){
        base=vec3(.106,.111,.134);
        gloss=.165;
    }
    if(id==24 || id==25)base=vec3(.219,.221,.245);
    if(id==26 || id==27){
        vec2 q=p.xy-vec2(sign(p.x)*.835,0.);
        float d=length(q);
        base=vec3(.12,.124,.144)+.043*smoothstep(.22,.24,d);
        gloss=.064;
        float knurl=cos(atan(q.y,q.x)*116.)*smoothstep(.231,.283,d);
        base+=.028*knurl-.03*stripe(d-.208,.004);
        base+=.038*(grain(gl_FragCoord.xy)-.5);
    }
    if(id==41||id==42||id==43){base=vec3(.22,.232,.262);gloss=.62;}
    if(id==46)base=vec3(.38,.39,.41);
    if(cap){
        base=vec3(.762,.762,.803);
        gloss=.4; focus=116.;
        base*=.80+.20*ndv;
        if(id<=68 && p.z>.74)
            base=mix(base,vec3(.443,.455,.51),marking(id-65,p.xy));
        if(id>=69){
            int k=(id-69)/3;
            vec2 q=p.xy-vec2(-1.64,.728);
            vec2 a=k==0?q:k==1?vec2(-q.y,q.x):k==2?-q:vec2(q.y,-q.x);
            if(abs(a.x)<.045 && a.y>.26)
                base=mix(base,vec3(.46,.48,.54),1.-smoothstep(.348,.358,a.y+abs(a.x)*1.8));
        }
    }
    vec3 key=normalize(vec3(-.44,.72,1.1)), fill=normalize(vec3(.81,.44,.28));
    float spec=pow(sat(dot(n,normalize(key+view))),focus);
    float strip=smoothstep(.925,.992,dot(r,normalize(vec3(.68,.77,-.03))));
    float keyLight=.5+.5*dot(n,key);
    float side=sat(dot(n,fill));
    vec3 coolRim=vec3(.24,.38,.77)*pow(sat(dot(n,normalize(vec3(-.91,.54,-.58)))),3.)
                +vec3(.33,.37,.69)*pow(sat(dot(n,normalize(vec3(.93,-.33,-.57)))),3.);
    vec3 color=base*(vec3(.38,.40,.48)+vec3(.701,.662,.598)*sq(keyLight)+vec3(.206,.205,.226)*side);
    color+=gloss*(spec+.8*strip)*vec3(1.,.98,.945)+coolRim*.75+f*vec3(.135,.16,.243);
    color*=.35+.65*pow(sat(shade),.69);
    if(white || cap)color+=.015*(grain(gl_FragCoord.xy)-.5);
    strength=0.;
    if(id==44){
        color=vec3(.048,.22,.98)+vec3(.14,.43,.52)*shade;
        strength=.63;
    }
    if(id==45)color=abs(p.x)<.05?vec3(.98):vec3(.17,.18,.22);
    if(id==7 || id==8 || id==23){
        float dist=abs(abs(p.x)-(.745+.215*p.y));
        color+=vec3(.035,.112,.54)*exp(-17.*dist)*smoothstep(.38,.65,p.y);
    }
    // Three engraved bars on Options, fan marks on Create.
    if((id==7||id==8) && p.z>.53 && p.y>1.418){
        vec2 q=vec2(abs(p.x)-1.228,p.y-1.487);
        float mark=0.;
        if(id==8 && abs(q.x)<.047)
            mark=max(stripe(q.y,.0045),stripe(abs(q.y)-.025,.0045));
        if(id==7 && abs(q.y)<.035)
            mark=max(stripe(q.x,.005),stripe(abs(q.x)-.048-q.y*.61,.005));
        color*=1.-mark*.32;
    }
    // The video lighting is cool and soft. Keep the emitted LEDs saturated.
    if(cinema>.0){
        float bounce=smoothstep(-1.5,1.66,p.y);
        vec3 gel=mix(vec3(.31,.339,.646),vec3(.523,.546,.854),bounce);
        vec3 photo=color*gel+vec3(.014,.028,.082);
        if(!white && !cap)
            photo=color*vec3(.36,.63,.94)+vec3(.012,.053,.098);
        // A broad overhead light falls off across the shoulders and handles.
        // Anchor the gradient in model space so the lighting follows a tilt.
        if(white || cap){
            float crown=smoothstep(.64,1.51,p.y);
            float wing=smoothstep(1.09,2.25,abs(p.x));
            vec3 exposure=mix(vec3(.81,.825,.842),vec3(1.05,1.034,.916),crown);
            exposure-=wing*vec3(.286,.321,.080);
            photo*=mix(vec3(.804,.816,.907),exposure,smoothstep(-1.12,.32,p.y));
        }
        if(id==44){
            photo=vec3(.025,.075,.847)+.085*shade;
            strength=.73;
        }
        if(id==45)photo=mix(photo,vec3(.039,.075,.21),.55);
        color=mix(color,photo,cinema);
    }
    return color;
}
vec3 glass(vec2 uv, out float power){
    vec2 q=vec2(uv.x*2.-1.,uv.y*2.-1.);
    float edge=max(abs(q.x),abs(q.y));
    float rim=exp(-6.*abs(1.-edge));
    float diag=1.-uv.y+.083*sin(uv.x*4.+time*.57);
    vec3 base=mix(vec3(.243,.162,.109),vec3(.753,.465,.128),sat(diag)*.92);
    base+=vec3(.25,.155,.026)*rim;
    base+=vec3(.15,.102,.018)*exp(-26.*abs(uv.y-.012));
    base+=.045*exp(-sq((uv.y-.127-.033*q.x)*10.));
    // Fine, staggered dimples in the amber substrate.
    vec2 grid=uv*mix(vec2(86.,43.),vec2(100.,50.),cinema);
    grid.x+=.5*mod(floor(grid.y),2.);
    vec2 cell=fract(grid)-.5;
    float d=length(cell);
    float aa=.6*max(fwidth(grid.y),fwidth(uv.x*86.));
    float hole=1.-smoothstep(.166-aa,.166+aa,d);
    float bevel=1.-smoothstep(.165-aa,.165+aa,length(cell-vec2(0.,.132)));
    base+=.105*bevel-.19*hole;
    base+=vec3(.045,.047,.061)*(1.-dot(q,q)*.38);
    if(cinema>0.){
        float wave=sat(1.-uv.y+.025*sin(uv.x*4.+.55*time));
        vec3 amber=mix(vec3(.28,.256,.14),vec3(.737,.53,.132),pow(wave,1.88));
        amber+=vec3(.106,.066,.009)*rim+.039*(1.-dot(q,q));
        amber+=vec3(.024,.012,.014)*exp(-45.*abs(uv.y-.018));
        amber+=vec3(.149,.061,.006)*smoothstep(.76,.97,uv.y);
        amber+=vec3(.012,.02,.046)*exp(-sq((uv.y-.21)*6.));
        amber+=.15*bevel-.17*hole;
        base=mix(base,amber,cinema);
    }
    float field=texture(panel,uv).r;
    float ink=smoothstep(.04,.36,field);
    vec3 col=mix(base,vec3(.055,.058,.686),ink);
    col+=vec3(.122,.091,.66)*smoothstep(.025,.36,field);
    col+=vec3(.012,.403,.67)*smoothstep(.32,.65,field);
    col+=vec3(.72,.36,.12)*smoothstep(.697,.99,field);
    if(cinema>0.){
        vec3 blue=mix(base,vec3(.045,.012,.67),smoothstep(.016,.271,field));
        blue+=vec3(.0,.118,.332)*smoothstep(.23,.461,field);
        blue+=vec3(.012,.255,.11)*smoothstep(.34,.692,field);
        blue+=vec3(.29,.145,.07)*smoothstep(.61,.96,field);
        // A sliding reflection at the far lip tints the ink violet. At the
        // near edge the same stroke recedes into the blue of the light bars.
        float reflection=1.-smoothstep(.0,.55,uv.y+.024*q.x);
        float stroke=smoothstep(.04,.31,field);
        blue=mix(blue,vec3(.58,.354,.935),reflection*stroke*.58);
        blue*=1.-vec3(.22,.21,.33)*smoothstep(.08,1.12,uv.y)*stroke;
        col=mix(col,blue,cinema);
    }
    power=(.84-.26*cinema)*smoothstep(.015,.42,field);
    return col;
}
void main(){
    vec3 n=normalize(N), v=normalize(vec3(0,0,14)-world), p=localPos;
    float strength;
    vec3 color=satin(n,v,p,strength);
    float activeSide=p.x<0.?0.:1.;
    if(id==9 && p.z>.604){
        float y=(1.63-p.y)/1.08;
        vec2 uv=vec2(.5+p.x/(2.*(1.065-y*.226)),y);
        if(stage==2){
            float energy;
            vec3 c=glass(uv,energy);
            color=mix(color,c,surfaceMix);
            strength=energy*surfaceMix;
        }
        if(stage==3){
            float s=texture(panel,uv).r;
            vec2 g=uv-.5;
            float b=exp(-49.*min(.5-abs(g.x),.5-abs(g.y)));
            vec3 tray=vec3(.032,.067,.196)+vec3(.036,.131,.264)*(1.-length(g))+
                      vec3(.08,.32,.88)*b;
            float tint=.5+.5*sin(p.x*3.-p.y*4.+time*.7);
            tray+=vec3(.022,.032,.093)*tint;
            tray*=1.-.77*s;
            color=mix(color,tray,surfaceMix);
            strength=b*surfaceMix*.82;
        }
        if(stage==4){
            float field=exp(-5.*length((uv-vec2(.5,.91))*vec2(1.,.65)));
            vec3 pad=mix(vec3(.021,.048,.172),vec3(.118,.26,.78),field);
            color=mix(color,pad,spin*.94);
            strength=field*spin*.42;
        }
    }
    if(stage==0 && (id==7||id==8||id==23)){
        float e=mix(pulse.x,pulse.y,activeSide)*smoothstep(.44,1.43,abs(p.x));
        float r=length(vec2(abs(p.x)-2.15,p.y+.88));
        float ripple=pow(.5+.5*cos(r*24.-time*18.),3.);
        color=mix(color,vec3(.114,.571,1.3)+ripple*vec3(.57,.53,.2),e*.78);
        strength+=e*(.5+.5*ripple);
    }
    if(stage==1){
        float e=mix(thrust.x,thrust.y,activeSide);
        if(id==58 || id==59){
            float f=pulls[id-58];
            vec3 metal=vec3(1.03,.59,.056)*(.76+.23*dot(n,v))+
                       vec3(.22,.31,.16)*pow(sat(dot(n,normalize(vec3(-.5,.4,.8)))),4.);
            color=mix(color,metal,surfaceMix);
            strength=surfaceMix*(.2+.65*f);
        }
        float heat=e*exp(-2.78*length(vec2(abs(p.x)-2.17,p.y+1.54)));
        color+=heat*vec3(.22,.64,1.5);
        strength+=heat;
    }
    if(stage==4){
        float dist=length(vec2(p.x,p.y-.316));
        float halo=spin*exp(-dist*4.);
        color+=vec3(.17,.33,1.15)*halo;
        if((id>=14 && id<=22) || id==2)color+=spin*vec3(.25,.69,1.);
        strength+=halo;
    }
    color=mix(color,vec3(.18,.77,1.),pressed*.63);
    if(material<1.){
        float d=material*1.52-.26-(.5-.22*p.y+.058*sin(3.*p.x+time*5.));
        if(d<-.063) discard;
        float light=1.-smoothstep(-.06,.19,d);
        color=mix(color,vec3(.33,.84,1.56),light);
        strength+=light;
    }
    frag=vec4(color,sat(strength));
}
