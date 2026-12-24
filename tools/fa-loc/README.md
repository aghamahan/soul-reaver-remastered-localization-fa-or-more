# ابزارهای تخصصی فارسی‌سازی بازی (fa-loc)

نصب و تست واقعی در 2026-12-22. بازسازی کامل از صفر: `bash ~/workspace/tools/fa-loc/install.sh`
تست پایتون: `~/workspace/tools/fa-loc/venv/bin/python ~/workspace/tools/fa-loc/test_tools.py`

نکته‌ی محیط: apt از پروکسی خیلی کند است (~150KB/s)؛ برای همین JDK و Blender به‌صورت
تاربال زیر `~/workspace/tools/` هستند و apt فقط با سورس لاغر (main+universe) برای
پکیج‌های کوچک استفاده شد. سورس‌های اصلی apt بعد از نصب برگردانده شدند؛
`install.sh` خودش سورس لاغر را اعمال می‌کند. نصب‌های apt با تعویض VM پاک می‌شوند،
ولی `install.sh` همه‌چیز را برمی‌گرداند.

## ۱. شکل‌دهی فارسی (venv: `~/workspace/tools/fa-loc/venv`)
- uharfbuzz 0.57.0، arabic-reshaper 3.1.0، python-bidi 0.6.12 (+ fonttools 4.69.1، Pillow 13.0.0، numpy 2.5.5)
- تست: «می‌شناسم» با NotoNaskhArabic shape شد؛ ۸ گلیف با cluster و x_advance درست
  (شامل گلیف ZWNJ با advance صفر). reshaper فرم‌های presentation (0xfee3…) و bidi
  ترتیب بصری معکوس را درست دادند.
- کاربرد: مرجع استاندارد شکل‌دهی و مقایسه با خروجی اطلس بیت‌مپ.

## ۲. OpenCV
- opencv-python-headless 5.1.0.95 در همان venv
- تست: تصویر ساخته شد، Canny edge (1936 پیکسل لبه) و findContours اجرا شد؛
  خروجی در `test-output/opencv-test.png`.
- کاربرد: اندازه‌گیری خودکار عکس‌های PS5 (بریدگی، فاصله‌ی اتصال، مرز خانه‌ها).

## ۳. ImageMagick + DDS/BC7
- ImageMagick 6.9.12-98 از apt (`convert`/`identify`)
  - تست: PNG به DDS تبدیل و identify شد. **محدودیت:** DDS با هدر DX10/BC7 بازی
    (FONT1.DDS) را نمی‌خواند (`improper image header`)؛ برای آن دو ابزار زیر هستند.
- texture2ddecoder 1.0.6 (venv): فقط decode
  - تست: FONT1.DDS واقعی بازی (2048×2048، DXGI 98 = BC7_UNORM) کامل decode شد؛
    439460 پیکسل آلفای غیرصفر؛ بندانگشتی در `test-output/font1-bc7-decoded-thumb.png`.
- bc7enc_rdo 1.08 ساخته‌شده از سورس: `~/workspace/tools/bc7enc_rdo/build/bc7enc`
  - تست: PNG آزمایشی به BC7 DDS encode شد، PSNR 48.13dB.
  - نکته‌ی بیلد: آپ‌استریم با gcc 13 خطای نبود `<cstdint>` در ert.h می‌دهد؛
    پچ در install.sh هست.
- texconv ویندوزی است و نصب نشد؛ ترکیب texture2ddecoder (decode) + bc7enc (encode)
  معادل لینوکسی کامل آن برای کار ماست.

## ۴. OCR فارسی
- tesseract 5.3.4 + tesseract-ocr-fas از apt (`tesseract img stdout -l fas`)
- تست: تصویر «رازیل در قلمرو ارواح» ساخته و OCR گرفته شد. **نتیجه ضعیف است:**
  خروجی «حاورا ورملة رد ل‌یزار» بود؛ یعنی حروف را تقریباً می‌خواند ولی ترتیب را
  بصری/معکوس برمی‌گرداند و خطای حرفی دارد (قلمرو ← ورملة). برای چک خودکار متن
  عکس تست قابل اتکا نیست؛ فقط برای حدس اولیه.

## ۵. ریورس انجین
- Ghidra 12.2 (`~/workspace/tools/ghidra_12.2_PUBLIC/`) + Temurin JDK 25.0.5.1
  (`~/workspace/tools/jdk-25.0.5.1+2/`، باید `JAVA_HOME` ست شود)
  - SHA-256 زیپ با مقدار منتشرشده مطابقت داشت.
  - تست: `analyzeHeadless` روی `/bin/true`؛ «Analysis succeeded» و «Import succeeded».
- QuickBMS 0.12.0 رسمی aluigi (`~/workspace/tools/quickbms/`) + سورس
  (`~/workspace/tools/quickbms-src/`)
  - **محدودیت مهم:** باینری لینوکسی رسمی 32 بیتی است و سندباکس این VM سیس‌کال
    32 بیتی را می‌کشد (`Bad system call`). راه‌حل تست‌شده: اجرا با qemu:
    `qemu-i386-static ~/workspace/tools/quickbms/quickbms script.bms archive.pak outdir`
  - تست: آرشیو آزمایشی با اسکریپت BMS باز شد؛ هر دو فایل درست استخراج شدند
    (hello.txt با محتوای درست). سورس هم 32 بیتی‌محور است (Makefile: `-m32`)،
    برای همین بیلد 64 بیتی تلاش نشد.

## جمع‌بندی وضعیت
همه‌ی ابزارهای خواسته‌شده نصب و با تست واقعی تأیید شدند، با دو محدودیت صادقانه:
OCR فارسی ضعیف است و QuickBMS فقط از مسیر qemu اجرا می‌شود. هیچ تغییری در
پروژه‌ی Soul Reaver داده نشد (FONT1.DDS فقط خوانده شد).

## ۶. ابزارهای ریورس/پچ (2026-12-23)
- venv: unicorn 2.1.4، keystone-engine 0.9.2، capstone 5.0.9، lief 1.0.0، PyICU 2.17؛ libfribidi سیستمی.
- تست: `venv/bin/python test_new_tools.py` — Unicorn کد x86-64 اجرا کرد (rax=58)،
  Keystone اسمبل و Capstone دیس‌اسمبل کردند، LIEF فایل sr1.prx واقعی را خواند
  (x86_64، ۱۴ سگمنت؛ هشدار note/shstr می‌دهد ولی می‌خواند)، FriBidi/ICU ترتیب
  بصری «سلام Raziel 123 خدای کهن» را درست دادند.
- msdf-atlas-gen از سورس در `~/workspace/tools/msdf-atlas-gen/build/bin/` ساخته شد؛
  اطلس MSDF وزیرمتن (ASCII+فارسی) در `test-output/vazirmatn-msdf.png/.json`:
  ۱۵۴ گلیف، ۲۸۴×۲۸۴.
- تست هوک پچ در Unicorn: `venv/bin/python test_hook_unicorn.py` روی sr1-fa.prx —
  هوک شکل‌دهی/RTL (0x1a8d20) برای سلام/می‌شناسم/حفظ فضا عظیم/نگه داشتن برای
  پرواز/نیرویت/متن مخلوط بدون کرش خروجی PUA دیداری داد. هوک lookup بعد از
  ترجمه‌ی کد به تابع اورجینال می‌رسد و آنجا به‌خاطر GOT ریلوکیت‌نشده در
  امولاتور (r12=0 در 0x1aa581) می‌ایستد؛ این محدودیت ستاپ امولاتور است، نه
  کرش خود پچ، و روی کنسول لودر ریلوکیشن را انجام می‌دهد.
