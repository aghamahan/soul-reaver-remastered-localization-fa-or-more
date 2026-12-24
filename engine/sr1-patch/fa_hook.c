// Injected Persian shaping/RTL hook for sr1.prx (freestanding, PIC).
// Hook A: next-char  VA 0x1a8d20  int f(int *out_cp, const char *s, int *page)
// Hook B: glyph lookup VA 0x1aa560 int f(int cp, int *layers, int *count,
//                                          int font_class, int page)
// Logical Persian UTF-8 in, visual-order PUA codepoints out of hook A;
// hook B translates PUA to the borrowed atlas code for menu (class 15)
// or serif (other classes), so the existing atlas/renderer draws it.
#include "tables.h"

#define PUA_BASE 0xE000
#define PUA_LIG  (PUA_BASE + NLET*4)
#define PUA_PUNCT (PUA_LIG + 1)   // ، ؛ ؟ « » – -
#define MAXI 256

typedef int (*next_fn)(int *, const char *, int *);

// Trampolines are emitted by the patcher right after this blob:
//   tramp_next:   displaced prologue; jmp orig_next+6
//   tramp_lookup: displaced prologue; jmp orig_lookup+6
// Their addresses are passed via these two slots at fixed offsets that
// the patcher fills in (module-relative VAs, relocated at load by the
// RIP-relative lea in base()).
extern char tramp_next_slot[], tramp_lookup_slot[];

static unsigned long base(void) {
    unsigned long here;
    __asm__ volatile("lea (%%rip),%0" : "=r"(here));
    return here - (CAVE_VA + BASE_OFF);
}
static next_fn orig_next(void) {
    return (next_fn)(base() + TRAMP_NEXT_VA);
}

struct Item { int cp; short len; signed char page; signed char dir; };
static struct Item items[MAXI];
static const char *expected;
static int idx, count;

