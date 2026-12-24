# Soul Reaver 1 & 2 Remastered — Localization Toolkit

Tools, engine patches, reports and the completed Persian (Farsi) translation
for **Legacy of Kain: Soul Reaver 1 & 2 Remastered** (PS5, `PPSA18152`),
shared so other people can add their own language.

> **No game data is included.** There are no original or patched game
> binaries (`.prx`, `.elf`, `.pkg`), no textures, and no original English
> game text in this repository. You must supply files from your own copy
> of the game. The Persian text files and our own tools/reports are what
> is shared here.

## What was proven on a real PS5

- **Soul Reaver 1 (build v22e):** Persian dialogue and tutorials, readable
  English menus/settings, button icons — confirmed on console.
- **Soul Reaver 2 (combined build v8):** Persian subtitles/dialogue and
  tutorials; the hit/defend crash was root-caused from an offline console
  log (a 136-byte hint buffer overflow) and fixed in v7, confirmed on
  console. v8 targets readable English menus/settings.
- The engine has **no text shaping and no right-to-left support**, and its
  fonts are bitmap atlases (DDS/BC7). The final approach is an **engine
  patch**: the game reads normal logical-order Unicode text, and the patch
  shapes it and renders it right-to-left at runtime.

## Repository layout

| Path | Contents |
|---|---|
| `translations/fa/1/TEXT/EN/` | Persian text files for Soul Reaver 1 (final v8 package layout) |
| `translations/fa/2/TEXT/EN/` | Persian text files for Soul Reaver 2 (final v8 package layout) |
| `engine/sr1-patch/` | SR1 engine patch source, patchers and offline Unicorn tests (v22e is final) |
| `engine/sr2-patch/` | SR2 engine patch source, patchers and offline tests (v8 is final) |
| `docs/sr1/`, `docs/sr2/` | Reverse-engineering, patch, crash and buffer-audit reports (Persian) |
| `docs/` | Build/QA/glossary reports and update-package notes |
| `tools/fa-loc/` | Persian/RTL localization tooling setup (HarfBuzz, FriBidi, BC7, MSDF atlas, …) |
| `tools/onix-hub-fix/` | Onix Hub v18 NAPS update-builder investigation scripts and reports |
| `docs/skills/` | Playbooks: bitmap-font localization and engine reverse engineering |

## Add your own language

1. **Extract your own game files.** You need, from your own copy:
   `1/sr1.prx`, `2/sr2.prx`, the font atlases under `1/TEX/` and `2/TEX/`,
   and the text files under `1/TEXT/EN/` and `2/TEXT/EN/`.
   Nothing in this repo can replace those.
2. **Translate the text files.** Keep the exact file names, line counts,
   timecodes, prefixes and tokens (e.g. `@ACT5`, `%s`, `%d`) unchanged.
   The Persian files under `translations/fa/` show the expected format
   line-for-line.
3. **Adapt the engine patch for your script.**
   - Latin/Cyrillic scripts that already exist in the font atlases may
     need little or no engine work.
   - RTL or complex scripts (Arabic, Hebrew, …) need shaping + bidi:
     start from `engine/sr1-patch/fa_hook4.c` and
     `engine/sr2-patch/fa_hook4.c`, the glyph-slot tables in
     `tables.h` / `atlas_tables.h`, and the reports in `docs/`.
   - Key engine facts (SR1): text draw at VA `0x1a9140`, UTF-8 decode at
     `0x1a8d20`, glyph lookup at `0x1aa560` over embedded 36-byte tables;
     the patch hooks decode + lookup and injects into code-segment padding
     at `0x1aaba0`. Full details: `docs/sr1/REVERSE_REPORT_FA.md` and
     `docs/sr1/ENGINE_FULL_REPORT_FA.md`.
4. **Build and test offline first.** The `patch_sr*_v*.py` patchers and
   `test_v*_unicorn.py` tests run the patch offline (Unicorn) before you
   ever touch a console. Respect segment permissions in offline tests:
   reading data from the execute-only segment faults on hardware
   (`0xa0020328`).
5. **Mind small fixed buffers.** SR2's hint function had a 136-byte buffer
   written with unbounded `sprintf`; one long translated line crashed the
   game. Audit every fixed buffer on the text path for your language —
   see `docs/sr2/SR2_BUFFER_AUDIT_FA.md`.
6. **Package with the original layout** (`1/TEX/` beside `1/TEXT/EN/`,
   same for `2/`), original file names, then test on your own console.
   A screenshot from real hardware is the only final proof.

## Contributing

Issues and pull requests are welcome — especially new language packs,
atlas maps for other scripts, and corrections to the reports. Please do
not commit game binaries, textures, original game text, or credentials.

## Credits

Persian translation and engine work by Mahan (aghamahan), with Sogand.
Soul Reaver is a trademark of its respective owners; this is an unofficial
fan localization project, not affiliated with the publisher.
