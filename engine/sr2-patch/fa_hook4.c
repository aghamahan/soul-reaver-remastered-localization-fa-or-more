// Stateless Persian shaping/RTL hook v7 for sr1.prx (v6 logic + align-fix entry + clean atlas mode).
// Hooks draw (0x1a9140) and width (0x1a8b30): logical Persian UTF-8 is
// transformed into a stack buffer of visual-order PUA codepoints; the
// lookup hook (0x1aa560) translates PUA to borrowed atlas codes.
// No writable state anywhere: code+rodata live in the code-segment cave
// (filesz extended to page end, flags stay X-only like the original).
#include "tables.h"
#define PUA_BASE 0xE000
#define PUA_LIG  (PUA_BASE + NLET*4)
#define PUA_PUNCT (PUA_LIG + 1)
#define MAXI 256
static int is_dual(int cp){
    static const unsigned short d[]={1576,1662,1578,1579,1580,1670,1581,1582,
        1587,1588,1589,1590,1591,1592,1593,1594,1601,1602,1705,1711,1604,1605,
        1606,1607,1740,1574};
    for(unsigned i=0;i<sizeof(d)/2;i++) if(d[i]==cp) return 1;
    return 0;
}
static int is_right(int cp){
    static const unsigned short d[]={1575,1570,1571,1573,1583,1584,1585,1586,
        1688,1608,1572,1577,1609};
    for(unsigned i=0;i<sizeof(d)/2;i++) if(d[i]==cp) return 1;
    return 0;
}
static int is_diac(int cp){return (cp>=0x64B&&cp<=0x652)||cp==0x670||cp==0xFEFF;}
static int letter_index(int cp){
    for(int i=0;i<NLET;i++) if(LETTERS[i]==cp) return i;
    return -1;
}
static int decode(const unsigned char*s,int*cp){
    unsigned c=s[0];
    if(c<0x80){*cp=c;return 1;}
    if(c>=0xC2&&c<0xE0&&(s[1]&0xC0)==0x80){
        *cp=((c&0x1F)<<6)|(s[1]&0x3F);return 2;}
    if(c>=0xE0&&c<0xF0&&(s[1]&0xC0)==0x80&&(s[2]&0xC0)==0x80){
        *cp=((c&0xF)<<12)|((s[1]&0x3F)<<6)|(s[2]&0x3F);return 3;}
    *cp=0xFFFD;return 1;
}
static int has_persian(const char*s){
    for(int i=0;s[i]&&i<8192;){
        unsigned c=(unsigned char)s[i];
        if(c>=0xC2&&!s[i+1]) break;
        if(c>=0xE0&&!s[i+2]) break;
        int cp,n=decode((const unsigned char*)s+i,&cp);
        if(letter_index(cp)>=0) return 1;
        i+=n;
    }
    return 0;
}
static int encode(char*out,int cp){
    unsigned char*o=(unsigned char*)out;
    if(cp<0x80){o[0]=cp;return 1;}
    if(cp<0x800){o[0]=0xC0|(cp>>6);o[1]=0x80|(cp&0x3F);return 2;}
    o[0]=0xE0|(cp>>12);o[1]=0x80|((cp>>6)&0x3F);
    o[2]=0x80|(cp&0x3F);return 3;
}
// Transform one line [s,end) into out; return bytes written or -1.
static int xform_line(const unsigned char*s,const unsigned char*end,char*out,int outcap){
    unsigned short cps[MAXI]; unsigned short shaped[MAXI]; signed char dir[MAXI];
    short tokoff[MAXI]; short toklen[MAXI];
    int n=0; const unsigned char*p=s;
    while(p<end){
        if(n>=MAXI) return -1;
        tokoff[n]=0; toklen[n]=0;
        if(*p=='<'){
            const unsigned char*q=p+1;
            while(q<end&&*q!='>'&&q-p<40) q++;
            if(q<end&&*q=='>'&&q>p+1){
                cps[n]=0xFFFE; tokoff[n]=p-s; toklen[n]=q-p+1; n++; p=q+1; continue;
            }
        }
        int cp,used=decode(p,&cp);
        cps[n]=cp; n++; p+=used;
    }
    for(int i=0;i<n;i++){
        int cp=cps[i]; shaped[i]=cp>65535?0xFFFD:cp; dir[i]=0;
        if(cp==0xFFFE){dir[i]=1;continue;}
        if(is_diac(cp)||cp==0x200C||cp==0x640||cp==0x200D){
            shaped[i]=0xFFFF;dir[i]=2;continue;}
        int li=letter_index(cp);
        if(li>=0){
            int prev=-1,next=-1;
            for(int j=i-1;j>=0;j--) if(!is_diac(cps[j])){prev=cps[j];break;}
            for(int j=i+1;j<n;j++) if(!is_diac(cps[j])){next=cps[j];break;}
            int jp=is_dual(prev);
            int jn=is_dual(cp)&&(is_dual(next)||is_right(next));
            int form=(jp&&jn)?2:jn?1:jp?3:0;
            shaped[i]=PUA_BASE+li*4+form;dir[i]=2;continue;
        }
        if(cp==0x60C){shaped[i]=PUA_PUNCT+0;dir[i]=2;continue;}
        if(cp==0x61B){shaped[i]=PUA_PUNCT+1;dir[i]=2;continue;}
        if(cp==0x61F){shaped[i]=PUA_PUNCT+2;dir[i]=2;continue;}
        if(cp==0xAB){shaped[i]=PUA_PUNCT+3;dir[i]=2;continue;}
        if(cp==0xBB){shaped[i]=PUA_PUNCT+4;dir[i]=2;continue;}
        if(cp==0x2013||cp=='-'){shaped[i]=PUA_PUNCT+5;dir[i]=2;continue;}
        if(cp=='('){shaped[i]=')';dir[i]=2;continue;}
        if(cp==')'){shaped[i]='(';dir[i]=2;continue;}
        if(cp=='['){shaped[i]=']';dir[i]=2;continue;}
        if(cp==']'){shaped[i]='[';dir[i]=2;continue;}
        if((cp>='A'&&cp<='Z')||(cp>='a'&&cp<='z')||
           (cp>='0'&&cp<='9')||cp=='@') dir[i]=1;
    }
    for(int i=0;i+1<n;i++){
        if(cps[i]==1604&&cps[i+1]==1575&&shaped[i]>=PUA_BASE&&
           ((shaped[i]-PUA_BASE)&3)!=0&&((shaped[i]-PUA_BASE)&3)!=3){
            shaped[i]=PUA_LIG;shaped[i+1]=0xFFFF;
        }
    }
    for(int i=0;i<n;i++) if(!dir[i]){
        int l=0,r=0;
        for(int j=i-1;j>=0;j--) if(dir[j]){l=dir[j];break;}
        for(int j=i+1;j<n;j++) if(dir[j]){r=dir[j];break;}
        dir[i]=(l&&l==r)?l:2;
    }
    short starts[MAXI]; int nruns=0;
    for(int i=0;i<n;i++) if(i==0||dir[i]!=dir[i-1]) starts[nruns++]=i;
    int outn=0;
    for(int r=nruns-1;r>=0;r--){
        int a=starts[r],b=(r+1<nruns)?starts[r+1]:n;
        if(dir[a]==2){
            for(int i=b-1;i>=a;i--){
                if(shaped[i]==0xFFFF) continue;
                if(outn+3>outcap) return -1;
                outn+=encode(out+outn,shaped[i]);
            }
        }else{
            for(int i=a;i<b;i++){
                if(cps[i]==0xFFFE){
                    if(outn+toklen[i]>outcap) return -1;
                    for(int k=0;k<toklen[i];k++) out[outn++]=s[tokoff[i]+k];
                }else if(shaped[i]!=0xFFFF){
                    if(outn+3>outcap) return -1;
                    outn+=encode(out+outn,shaped[i]);}
            }
        }
    }
    return outn;
}
const char*fa_transform(const char*s,char*buf,int bufsz){
    if(!s||!s[0]||!buf||bufsz<16) return s;
    if(!has_persian(s)) return s;
    int outn=0; const unsigned char*p=(const unsigned char*)s;
    while(1){
        const unsigned char*e=p;
        while(*e&&*e!='\n') e++;
        if(outn+2>=bufsz) return s;
        int w=xform_line(p,e,buf+outn,bufsz-outn-1);
        if(w<0) return s;
        outn+=w;
        if(!*e) break;
        buf[outn++]='\n'; p=e+1;
    }
    buf[outn]=0;
    return buf;
}

