# Soul Reaver 1 & 2 Remastered — Localization Toolkit

Tools, engine patches, reports and the completed Persian (Farsi) translation
for **Legacy of Kain: Soul Reaver 1 & 2 Remastered** (PS5, `PPSA18152`),
shared so other people can add their own language to the game.

> **No game data is included.** There are no original or patched game
> binaries (`.prx`, `.elf`, `.pkg`), no textures, and no original English
> game text in this repository. You must supply files from your own copy
> of the game. The Persian text files and our own tools/reports are what
> is shared here.

---

## What we did

The remastered engine has **no text shaping and no right-to-left (RTL)
support**, and its fonts are bitmap atlases (DDS/BC7). Putting Persian text
into the game therefore took three separate pieces of work:

1. **Translation** — every dialogue, narration, tutorial and hint line of
   both games was translated into literary, gothic Persian, keeping file
   names, line counts, timecodes, prefixes and tokens exactly as the
   originals. Character voices (Kain, Raziel, Moebius, the Elder God, …)
   and a fixed glossary were kept consistent across both games.
2. **Engine reverse engineering** — the real engine binaries (`1/sr1.prx`,
   `2/sr2.prx`; `eboot.bin` is only a launcher) were reverse engineered to
   find where text is drawn, decoded and looked up in the font atlases.
3. **Engine patch** — instead of pre-shaping text into atlas slots, the
   engine itself was patched: the game now reads normal logical-order
   Unicode text, and the patch shapes it (Arabic-script joining) and
   renders it right-to-left at runtime. Menus/settings stay in readable
   English and button prompts stay as icons, by design.

### Status proven on a real PS5

- **Soul Reaver 1 (build v22e):** Persian dialogue and tutorials, readable
  English menus/settings, button icons — confirmed on console.
- **Soul Reaver 2 (combined build v8):** Persian subtitles/dialogue and
  tutorials. A crash when hitting/defending near an enemy was root-caused
  from an offline console log (a 136-byte hint buffer overflowed by an
  unbounded `sprintf`) and fixed in v7 — confirmed on console. v8 targets
  readable English menus/settings; treat its menu fix as not yet
  independently confirmed until you test it on your own console.
- An update package (`.pkg`) was also built and verified offline, but its
  installation on a console is **not** proven. A screenshot/result from
  real hardware is the only final proof for anything here.

## What we built

| Path | Contents |
|---|---|
| `translations/fa/1/TEXT/EN/` | Persian text for Soul Reaver 1 — 386 files, final package layout |
| `translations/fa/2/TEXT/EN/` | Persian text for Soul Reaver 2 — 1,374 files, final package layout |
| `engine/sr1-patch/` | SR1 engine patch: hook source (`fa_hook4.c` is final), glyph/atlas tables, patchers `patch_sr1_v*.py` (v22e is final), offline Unicorn tests `test_v*_unicorn.py`, fSELF packer |
| `engine/sr2-patch/` | SR2 engine patch: hook source, tables, patchers `patch_sr2_v*.py` (v8 is final), offline Unicorn tests |
| `docs/sr1/` | SR1 reverse-engineering, engine-patch and full build reports (Persian) |
| `docs/sr2/` | SR2 build, crash, stack/buffer-audit and menu reports (Persian) |
| `docs/` | Build/QA/glossary reports and update-package notes |
| `tools/fa-loc/` | Persian/RTL localization tooling setup and tests (HarfBuzz, FriBidi, python-bidi, BC7, MSDF atlas, Unicorn, …) |
| `docs/skills/` | Playbooks: bitmap-font game localization and engine reverse engineering |

Key engine facts (SR1, from `docs/sr1/REVERSE_REPORT_FA.md`): text draw at
VA `0x1a9140`, UTF-8 decode at `0x1a8d20`, glyph lookup at `0x1aa560` over
embedded 36-byte tables; the patch hooks decode + lookup and injects into
code-segment padding at `0x1aaba0`. There is no shaping/RTL code and no
Persian codepoints in the original tables.

## Add your own language

