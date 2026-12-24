---
name: engine-reverse-multi-ai
description: Use when reverse engineering a game engine binary, patching it, debugging a console crash or broken rendering path, or consulting the connected Gemini, Groq and OpenRouter models together on a hard coding problem. Differential diagnosis first, one variable per build, proof on the binary and on hardware.
---

# Engine Reverse + Multi-AI

Built from ماهان's Soul Reaver 1 work (2026-12-23): the settings menu stayed broken through v10–v13 because each build iterated on a file the broken path never read, and v11 crashed because an offline test never called the exact path that crashed. This skill exists so neither happens again.

## Iron rules

1. **No fix without a differential.** Before changing anything, tabulate what differs between a working case and the broken case: caller, flags (every bit), font/texture class, scale, position, string content, segment permissions. The broken case is usually the *only* case missing one bit or taking one branch — find that bit before touching a file.
2. **Zero effect is evidence.** If changing file X changed nothing on hardware, the broken path does not read X. Stop iterating on X (size, format, content) and re-derive which path actually renders the broken case. Two zero-effect builds on the same hypothesis kill the hypothesis.
3. **File size does not prove format.** A 512×512 file of 262,272 bytes is 1 byte/pixel, which matches A8, BC7, BC3 and BC5 alike. Prove format from the loader code or the original header, never from size arithmetic alone.
4. **Consensus is not evidence.** Other AIs propose hypotheses; the binary and the hardware photo decide. Never ship a change whose only support is that models agreed.
5. **The user's hardware photo is the final proof.** Offline emulation, previews and automated checks prove logic, not acceptance. Say "not proven yet, needs your photo" until the photo exists. Never say "fixed" before that.
6. **Approval before change on ماهان's projects.** State the opinion, the risk and the exact change, get his approval, then build. A part he has confirmed good (e.g. subtitles) is byte-identical in every later build — prove it with hashes, don't promise it.

## Crash diagnosis

- Decode the fault address before reading code: check whether its bits are a float constant (e.g. `0x3fa00000` = 1.25f), a small integer, ASCII, or a truncated pointer. A constant in the fault address means a register holding a pointer was overwritten with that constant.
- Audit every assembly hook for live registers: list which registers hold live values at hook entry (string pointer, count pointer, layers, flags, scale), and put constants only in dead registers. Check the real ABI at each hook point from the binary — argument order is not what the C signature suggests (e.g. `rsi=&count`, `rdx=layers`).
- Reproduce the crash offline first: run the *exact* failing call (same flags, scale, string class) in Unicorn with real segment permissions, watch it crash on the old build, then pass on the new one. A test that never calls the crashing path is not a regression test. Keep that test forever.
- Diff the patched binary against the last hardware-accepted build byte by byte and account for every changed byte. Prefer a one-byte fix over a rebuild; state the byte count in the delivery message.

## Build discipline

- One variable per build when ماهان must install and photograph by hand. Name the hypothesis, the single change, and exactly which screenshot settles it.
- Verify the archive after zipping: entry count, exact folder tree (`1/sr1.prx`, `1/TEX/`, `1/TEXT/EN/`), original file names, `testzip`, SHA256. He never rezips or refolders.
- Every build ships with a zero-to-100 report file: what changed, how, with which tools, hook points, errors seen and their proven causes, tests run, what is still unproven, and which photo is needed next. Append, never rewrite history.
- Loader constraints before patch bytes: keep segment flags exactly as shipped, never RWX, injected code/tables only inside declared `p_filesz`/`p_memsz` of a segment with fitting permissions, no writable state if a stack conversion can do it.

## Consulting the three AIs (Gemini + Groq + OpenRouter)

ماهان connected these so they work in parallel with داشی — use them on hard reverse/coding questions, not on routine work.