#if FA_MODE == 2
#include "atlas_tables.h"
// Clean-atlas lookup: returns advance >=0 and fills one layer
// {quad_index, xoff, yoff, font_type}, or -1 to fall through to the
// original lookup. PUA forms use the dedicated Vazirmatn atlas
// (serif: FONT2 page1 quads; menu: FONT0 quads, overflow in PH1 cave).
// Menu ASCII/(c) also use the clean FONT0 atlas. Serif ASCII and all
// other codepoints keep the original path untouched.
int hook_lookup_full(int cp, int font_class, int *layers, int *count){
    int menu = 0; (void)font_class;
    int adv, quad;
    if(cp >= PUA_BASE && cp < PUA_BASE + NLET*4 + 1){
        int fi = FORM_IDX[cp - PUA_BASE];
        if(fi == 255){  // unused positional form: safe space, no glyph
            if(count) *count = 0;
            return 0 ? 5 : 6;
        }
        adv  = 0 ? MENU_AQ[fi][0]  : SERIF_AQ[fi][0];
        quad = 0 ? MENU_AQ[fi][1]  : SERIF_AQ[fi][1];
        if(menu && quad >= 1000)
            quad = (int)(((const char*)MENU_CAVE_QUADS - (const char*)0x227450) / 28)
                   + (quad - 1000);
    }else if(letter_index(cp) >= 0){
        // Logical (unshaped) Persian: the layout/wrap function
        // 0x1a9aa0 measures the ORIGINAL logical string glyph by
        // glyph, so Persian codepoints used to get advance ~0 and
        // centered subtitles started at screen center and ran
        // right. Return the corpus-weighted mean advance of the
        // letter's positional forms (isolated quad as the layer;
        // layout only reads advance + layer type). Draw/measure
        // never see logical Persian (transformed to PUA first).
        static const unsigned char SERIF_LOGICAL_ADV[NLET]={
            5,6,6,5,7,7,12,14,15,15,15,15,11,12,8,8,8,19,20,19,
            20,15,15,12,12,11,11,11,11,10,12,10,10,10,12,11,7,10,16,9};
        static const unsigned char MENU_LOGICAL_ADV[NLET]={
            5,5,5,5,7,6,11,13,13,13,13,13,10,11,7,7,7,18,18,18,
            19,14,13,11,10,10,10,10,10,9,11,9,9,9,11,9,6,9,14,8};
        int li = letter_index(cp);
        int fi = FORM_IDX[li*4];
        adv = 0 ? MENU_LOGICAL_ADV[li] : SERIF_LOGICAL_ADV[li];
        quad = 0 ? MENU_AQ[fi][1] : SERIF_AQ[fi][1];
        if(menu && quad >= 1000)
            quad = (int)(((const char*)MENU_CAVE_QUADS - (const char*)0x227450) / 28)
                   + (quad - 1000);
    }else if(cp==0x60C||cp==0x61B||cp==0x61F||cp==0xAB||cp==0xBB||cp==0x2013){
        // Persian punctuation in logical text: advance of the ASCII
        // equivalent the transform substitutes (, ; ? " ' -).
        static const unsigned char SERIF_PUNCT_ADV[6]={4,4,8,5,4,9};
        int pi = cp==0x60C?0:cp==0x61B?1:cp==0x61F?2:cp==0xAB?3:cp==0xBB?4:5;
        if(count) *count = 0;
        if(layers) layers[3] = 0;
        return 0 ? MENU_ASCII_AQ[pi==0?12:pi==1?27:pi==2?31:pi==3?2:pi==4?7:13][0]
                    : SERIF_PUNCT_ADV[pi];
    }else if(is_diac(cp)||cp==0x200C||cp==0x200D||cp==0x640){
        if(count) *count = 0;
        if(layers) layers[3] = 0;
        return 0;
    }else if(cp>=PUA_PUNCT&&cp<=PUA_PUNCT+5){
        static const unsigned char pa[6]={4,4,8,5,4,9};
        static const unsigned char pq[6]={22,37,41,12,17,23};
        adv=pa[cp-PUA_PUNCT]; quad=pq[cp-PUA_PUNCT];
    }else if(cp>=0xE000&&cp<=0xF8FF){
        if(count) *count=0;
        if(layers) layers[3]=0;
        return 6;
    }else{
        return -1;
    }
    if(layers){
        layers[0] = quad; layers[1] = 0; layers[2] = 0;
        layers[3] = 0;
    }
    if(count) *count = 1;
    return adv;
}

