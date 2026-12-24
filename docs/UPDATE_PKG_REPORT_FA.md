# گزارش ساخت پکیج آپدیت SR1+SR2 — 2026-12-24

## مسیر
- ماهان اجازه اجرای PSVIETHOA FPKG Builder را داد و بعد ps5-dump-forge را معرفی کرد.
- PSVIETHOA v3.4.0 Linux دانلود و اجرا شد؛ موتور داخلی‌اش کار کرد، ولی ساخت آپدیت دلتا (LIH) در آن فقط از مسیر Sony SDK + Wine + فایل base ممکن است و Wine در این VM با SIGSYS متوقف شد.
- ps5-dump-forge-cli v0.7.2 Linux دانلود و اجرا شد. طبق مستنداتش، Additional content یعنی آپدیت بدون eboot.bin و با param.json معتبر، به debug FPKG بسته می‌شود.

## منبع
- فایل‌های v8 (1776 ورودی زیپ، هش برابر با نسخه کنسول) + sce_sys/param.json اصل بازی با contentVersion از 01.000.004 به 01.000.005 + sce_sys/keystone ‏96 بایتی که بایت‌به‌بایت با keystone داخل سر PKG اصل یکی است.
- مجموع منبع: 1770 فایل، 38,216,196 بایت. کل PKG ‏7.9 گیگی کشیده نشد.

## خروجی
- `PPSA18152-fa-update-v01.000.005.pkg` — ‏4,939,282 بایت
- SHA256: `03cd9179e290c610d4186160ad0cee168d34004312e55bf23103744d5d763635`
- Content ID: `EP1875-PPSA18152_00-SOULREAVER120824`، نسخه 01.000.005، FIH debug، plaintext.

## اعتبارسنجی
- ps5-dump-forge با --full-verify: همه چک‌ها پاس، 1770 فایل و blake3 همه با منبع یکی؛ sr1.prx و sr2.prx هنگام بسته‌بندی repaired شدند.
- PSVIETHOA fpkg-cli verify: ساختار و digestها پاس، ولی CNT header RSA-3072 wrap را نامعتبر اعلام کرد.
- پس نصب روی کنسول هنوز ثابت نشده؛ سند نهایی تست ماهان است. طبق خروجی dump-forge نصب به kstuff + fpkg-enable + ppr-patch نیاز دارد.