1. **Extract your own game files.** You need, from your own copy:
   `1/sr1.prx`, `2/sr2.prx`, the font atlases under `1/TEX/` and `2/TEX/`,
   and the text files under `1/TEXT/EN/` and `2/TEXT/EN/`.
   Nothing in this repo can replace those.
2. **Translate the text files.** Keep the exact file names, line counts,
   timecodes, prefixes and tokens (e.g. `@ACT5`, `%s`, `%d`) unchanged.
   The Persian files under `translations/fa/` show the expected format
   line-for-line. Keep one fixed glossary and one voice per character.
3. **Adapt the engine patch for your script.**
   - Latin/Cyrillic scripts that already exist in the font atlases may
     need little or no engine work — check which glyph slots your script
     already has before patching anything.
   - RTL or complex scripts (Arabic, Hebrew, …) need shaping + bidi:
     start from `engine/sr1-patch/fa_hook4.c` and
     `engine/sr2-patch/fa_hook4.c`, the glyph-slot tables in
     `tables.h` / `atlas_tables.h`, and the reports in `docs/`.
   - Prove every glyph slot in-game before building a full package;
     some atlas slots are clipped or unusable on hardware even when they
     look fine offline.
4. **Build and test offline first.** The `patch_sr*_v*.py` patchers and
   `test_v*_unicorn.py` tests run the patch offline (Unicorn) before you
   ever touch a console. Respect segment permissions in offline tests:
   reading data from the execute-only segment faults on hardware
   (`0xa0020328 (SYSTEM_XO_VIOLATION)`).
5. **Mind small fixed buffers.** SR2's hint function had a 136-byte buffer
   written with unbounded `sprintf`; one long translated line crashed the
   game. Audit every fixed buffer on the text path for your language —
   see `docs/sr2/SR2_BUFFER_AUDIT_FA.md`. Longer translations than English
   are the norm, so check byte length, not character count.
6. **Package with the original layout** (`1/TEX/` beside `1/TEXT/EN/`,
   same for `2/`), original file names, then test on your own console.
   Offline tests and previews are not proof; a screenshot from real
   hardware is.

## Contributing

Issues and pull requests are welcome — especially new language packs,
atlas maps for other scripts, and corrections to the reports. Please do
not commit game binaries, textures, original game text, or credentials.

## Credits

Persian translation and engine work by Mahan (aghamahan), with Sogand.
Soul Reaver is a trademark of its respective owners; this is an unofficial
fan localization project, not affiliated with the publisher.

---

## خلاصه‌ی فارسی

این ریپو فقط مربوط به فارسی‌سازی **Legacy of Kain: Soul Reaver 1 & 2
Remastered** روی PS5 است: متن فارسی کامل هر دو بازی (۳۸۶ فایل برای نسخه‌ی
یک و ۱٬۳۷۴ فایل برای نسخه‌ی دو)، سورس و پچر پچ انجین هر دو نسخه،
تست‌های آفلاین، گزارش‌های ریورس و کرش، و ابزارهای فارسی‌سازی.

موتور بازی شکل‌دهی و راست‌به‌چپ نداشت و فونتش اطلس بیت‌مپ بود؛ برای
همین خود انجین پچ شد تا متن یونیکد عادی را بگیرد، شکل‌دهی کند و
راست‌چین نشان دهد. نسخه‌ی یک با بیلد v22e روی کنسول تأیید شد؛ کرش
نسخه‌ی دو با بیلد v7 روی کنسول حل شد.

هیچ فایل اصل بازی (باینری، تکسچر، متن انگلیسی اصل) اینجا نیست؛ فایل‌ها
را باید از نسخه‌ی خودتان بردارید. برای اضافه‌کردن زبان خودتان، بخش
«Add your own language» بالا را قدم‌به‌قدم انجام دهید: ترجمه با حفظ
نام فایل و تعداد خط و تایم‌کد و توکن، سازگارکردن پچ انجین با خط
زبانتان، تست آفلاین، چک بافرهای ثابت، و در آخر تست روی کنسول خودتان.