// --- v8 center fix: layout/wrap hook (0x1a9aa0) ---
// Root cause of right-shifted subtitles: layout measures the logical
// string (advance ~0 for Persian before the lookup fix above) and
// computes x0=(512-maxwidth)/2+x, then draws each line left-aligned
// at x0+(maxwidth-linewidth)/2 with the center bit cleared. Even with
// weighted logical advances that centering is only approximate.
// Exact path for centered Persian: wrap the LOGICAL text here by true
// shaped width, transform each line to visual PUA, and call the
// original layout per line (tramp_layout) with a huge wrap width so it
// cannot re-wrap the visual order; it then centers the line by its
// exact PUA width: x+(512-linewidth)/2. Non-centered or non-Persian
// text returns -1 and the entry falls through to the original layout
// untouched (weighted logical advances still fix its wrap/box width).
__attribute__((visibility("hidden")))
int tramp_layout(const char*s,int flag,int color,
                 float x,float y,float scale,float maxw);
__attribute__((visibility("hidden")))
int tramp_draw(const char*s,int flag,int color,int ecx,
               float x,float y,float scale);
static const unsigned char SERIF_ASCII_ADV[95]={
    6,4,5,11,10,11,12,4,7,6,8,9,4,9,4,11,10,6,10,9,10,10,11,9,11,11,
    3,4,9,10,9,8,21,16,12,14,15,12,10,15,15,5,5,14,11,18,15,16,12,
    17,14,11,12,14,15,21,14,13,14,4,11,4,8,11,4,11,11,9,11,10,7,10,
    11,5,4,11,5,17,11,11,11,11,8,8,6,11,11,17,11,10,10,7,3,8,17};
