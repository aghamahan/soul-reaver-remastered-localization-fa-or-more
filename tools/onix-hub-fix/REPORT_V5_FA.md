# اصلاح دور پنجم Onix Hub v18 — NAPS generator rejected

لاگ ماهان: اجرای 03:19 UTC با v4 باز `NAPS generator rejected the model` داد.

## ریشه (سنددار)
Serializer در 0x6fd40 جلو را شبیه‌سازی می‌کند تا entryهای مضرب 16 RUN باشند
(چک 0x6fe83) و فقط gap_beforeهای از پیش ست‌شده را می‌شمارد. غار v3/v4
gap_before حاضرِ بعد از شکاف را وسط حلقه ست می‌کرد؛ lookahead آن RUN
اجباری را ندیده بود و مضرب 16 روی entry نرمال می‌افتاد. تفکیک چک‌ها:
فقط NOP چک 0x6fe83 ردها را برداشت. v4 دو باگ دیگر هم داشت: حد حلقه از
eax بازنویسی‌شده (RUN گاهی ست نمی‌شد، comp خراب) و بازنویسی rcx
(logical span شکاف، AFID خراب).

## اصلاح v5
- پیش‌پردازش در ورودی serializer (هوک 0x6fb30): قبل از حلقه، روی اولین
  span حاضر بعد از قطعه continuation ‏(0x40) مقدار gap_before=1 ست
  می‌شود؛ lookahead RUN اجباری را از اول می‌شمارد. جست‌وجوی segment
  دوشاخه‌ای و خطی است.
- جهش وسط حلقه v3 حذف شد (0x171de4 فقط به توالی pop می‌پرد)؛ علامت
  terminal-like span شکاف v3 سر جایش ماند.
- اسکریپت: make_v5_patch.py (keystone از venv ابزارها).

## تست آفلاین
- هارنس v5a: A1/A2/D5/D6 که v4 رد می‌کرد قبول شدند؛ D3 comp میانی
  0x8000 درست شد؛ F1 AFID درست (05)؛ بقیه کیس‌ها مثل قبل (H3/H4/H5
  چگالی بالا مثل اصل رد، E1/E2 خطای graph مثل اصل).
- مدل‌های مقیاس واقعی v5b: هر سه مدل A ‏(42761 span)، B ‏(81988، خطای
  دقیق لاگ در اصل و رد v3) و C ‏(رد v4) قبول؛ bad16=0، adjRUN=0،
  graph هر 81933 span حاضر بدون mismatch.
- هارنس اصلی naps_native_v3 و overlay: همه کیس‌ها سالم، خطاهای اصل
  حفظ شدند؛ comp بعد از شکاف 0x70000 درست.

## خروجی
- ~/workspace/your_files/onix-hub-v18-naps-fix-v5/onix-hub.elf
  SHA256 fa4fc9905726a578881f2f6860ae590ffd8f1a996e4ac1d9a4916a78cb461275
- zip SHA256 18261f6192a277500216da345717391ea8be33ee7394e17f6bbd966fd48b8a55

ثابت‌نشده: مدل واقعی ماهان در فایل‌ها نیست؛ قبولی نهایی فقط با تست
کنسول اوست: ساخت update، نصب، اجرا.
