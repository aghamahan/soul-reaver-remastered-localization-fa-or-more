# Game Bitmap Font Localization

## Map the engine before translating around it

- Inventory every font atlas separately by where the game uses it, such as menu, prompts, and subtitles. A slot that works in one atlas proves nothing about another.

- Record each atlas format, dimensions, compression, cell layout, character map, baseline, advance widths, and any offset or aliasing between codepoints. Treat extended Latin and other rarely used ranges as suspect until each slot is seen in game.

- Count the distinct glyph forms the target script needs, including positional forms, ligatures, punctuation, digits, and diacritics. Compare that count with clean slots per atlas before promising a full localization, and name any form with no home.

- Check whether the engine shapes and reorders text. Pre-shape and reverse strings only when it does neither, and keep a logical order source text so wording can be corrected without decoding display order strings.

- Preserve file names, line counts, timecodes, prefixes, placeholders, control tokens, and line endings from the source. Give repeated source strings one consistent translation and audit menus against the source menu so no option is duplicated, dropped, or filled with unrelated text.

## Map every text surface to its own draw path

- List every surface that shows text before changing any of them, such as main menu, pause menu, settings before and during play, tutorials, prompts, confirm and back labels, and subtitles. For each surface record the caller, the measure, layout, glyph lookup, and draw functions it reaches, the font class and atlas page it selects, and the flags and scale it passes. A surface that renders correctly proves nothing about a surface that reaches the same hook with a different class, flag, or caller.

- Prove a change can reach the broken surface before building a package around it. Trace the discriminator that separates the broken surface from the working ones, such as font class, a flag bit, codepoint range, or caller, and show on the binary that the planned branch is taken for the broken surface and not taken for the working ones. Changing an atlas, class, or table that the broken surface never reads burns a hardware test round and proves nothing.

- When a change has no effect on hardware, treat that as evidence the surface does not pass through the changed code or file. Stop varying that file and re-trace the caller path instead of shipping another version of the same guess.

- Freeze every surface the user has already accepted as a regression baseline. Keep its text, atlas, geometry table, and hook branch byte identical where possible, gate any shared hook change on the discriminator that excludes it, and hash the frozen parts in each new package so an accidental change is caught before delivery. Never trade a proven surface for a guess at a broken one, and include the proven surfaces in the screenshot list for every later build.

- Inventory control and button tokens separately from ordinary text. Button glyphs often reuse ordinary ASCII codepoints and are separated only by atlas page or font class, so a blanket remap of an ASCII range or a page reset turns them into literal punctuation. Exempt those codepoints or preserve their page, and put a prompt showing each button token in the test screenshots.

- Keep measure, layout, and draw in agreement. A hook that converts text for drawing but not for measuring, or that drops the alignment flag, scale, or a register the caller set, shifts or mis-centers the whole line even when every glyph is correct. Preserve the full calling convention in every hook, convert identically in each path, and test short and long lines in each alignment the game uses.

## Prove slots with a probe package first

- Build a small probe before a full package whenever any slot, advance, or atlas behavior is unproven. Put every needed glyph form in labeled rows on a screen the user can reach quickly, and add one long real sentence to check line length and box clipping.

- Change one variable per test round when the user must install and photograph the result by hand. State the hypothesis, what changed, and exactly which screenshot settles it, then wait for that evidence before stacking another change on top.

- Read the returned screenshot glyph by glyph against the probe map. Mark each slot proven, broken, or still unseen in a per atlas slot map kept beside the project files, and never promote an unseen slot to proven because a neighboring slot worked.

- When a slot is broken and capacity is full, say plainly which form must merge or which wording must change to free a clean slot. Do not silently substitute a lookalike letter that changes how words read.

## Render glyphs for the atlas, not for a preview

- Draw each glyph inside its real cell with the real advance, baseline, and padding, then simulate the atlas compression and alpha edges. A clean rendering of the source font file is not evidence, because cell clipping, thin joins, and compression bleed only appear at atlas size.

- Give every form in an atlas one shared line box and baseline sized for the tallest ascender, deepest descender, and dots above and below, with a few pixels of padding on every side. Scale the whole set uniformly with the aspect ratio locked, and shrink the render size rather than stretching a glyph to fit a cell or letting the cell clip it.