// True shaped width of one logical line [s,s+len), in layout units
// (advance*scale, menu layer type 4 multiplies by 1.45 like layout).
static float shaped_width(const char*s,int len,int menu,float scale){
    char logical[512], visual[512];
    if(len>500) len=500;
    for(int i=0;i<len;i++) logical[i]=s[i];
    logical[len]=0;
    const char*v=fa_transform(logical,visual,512);
    int sum=0;
    if(v==logical) return (float)len*8.0f*scale; // estimate, never zero
    for(int i=0;v[i];){
        if(v[i]=='<'){
            int j=i+1; while(v[j]&&v[j]!='>'&&j-i<40) j++;
            if(v[j]=='>'){ sum+=18; i=j+1; continue; }
        }
        int cp,used=decode((const unsigned char*)v+i,&cp);
        i+=used;
        if(cp>=PUA_BASE&&cp<PUA_BASE+NLET*4+1){
            int fi=FORM_IDX[cp-PUA_BASE];
            sum += fi==255 ? (0?5:6)
                           : (0?MENU_AQ[fi][0]:SERIF_AQ[fi][0]);
        }else if(cp>=PUA_PUNCT&&cp<=PUA_PUNCT+5){
            static const unsigned char pa[6]={4,4,8,5,4,9};
            sum += 0 ? MENU_ASCII_AQ[cp-PUA_PUNCT==0?12:cp-PUA_PUNCT==1?27:
                        cp-PUA_PUNCT==2?31:cp-PUA_PUNCT==3?2:
                        cp-PUA_PUNCT==4?7:13][0] : pa[cp-PUA_PUNCT];
        }else if(cp>=32&&cp<=126){
            sum += 0 ? MENU_ASCII_AQ[cp-32][0] : SERIF_ASCII_ADV[cp-32];
        }else if(cp==169&&menu){
            sum += MENU_ASCII_AQ[95][0];
        }
    }
    // Menu layer type is 0 (original lookup: type=page, menu page 0);
    // type 4 is CJK (classes 5/9) and inflates advance by 1.45 in
    // draw/measure. v9: menu returns type 0, no multiplier here.
    return (float)sum*scale;
}
int fa_layout(const char*s,int flag,int color,
              float x,float y,float scale,float maxw){
    if(!s||!has_persian(s)) return -1;
    int total=0; while(s[total]) total++;
    if(total>4000) return -1;
    if(maxw<=0.0f) maxw=512.0f;
    int menu=0; // v11: class15 forced to serif class1 everywhere
    short ls[32],le[32];int n=0;
    int p=0;
    while(p<=total&&n<32){
        int pend=p; while(pend<total&&s[pend]!='\n') pend++;
        int cur=p;
        while(cur<pend&&s[cur]==' ') cur++;
        if(cur>=pend){ ls[n]=cur; le[n]=cur; n++; }
        while(cur<pend&&n<32){
            int line_start=cur,line_end=cur;
            while(cur<pend){
                int wstart=cur;
                while(cur<pend&&s[cur]!=' ') cur++;
                int wend=cur;
                while(cur<pend&&s[cur]==' ') cur++;
                if(line_end>line_start&&
                   shaped_width(s+line_start,wend-line_start,menu,scale)>maxw){
                    cur=wstart; break;
                }
                line_end=wend;
                if(cur>=pend) break;
            }
            ls[n]=line_start; le[n]=line_end; n++;
            if(n==32&&cur<pend){ le[31]=pend; cur=pend; }
        }
        if(pend>=total) break;
        p=pend+1;
        if(p>total) break;
        if(p==total){ if(n<32){ ls[n]=p; le[n]=p; n++; } break; }
    }
    if(n==0) return -1;
    float lineh=scale*20.0f;
    float dx=(flag&2)?x:x+(512.0f-maxw)*0.5f;
    if(flag&4) y+=(float)(n-1)*lineh*0.5f;
    else if(flag&8) y-=(float)(n-1)*lineh;
    for(int i=0;i<n;i++){
        char logical[512],visual[1024];
        int len=le[i]-ls[i]; if(len>500) len=500;
        for(int k=0;k<len;k++) logical[k]=s[ls[i]+k];
        logical[len]=0;
        const char*v=fa_transform(logical,visual,1024);
        // v3 crash fix: draw the visual line directly. Calling the
        // original layout here stacked its 0x20b8 frame (16x512 line
        // buffers + canary) under fa_layout+draw+measure hooks; in
        // combat call depth that tripped STACK_CHECK. Draw centers
        // flag&2 by exact measured PUA width, same x as layout.
        // Non-centered Persian also stays off the original layout
        // frame: same left edge layout would use, x+(512-maxw)/2.
        tramp_draw(v,flag,color,0,dx,y+(float)i*lineh,scale);
    }
    return n;
}
#endif