static int is_dual(int cp) {
    // بپتثجچحخسشصضطظعغفقکگلمنهیئ
    static const unsigned short d[] = {1576,1662,1578,1579,1580,1670,1581,1582,
        1587,1588,1589,1590,1591,1592,1593,1594,1601,1602,1705,1711,1604,1605,
        1606,1607,1740,1574};
    for (unsigned i = 0; i < sizeof(d)/2; i++) if (d[i] == cp) return 1;
    return 0;
}
static int is_right(int cp) { // اآأإدذرزژوؤةى
    static const unsigned short d[] = {1575,1570,1571,1573,1583,1584,1585,1586,
        1688,1608,1572,1577,1609};
    for (unsigned i = 0; i < sizeof(d)/2; i++) if (d[i] == cp) return 1;
    return 0;
}
static int is_diac(int cp) { return (cp >= 0x64B && cp <= 0x652) || cp == 0x670; }
static int letter_index(int cp) {
    for (int i = 0; i < NLET; i++) if (LETTERS[i] == cp) return i;
    return -1;
}
static int decode(const unsigned char *s, int *cp) {
    unsigned c = s[0];
    if (c < 0x80) { *cp = c; return 1; }
    if ((c & 0xE0) == 0xC0 && (s[1] & 0xC0) == 0x80) {
        *cp = ((c & 0x1F) << 6) | (s[1] & 0x3F); return 2;
    }
    if ((c & 0xF0) == 0xE0 && (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80) {
        *cp = ((c & 0x0F) << 12) | ((s[1] & 0x3F) << 6) | (s[2] & 0x3F); return 3;
    }
    if ((c & 0xF8) == 0xF0 && (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80 &&
        (s[3] & 0xC0) == 0x80) {
        *cp = ((c & 7) << 18) | ((s[1] & 0x3F) << 12) | ((s[2] & 0x3F) << 6) |
              (s[3] & 0x3F);
        return 4;
    }
    *cp = c; return 1;
}

static int has_persian(const char *s) {
    for (int i = 0; s[i] && i < 4096; i++) {
        int cp, n = decode((const unsigned char *)s + i, &cp);
        if (letter_index(cp) >= 0) return 1;
        i += n - 1;
    }
    return 0;
}

// Build visual-order items for the logical string at s.
// Returns item count, or -1 to fall back to the original function.
static int build(const char *s) {
    int cps[MAXI], lens[MAXI], pages[MAXI];
    int n = 0;
    const unsigned char *p = (const unsigned char *)s;
    while (*p) {
        if (n >= MAXI) return -1;
        pages[n] = -1;
        if (*p == '<') { // button token: resolve via original
            int cp = -1, page = 0;
            int used = orig_next()(&cp, (const char *)p, &page);
            if (used > 1 && cp != -1) {
                cps[n] = cp; lens[n] = used; pages[n] = page; n++;
                p += used; continue;
            }
        }
        int cp, used = decode(p, &cp);
        cps[n] = cp; lens[n] = used; n++; p += used;
    }
    // Shape Persian letters in logical order.
    int shaped[MAXI], dir[MAXI];
    for (int i = 0; i < n; i++) {
        int cp = cps[i];
        shaped[i] = cp; dir[i] = 0; // 0 neutral, 1 LTR, 2 RTL
        if (is_diac(cp) || cp == 0x200C || cp == 0x640 || cp == 0x200D) {
            shaped[i] = -1; dir[i] = 2; continue;
        }
        int li = letter_index(cp);
        if (li >= 0) {
            int prev = -1, next = -1;
            for (int j = i - 1; j >= 0; j--) if (!is_diac(cps[j])) { prev = cps[j]; break; }
            for (int j = i + 1; j < n; j++) if (!is_diac(cps[j])) { next = cps[j]; break; }
            int jp = is_dual(prev);
            int jn = is_dual(cp) && (is_dual(next) || is_right(next));
            int form = (jp && jn) ? 2 : jn ? 1 : jp ? 3 : 0;
            shaped[i] = PUA_BASE + li * 4 + form; dir[i] = 2;
            continue;
        }
        if (cp == 0x60C) { shaped[i] = PUA_PUNCT + 0; dir[i] = 2; continue; }
        if (cp == 0x61B) { shaped[i] = PUA_PUNCT + 1; dir[i] = 2; continue; }
        if (cp == 0x61F) { shaped[i] = PUA_PUNCT + 2; dir[i] = 2; continue; }
        if (cp == 0xAB)  { shaped[i] = PUA_PUNCT + 3; dir[i] = 2; continue; }
        if (cp == 0xBB)  { shaped[i] = PUA_PUNCT + 4; dir[i] = 2; continue; }
        if (cp == 0x2013 || cp == '-') { shaped[i] = PUA_PUNCT + 5; dir[i] = 2; continue; }
        if (cp == '(') { shaped[i] = ')'; dir[i] = 2; continue; }
        if (cp == ')') { shaped[i] = '('; dir[i] = 2; continue; }
        if (cp == '[') { shaped[i] = ']'; dir[i] = 2; continue; }
        if (cp == ']') { shaped[i] = '['; dir[i] = 2; continue; }
        if ((cp >= 'A' && cp <= 'Z') || (cp >= 'a' && cp <= 'z') ||
            (cp >= '0' && cp <= '9') || cp == '@' || cp < 0)
            dir[i] = 1;
    }
    // لا ligature: ل initial/medial + ا final -> one glyph, ا skipped.
    for (int i = 0; i + 1 < n; i++) {
        if (cps[i] == 1604 && cps[i + 1] == 1575 &&
            shaped[i] >= PUA_BASE && ((shaped[i] - PUA_BASE) & 3) != 0 &&
            ((shaped[i] - PUA_BASE) & 3) != 3) {
            shaped[i] = PUA_LIG; shaped[i + 1] = -1;
        }
    }
    // Resolve neutrals: same-dir neighbours win, else RTL (Persian base).
    for (int i = 0; i < n; i++) if (!dir[i]) {
        int l = 0, r = 0;
        for (int j = i - 1; j >= 0; j--) if (dir[j]) { l = dir[j]; break; }
        for (int j = i + 1; j < n; j++) if (dir[j]) { r = dir[j]; break; }
        dir[i] = (l && l == r) ? l : 2;
    }
    // Emit runs in reverse order; RTL runs reversed, LTR runs kept.
    int out = 0;
    int starts[MAXI], nruns = 0;
    for (int i = 0; i < n; i++)
        if (i == 0 || dir[i] != dir[i - 1]) starts[nruns++] = i;
    for (int r = nruns - 1; r >= 0; r--) {
        int a = starts[r], b = (r + 1 < nruns) ? starts[r + 1] : n;
        if (dir[a] == 2) {
            for (int i = b - 1; i >= a; i--) {
                items[out].cp = shaped[i]; items[out].page = pages[i];
                items[out].dir = dir[i]; out++;
            }
        } else {
            for (int i = a; i < b; i++) {
                items[out].cp = shaped[i]; items[out].page = pages[i];
                items[out].dir = dir[i]; out++;
            }
        }
    }
    // Byte lengths in logical order so the caller's pointer walks the
    // original string exactly (space/wrap checks stay correct).
    for (int i = 0; i < n; i++) items[i].len = lens[i];
    return n;
}

int hook_next(int *out_cp, const char *s, int *page) {
    if (s != expected || idx >= count) {
        if (!has_persian(s)) return orig_next()(out_cp, s, page);
        int n = build(s);
        if (n <= 0) return orig_next()(out_cp, s, page);
        count = n; idx = 0; expected = s;
    }
    struct Item *it = &items[idx++];
    *out_cp = it->cp;
    if (it->page >= 0) *page = it->page;
    expected = s + it->len;
    return it->len;
}

// Called from the lookup trampoline wrapper (asm): translate PUA cp.
// Returns borrowed atlas code, or the cp unchanged.
int hook_lookup_cp(int cp, int font_class) {
    int menu = (font_class == 15);
    if (cp >= PUA_BASE && cp < PUA_BASE + NLET * 4) {
        int v = cp - PUA_BASE;
        int code = menu ? MENU_MAP[v >> 2][v & 3] : SERIF_MAP[v >> 2][v & 3];
        return code ? code : ' ';
    }
    if (cp == PUA_LIG) return menu ? MENU_LIG : SERIF_LIG;
    if (cp >= PUA_PUNCT && cp <= PUA_PUNCT + 5) {
        static const char serif_p[] = {',', ';', '?', '"', '\'', ','};
        static const char menu_p[] = {',', ';', '?', '"', '"', '-'};
        return menu ? menu_p[cp - PUA_PUNCT] : serif_p[cp - PUA_PUNCT];
    }
    return cp;
}