- Match the original atlas alpha and gamma handling, color profile, compression variant, and mipmap policy exactly, and keep glyph pixels clear of cell edges so block compression and bilinear filtering do not bleed a neighbor in. Strengthen dots and one or two pixel strokes before compression so they survive it, then verify that in the simulated output.

- Check joins between connected letters at final size, plus dots and marks above and below letters. Reject glyphs that look fragmented, stretched, blocky at joins, uneven in height, or dirty with stray lines and specks around them.

- Compare any preview you show against the last in game screenshot before sending it. If the preview and the game disagreed before, say what the new preview now models and what it still cannot prove.

- Keep menu labels short and clear when space is tight, and check prompts and subtitles separately. A label that fits a subtitle box can still overflow or clip in a menu.

## Patch the engine in stages, never as one full package

- Treat an engine binary patch for shaping and right to left order as a separate route from atlas slot work, with its own proof. Text encoded for the atlas route is not compatible with a shaping patch, so regenerate the text for whichever route ships and say which one the package contains.

- List the loader constraints before writing any patch bytes. Keep every segment flag exactly as shipped and never make a segment both writable and executable. Put injected code, tables, and state only inside the declared file and memory size of a segment whose permissions fit them, because bytes written into page padding outside every segment can be rejected even when they sit in the file. Check page alignment, segment size changes, and any checksum or signature the loader verifies, and prefer a design that needs no writable state, such as converting on the stack, over one that needs a new writable area.

- Audit every data read the injected code makes, not only where the tables sit. On a platform with execute only code pages, reading a table, constant, literal pool, or jump table out of the code segment faults at runtime even though the loader accepted the file and emulation passed. Put lookup tables in a read only data segment, or compute small mappings from immediates so no table read remains, and statically scan the injected code for any load whose target lands in an execute only segment before packaging.

- Diff the patched binary against the original byte by byte and account for every changed region, including headers. A structural diff that shows an unexplained header or size change is a loader rejection waiting to happen, however clean the offline emulation looks.

- Prove loader acceptance in stages before asking for a full test. Ship a near identical repack or a few byte no-op change first, then the header or segment change alone, then a hook that only calls the original code, and only then the full shaping hook. Each stage changes one variable, so a rejection names its own cause instead of restarting the search.

- Run offline emulation with the real segment permissions, including execute only code pages that cannot be read as data, and feed it the hard cases, such as the longest line, mixed direction text, control and button tokens, every font class and flag combination the surfaces use, and multi line strings. If the emulator cannot enforce a permission, say so and cover it with the static scan instead. Passing emulation proves the hook logic, not that the console loader accepts the file, so never present it as a fixed build.

- When a stage is rejected on hardware, compare that exact file against the last accepted stage and against the original before changing anything. Name the proven cause, fix that one thing, and re-enter at the earliest stage the fix touches rather than rebuilding the full package on a guess.

## Package and report honestly

- Deliver a ready to install archive with the exact folder tree the game expects, and list that tree in the message. Never make the user rebuild folders or rezip files you could have packaged.

- Verify the archive contents after zipping, including file counts per folder and that fonts and text come from the same build. A mismatched font and text pair produces garbage that looks like a translation error.

- Report three things with every delivery. Say what automated checks passed, what remains unproven in game, and the exact screenshot you need next. For an engine patch build, also deliver a report file covering every change, the tools used, hook points, errors seen and their proven causes, tests run, and known limits, so the next round starts from evidence rather than memory.

- Never call a build fixed on the strength of automated checks or previews alone. Only an in game screenshot showing connected, clean, correctly ordered text proves the fix.

- Carry the method, not the addresses, to a sibling title or a second version of the same game. Re-derive its surface map, font classes, token table, segment layout, and loader constraints on its own binary, then apply the proven checklist in one staged build instead of rediscovering each failure through repeated hardware rounds.

## Available connectors

- Use `muse.connector_search` to find other connectors and `muse.skill_search` to find related skills.

- If nothing here fits, look on the web for a maintained API or MCP server and set it up with [Custom Connectors and MCPs](/opt/muse/skills/custom-connector-setup/SKILL.md), or build a custom connector.

## Alternatives for better results

- Borrow a language slot the game already ships, such as a Cyrillic or Greek range, only after probing those exact slots in game. A shipped language proves its own slots, not every codepoint in the range.

- Shorten wording or drop a diacritic to fit capacity only as an explicit trade the user approves, with the affected words named.
