// Stateless Persian shaping/RTL hook v6 for sr1.prx (v5 logic + NULL/PUA safety).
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
static int is_diac(int cp){return (cp>=0x64B&&cp<=0x652)||cp==0x670;}
static int letter_index(int cp){
    for(int i=0;i<NLET;i++) if(LETTERS[i]==cp) return i;
    return -1;
}
static int decode(const unsigned char*s,int*cp){
    unsigned c=s[0];
    if(c<0x80){*cp=c;return 1;}
    if((c&0xE0)==0xC0&&(s[1]&0xC0)==0x80){*cp=((c&0x1F)<<6)|(s[1]&0x3F);return 2;}
    if((c&0xF0)==0xE0&&(s[1]&0xC0)==0x80&&(s[2]&0xC0)==0x80){
        *cp=((c&0xF)<<12)|((s[1]&0x3F)<<6)|(s[2]&0x3F);return 3;}
    if((c&0xF8)==0xF0&&(s[1]&0xC0)==0x80&&(s[2]&0xC0)==0x80&&(s[3]&0xC0)==0x80){
        *cp=((c&7)<<18)|((s[1]&0x3F)<<12)|((s[2]&0x3F)<<6)|(s[3]&0x3F);return 4;}
    *cp=c;return 1;
}
static int has_persian(const char*s){
    for(int i=0;s[i]&&i<8192;){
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
    if(cp<0x10000){o[0]=0xE0|(cp>>12);o[1]=0x80|((cp>>6)&0x3F);
        o[2]=0x80|(cp&0x3F);return 3;}
    o[0]=0xF0|(cp>>18);o[1]=0x80|((cp>>12)&0x3F);
    o[2]=0x80|((cp>>6)&0x3F);o[3]=0x80|(cp&0x3F);return 4;
}
// Transform one line [s,end) into out; return bytes written or -1.
static int xform_line(const unsigned char*s,const unsigned char*end,char*out){
    int cps[MAXI]; unsigned short shaped[MAXI]; signed char dir[MAXI];
    const unsigned char*tok[MAXI]; short toklen[MAXI];
    int n=0; const unsigned char*p=s;
    while(p<end){
        if(n>=MAXI) return -1;
        tok[n]=0; toklen[n]=0;
        if(*p=='<'){
            const unsigned char*q=p+1;
            while(q<end&&*q!='>'&&q-p<40) q++;
            if(q<end&&*q=='>'&&q>p+1){
                cps[n]=-2; tok[n]=p; toklen[n]=q-p+1; n++; p=q+1; continue;
            }
        }
        int cp,used=decode(p,&cp);
        cps[n]=cp; n++; p+=used;
    }
    for(int i=0;i<n;i++){
        int cp=cps[i]; shaped[i]=cp>65535?0xFFFD:cp; dir[i]=0;
        if(cp==-2){dir[i]=1;continue;}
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
                outn+=encode(out+outn,shaped[i]);
            }
        }else{
            for(int i=a;i<b;i++){
                if(cps[i]==-2){
                    for(int k=0;k<toklen[i];k++) out[outn++]=tok[i][k];
                }else if(shaped[i]!=0xFFFF) outn+=encode(out+outn,shaped[i]);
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
        if(outn+ (int)(e-p)*3+2>=bufsz) return s;
        int w=xform_line(p,e,buf+outn);
        if(w<0) return s;
        outn+=w;
        if(!*e) break;
        buf[outn++]='\n'; p=e+1;
    }
    buf[outn]=0;
    return buf;
}
int hook_lookup_cp(int cp,int font_class){
    if(cp<0xE000||cp>0xF8FF) return cp;
    int menu=(font_class==15);
    if(cp>=PUA_BASE&&cp<PUA_BASE+NLET*4){
        int v=cp-PUA_BASE;
        int code=menu?MENU_MAP[v>>2][v&3]:SERIF_MAP[v>>2][v&3];
        return code?code:' ';
    }
    if(cp==PUA_LIG) return menu?MENU_LIG:SERIF_LIG;
    if(cp>=PUA_PUNCT&&cp<=PUA_PUNCT+5){
        static const char serif_p[]={',',';','?','"','\'',','};
        static const char menu_p[]={',',';','?','"','"','-'};
        return menu?menu_p[cp-PUA_PUNCT]:serif_p[cp-PUA_PUNCT];
    }
    return ' ';  // unknown PUA: safe existing cell, never a NULL glyph
}