- Connectors: `~/workspace/custom-connectors/custom.gemini/`, `custom.groq/`, `custom.openrouter/` — read each `CONNECTOR.md` first; helpers take `ask "<prompt>"` and `--model`. SambaNova is connected but payment-required for chat; do not use it unless ماهان says otherwise.
- **Mandatory separation (ماهان, 2026-12-23): never send the same prompt to two agents.** Before sending, check role/framing/method differ; if not, rewrite. Three identical answers = correlation, not consensus; never write "all agreed, so it is right". Mission is to *see*, not to collect agreement.
- Each round give each agent a different role: S1 Prologue Analyst, S2 Dataflow, S3 ABI Verifier, S4 Segment Auditor, S5 Relocation Auditor, D1 Unicorn Harness, D2 Regression Guardian, D3 Crash Reproducer (module base `0x80118000`), H1 Divergent (7–10 hypotheses), H2 Prioritizer (cheapest test), H3 Devil's Advocate, T1 Diagnostic Ladder, T2 Falsification Designer, A1 Minimalist / A2 Structural / A3 Risk Auditor.
- Separation strategies: Method (Static/Dynamic/Comparative), Frame (prove X right / prove X wrong / assume X, what else must hold), Perspective, Domain (Binary/Architecture/User), Question (why/what/how), Temporal (previous build/current/original).
- Every agent prompt has 6 parts: role, scope ("only X, ignore Y"), concrete input (VA, offset, SHA256, tool output), exact output format, prohibitions ("no fix", "no guessing", "say if evidence is insufficient"), acceptance criterion (cite at least one address/byte/SHA256). Facts only; no API keys, credentials, private files or personal data.
- Evidence is only: bytes on disk (offset + SHA256), verified disassembly (address + instruction), Unicorn/tool output with a prior prediction, console photo. A claim without one is an "unverified hypothesis" and goes in the unproven list.
- Synthesis: never merge. Classify each claim (confirming/refuting/adding); duplicates = correlation; resolve conflicts with evidence, not majority; insufficient evidence = open conflict + diagnostic test.
- Record the exact model names used in the report (ماهان asks). Then verify or kill every claim on the binary yourself before building.
- If a model times out or 503s on the free tier, note it and continue with the others; do not stall the build waiting for one model.
- Engine facts: `sr1.prx` ELF64 x86-64, `ET_SCE_DYNAMIC=0xfe18`, FreeBSD ABI, `EI_ABIVERSION=2`, 2,490,948 bytes, SHA256 `7adab3d939998dfd86e0243bb20c4cc539d653e55bdab911ba65daa8cb0cb7a9`. `sr2.prx` not patched yet. No changes on console; offline on dump + Unicorn, final proof is ماهان's photo.

## Tools (ماهان, 2026-12-23)

Use in every round and cite output in reports: HereTicus (`hereticus`, binary diff), ps5rs (PS5 SELF/ELF/PRX parse, NID, virtual loader), Ghidra 12.x `analyzeHeadless` + GhidraProspero (correct PS5 ELF/SELF load), `unwrap_self.py` (SELF/fSELF to clean ELF), Python unicorn/capstone/keystone/lief/pyelftools. Verify each is actually installed before claiming it; if a tool errors or is ambiguous, write that plainly, never guess.

- Diff claims: backed by `hereticus` or Ghidra Version Tracking, with offset/function/byte count.
- Execution-path claims: ps5rs or Unicorn with real ABI (registers, stack, flags exactly as the game caller), never a direct C-signature call.
- ELF/SELF structure claims: `unwrap_self.py` + readelf/lief on the clean output and the real original header from the dump.
- Function/table claims: `analyzeHeadless` on original `sr1.prx` loaded with GhidraProspero, citing VA + disassembly.
- Original font files: pull from dump first, read real header with xxd/file/manual parse; never infer format from size.

## Coding quality defaults

- Systematic debugging before fixes, tests before claims, code review of own diff before delivery.
- Smallest change that the evidence supports; no drive-by refactors inside a patch build.
- When ماهان asks "نظرت چیه؟" give a real opinion with risk and cost, then take his approval — no blind execution, no empty praise.
